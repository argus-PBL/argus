"""
dispatcher.py — attack_events를 원본 타임스탬프 간격으로 재생하면서,
"진짜 스트리밍되는 시점"에 TAPAS(USENIX Sec'25) 스타일 프로세스 트리 경계 규칙으로
각 이벤트가 어느 서브그래프(group_id)에 속하는지 실시간으로 판정해 stream_feed에 적재한다.

핵심 아이디어 (TAPAS Algorithm 1 응용):
  - 프로세스(Subject)가 자식을 2개까지 낳으면 "같은 작업"으로 본다.
  - 3번째 자식부터는 그 자식(및 하위 서브트리)을 별도 작업으로 "분리"한다.
  - 이 분리 경계(엣지)를 넘어가는 지점에서 lineage 확장을 멈춘다 (그 노드는 포함하되 더 안 뻗음).
  - 여기서는 데이터가 이미 정적으로 다 있는 상태(labeled_full_dataset 전체가 load_to_db.py로
    RDBMS에 다 적재됨)이므로, 프로세스 트리 전체를 한 번에 배치로 계산한다
    (TAPAS 원논문의 증분/워터마크 로직은 진짜 실시간 스트림에서만 필요 -- 여기선 불필요).

실행:
    python dispatcher.py --db /path/to/theia_ta5_1.sqlite3 --speedup 60 --max-gap 10
"""

import argparse
import sqlite3
import time
from collections import defaultdict


# ============================================================
# 1) 프로세스 트리 + 경계 엣지 (배치 계산, TAPAS Algorithm 1 응용)
# ============================================================

CHILD_BOUNDARY_INDEX = 2   # 0-indexed 기준 2번째(=3번째 자식)부터 경계


class ProcessTree:
    def __init__(self):
        self.parent_of = {}               # uuid -> parent_uuid
        self.children_by_parent = defaultdict(list)   # parent_uuid -> [(start_ns, child_uuid), ...]
        self.boundary_edges = set()          # {(parent_uuid, child_uuid), ...}

    @classmethod
    def build_from_rdbms(cls, conn):
        tree = cls()
        cur = conn.cursor()
        cur.execute(
        "SELECT uuid, parentSubject AS parent_uuid, startTimestampNanos AS start_ns FROM subjects "
        "WHERE parentSubject IS NOT NULL"
        )
        rows = cur.fetchall()

        for uuid, parent_uuid, start_ns in rows:
            tree.parent_of[uuid] = parent_uuid
            tree.children_by_parent[parent_uuid].append((start_ns or 0, uuid))

        n_boundary = 0
        for parent_uuid, children in tree.children_by_parent.items():
            children.sort(key=lambda x: x[0])
            for idx, (_, child_uuid) in enumerate(children):
                if idx >= CHILD_BOUNDARY_INDEX:
                    tree.boundary_edges.add((parent_uuid, child_uuid))
                    n_boundary += 1

        print(f"[ProcessTree] Subject 관계 {len(rows):,}건, "
              f"부모 {len(tree.children_by_parent):,}명, 경계 엣지 {n_boundary:,}개")
        return tree

    def get_neighbors(self, uuid):
        """부모/자식 방향 이웃을 (neighbor_uuid, edge, is_boundary)로 반환"""
        neighbors = []
        for _, child_uuid in self.children_by_parent.get(uuid, []):
            edge = (uuid, child_uuid)
            neighbors.append((child_uuid, edge, edge in self.boundary_edges))
        parent = self.parent_of.get(uuid)
        if parent:
            edge = (parent, uuid)
            neighbors.append((parent, edge, edge in self.boundary_edges))
        return neighbors


def expand_lineage(seed_uuid, tree, max_hops=6):
    """경계-인지 양방향 BFS. 경계 엣지를 만나면 그 반대편 노드는 포함하되 더 확장 안 함."""
    visited = {seed_uuid}
    included = {seed_uuid}
    frontier = [(seed_uuid, 0)]

    while frontier:
        current, depth = frontier.pop()
        if depth >= max_hops:
            continue
        for neighbor, edge, is_boundary in tree.get_neighbors(current):
            if neighbor in visited:
                continue
            visited.add(neighbor)
            included.add(neighbor)
            if not is_boundary:
                frontier.append((neighbor, depth + 1))
    return included


# ============================================================
# 2) 서브그래프(그룹) 레지스트리 -- 구조(lineage) + 시간창으로 병합 판단
# ============================================================

TIGHT_WINDOW_NS = 15 * 60 * 1_000_000_000     # 15분
LOOSE_WINDOW_NS = 2 * 60 * 60 * 1_000_000_000  # 2시간


class GroupRegistry:
    def __init__(self):
        self.groups = {}          # group_id -> {node_uuids, seed_uuids, last_ts, first_ts}
        self.node_to_group = {}   # node_uuid -> group_id (가장 최근 소속)
        self._next_id = 1

    def _new_group_id(self):
        gid = f"G{self._next_id:06d}"
        self._next_id += 1
        return gid

    def _find_merge_candidate(self, lineage_nodes, event_ts):
        for node in lineage_nodes:
            gid = self.node_to_group.get(node)
            if gid is None:
                continue
            g = self.groups[gid]
            dt = abs(event_ts - g["last_ts"])
            if dt <= TIGHT_WINDOW_NS:
                return gid
            if dt <= LOOSE_WINDOW_NS and (lineage_nodes & g["seed_uuids"]):
                return gid
        return None

    def assign(self, subject_uuid, tree, event_ts):
        lineage_nodes = expand_lineage(subject_uuid, tree)

        gid = self._find_merge_candidate(lineage_nodes, event_ts)
        if gid is None:
            gid = self._new_group_id()
            self.groups[gid] = {
                "node_uuids": set(), "seed_uuids": set(),
                "first_ts": event_ts, "last_ts": event_ts,
            }

        g = self.groups[gid]
        g["node_uuids"].update(lineage_nodes)
        g["seed_uuids"].add(subject_uuid)
        g["last_ts"] = max(g["last_ts"], event_ts)
        g["first_ts"] = min(g["first_ts"], event_ts)
        for node in lineage_nodes:
            self.node_to_group[node] = gid

        return gid


# ============================================================
# 3) 타임스탬프 페이싱 재생 루프
# ============================================================

def get_args():
    p = argparse.ArgumentParser(description="Timestamp-paced dispatcher with TAPAS-style subgraph grouping")
    p.add_argument("--db", required=True)
    p.add_argument("--speedup", type=float, default=60.0)
    p.add_argument("--max-gap", type=float, default=10.0)
    p.add_argument("--start-seq", type=int, default=0)
    p.add_argument("--loop", action="store_true")
    p.add_argument("--max-lineage-hops", type=int, default=6)
    return p.parse_args()


def dispatch_once(conn, tree, registry, speedup, max_gap, start_seq):
    cur = conn.cursor()
    cur.execute(
        "SELECT seq, event_uuid, event_type, subject_uuid, object_uuid, object2_uuid, ts_ns, label "
        "FROM attack_events WHERE seq > ? ORDER BY ts_ns",
        (start_seq,),
    )
    rows = cur.fetchall()
    if not rows:
        print(f"[dispatcher] 재생할 이벤트가 없습니다 (start_seq={start_seq})")
        return start_seq

    print(f"[dispatcher] {len(rows):,}건 재생 시작 (speedup={speedup}x, max_gap={max_gap}s)")

    prev_ts_ns = None
    last_seq = start_seq
    dispatched = 0
    group_counts = defaultdict(int)

    for seq, event_uuid, event_type, subject_uuid, object_uuid, object2_uuid, ts_ns, label in rows:
        if prev_ts_ns is not None:
            delta_sec = (ts_ns - prev_ts_ns) / 1e9
            sleep_sec = min(max(delta_sec / speedup, 0), max_gap)
            if sleep_sec > 0:
                time.sleep(sleep_sec)

        group_id = registry.assign(subject_uuid, tree, ts_ns)
        group_counts[group_id] += 1

        conn.execute(
            "INSERT INTO stream_feed "
            "(event_uuid, event_type, subject_uuid, object_uuid, object2_uuid, ts_ns, label, "
            " group_id, dispatched_at_wall) VALUES (?,?,?,?,?,?,?,?,?)",
            (event_uuid, event_type, subject_uuid, object_uuid, object2_uuid, ts_ns, label,
             group_id, time.time()),
        )
        conn.commit()

        prev_ts_ns = ts_ns
        last_seq = seq
        dispatched += 1
        if dispatched % 50 == 0:
            print(f"[dispatcher] {dispatched:,}/{len(rows):,}건 전송 "
                  f"(현재까지 그룹 {len(group_counts)}개, 마지막 group_id={group_id})")

    print(f"[dispatcher] 재생 완료: {dispatched:,}건, 서브그래프(그룹) {len(group_counts)}개 생성")
    for gid, cnt in sorted(group_counts.items(), key=lambda x: -x[1])[:10]:
        print(f"    {gid}: {cnt}건")

    return last_seq


def main():
    args = get_args()
    conn = sqlite3.connect(args.db)

    print("[dispatcher] 프로세스 트리 로딩 및 경계 계산 중...")
    tree = ProcessTree.build_from_rdbms(conn)
    registry = GroupRegistry()

    start_seq = args.start_seq
    while True:
        start_seq = dispatch_once(conn, tree, registry, args.speedup, args.max_gap, start_seq)
        if not args.loop:
            break
        print("[dispatcher] --loop 지정됨: 5초 후 처음부터 다시 재생합니다 (그룹 레지스트리는 유지)")
        time.sleep(5)
        start_seq = 0

    conn.close()


if __name__ == "__main__":
    main()