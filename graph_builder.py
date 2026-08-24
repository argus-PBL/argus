"""
DB 조회 결과(행 목록)를 -> st-link-analysis 용 elements 로 변환
Streamlit 의존성 없이 단독 실행 가능

build_graph는 "누가 누구와 몇 번 연결됐는지"를 계산
firefox 노드가 있고, /tmp/a.dat 노드가 있고, 둘 사이에 WRITE 엣지가 12번 있었다는 식의 사실 정리

to_elements는 그 결과를 st_link_analysis가 알아듣는 모양으로 변형
-> {"data": {"id": ..., "label": ...}} 형태

노드 병합은 db.py 의 graph_node_key 기준으로 이미 결정되어 있고,
이 모듈은 "(graph_node_key를 기준으로)같은 값"를 가진 행들을 하나의 노드로 병합하면서
엣지 weight 를 집계함(잃어버리는 엣지 없도록).
"""

import json
from collections import defaultdict

# ---------------------------------------------------------------------------
# 미해석된 메모리 오브젝트 (UNRESOLVED) 노드 처리 정책
#
#   "include"  : 미해석 노드도 그대로 노드로 띄운다 -> 가장 마지막으로 봤던 내용          
#   "collapse" : 프로세스별 MEMORY 합성 노드 하나로 묶는다?
#   "drop"     : 미해석 노드와 그 노드로 향하는 엣지까지 버린다 (내가 보기엔 이게 합리적)
#
# TODO: 기본값을 "drop" 으로 변경할 예정
#   -> DEFAULT_UNRESOLVED_POLICY = "drop"
#   MemoryObject 를 저장하지 않으므로 개별 메모리 uuid 노드는 분석 가치가 없고,
#   전체 노드의 90% 를 차지해 그래프 가독성을 크게 떨어뜨림.
# ---------------------------------------------------------------------------
DEFAULT_UNRESOLVED_POLICY = "include"

UNRESOLVED_PREFIX = "UNRESOLVED:"

# object2 가 존재할 때 object1 -> object2 로 그리는 엣지 라벨
RENAME_EDGE_LABEL = "RENAMED_TO"


def _is_unresolved(key):
    return bool(key) and key.startswith(UNRESOLVED_PREFIX)


def _short_uuid(key):
    """UNRESOLVED:XXXXXXXX-.... -> XXXXXXXX 형태로 축약(캡션용)."""
    raw = key.split(":", 1)[1] if ":" in key else key
    return raw.split("-")[0]


def build_graph(rows, unresolved_policy=DEFAULT_UNRESOLVED_POLICY,
                max_nodes=None):
    """
    rows: db.fetch_graph_rows() 의 반환값
    반환: {
        "nodes": [...], "edges": [...],
        "stats": {...}          # 검증/화면 표시용 요약
    }
    """
    nodes = {}   # key -> node dict
    edges = {}   # (src, dst, label) -> edge dict

    dropped_edges = 0
    dropped_nodes = set()

    def touch_node(key, label, ntype, ts):
        """노드를 만들거나 갱신. 같은 키면 접힌다."""
        n = nodes.get(key)
        if n is None:
            n = nodes[key] = {
                "key": key,
                "type": ntype or "UNKNOWN",
                "label": label or key,
                "event_count": 0,
                "first_seen": ts,
                "last_seen": ts,
                "member_uuids": set(),
                "scenarios": set(),
            }
        n["event_count"] += 1
        if ts is not None:
            if n["first_seen"] is None or ts < n["first_seen"]:
                n["first_seen"] = ts
            if n["last_seen"] is None or ts > n["last_seen"]:
                n["last_seen"] = ts
        return n

    def touch_edge(src, dst, label, ts, event_uuid):
        e = edges.get((src, dst, label))
        if e is None:
            e = edges[(src, dst, label)] = {
                "source": src, "target": dst, "label": label,
                "weight": 0, "first_seen": ts, "last_seen": ts,
                "sample_event": event_uuid,
            }
        e["weight"] += 1
        if ts is not None:
            if e["first_seen"] is None or ts < e["first_seen"]:
                e["first_seen"] = ts
            if e["last_seen"] is None or ts > e["last_seen"]:
                e["last_seen"] = ts
        return e

    for r in rows:
        ts = r.get("ts")
        etype = r.get("event_type") or "RELATED"
        scenario = r.get("scenario_id")

        src_key, dst_key = r.get("src_key"), r.get("dst_key")
        if not src_key or not dst_key:
            continue

        # ---- 미해석 노드 정책 적용 -------------------------------------
        if _is_unresolved(dst_key):
            if unresolved_policy == "drop":
                # 미해석 노드로 향하는 엣지까지 버린다.
                dropped_nodes.add(dst_key)
                dropped_edges += 1
                continue
            elif unresolved_policy == "collapse":
                # 프로세스별 메모리 합성 노드로 묶는다.
                dst_key = f"MEMORY:{src_key}"
                r = dict(r, dst_label="(memory)", dst_type="MEMORY")

        if _is_unresolved(src_key):
            if unresolved_policy == "drop":
                dropped_nodes.add(src_key)
                dropped_edges += 1
                continue

        # ---- 노드 ------------------------------------------------------
        src_label = r.get("src_label") or src_key
        dst_label = r.get("dst_label") or dst_key
        if _is_unresolved(src_key):
            src_label = f"({_short_uuid(src_key)})"
        if _is_unresolved(dst_key):
            dst_label = f"({_short_uuid(dst_key)})"

        sn = touch_node(src_key, src_label, r.get("src_type"), ts)
        dn = touch_node(dst_key, dst_label, r.get("dst_type"), ts)

        if r.get("src_uuid"):
            sn["member_uuids"].add(r["src_uuid"])
        if r.get("dst_uuid") and not _is_unresolved(dst_key):
            dn["member_uuids"].add(r["dst_uuid"])
        if scenario:
            sn["scenarios"].add(scenario)
            dn["scenarios"].add(scenario)

        # ---- 엣지: subject -> object1 -----------------------------------
        touch_edge(src_key, dst_key, etype, ts, r.get("event_uuid"))

        # ---- 엣지: object1 -> object2 (rename 계열) ---------------------
        dst2_key = r.get("dst2_key")
        if dst2_key:
            d2 = touch_node(dst2_key, r.get("dst2_label") or dst2_key,
                            r.get("dst2_type"), ts)
            if r.get("dst2_uuid"):
                d2["member_uuids"].add(r["dst2_uuid"])
            if scenario:
                d2["scenarios"].add(scenario)
            touch_edge(dst_key, dst2_key, RENAME_EDGE_LABEL, ts,
                       r.get("event_uuid"))

    # ---- 노드 상한 (가독성 보호) -----------------------------------------
    truncated = False
    if max_nodes and len(nodes) > max_nodes:
        keep = sorted(nodes.values(), key=lambda n: -n["event_count"])[:max_nodes]
        keep_keys = {n["key"] for n in keep}
        nodes = {k: v for k, v in nodes.items() if k in keep_keys}
        edges = {k: v for k, v in edges.items()
                 if v["source"] in keep_keys and v["target"] in keep_keys}
        truncated = True

    return {
        "nodes": _finalize_nodes(nodes),
        "edges": list(edges.values()),
        "stats": {
            "rows": len(rows),
            "node_count": len(nodes),
            "edge_count": len(edges),
            "weight_total": sum(e["weight"] for e in edges.values()),
            "unresolved_policy": unresolved_policy,
            "unresolved_dropped_nodes": len(dropped_nodes),
            "unresolved_dropped_edges": dropped_edges,
            "truncated": truncated,
            "type_counts": _count_types(nodes),
        },
    }


def _finalize_nodes(nodes):
    """set -> list 정리 및 병합 규모 계산."""
    out = []
    for n in nodes.values():
        members = sorted(n["member_uuids"])
        out.append({
            "key": n["key"],
            "type": n["type"],
            "label": n["label"],
            "event_count": n["event_count"],
            "first_seen": n["first_seen"],
            "last_seen": n["last_seen"],
            "member_count": len(members),
            "member_uuids": members,
            "scenarios": sorted(n["scenarios"]),
        })
    return out


def _count_types(nodes):
    c = defaultdict(int)
    for n in nodes.values():
        c[n["type"]] += 1
    return dict(c)


# ---------------------------------------------------------------------------
# st-link-analysis 용 elements 변환
# ---------------------------------------------------------------------------
def to_elements(graph):
    # st_link_analysis의 elements는 flat list가 아니라 {"nodes": [...], "edges": [...]} dict여야 함
    # 기존 render_json_graph가 flat list를 넘기고 있었으니 원래도 정상 동작하지 않았을 가능성
    nodes, edges = [], []

    for n in graph["nodes"]:
        caption = n["label"]
        if n["member_count"] > 1:
            caption = f"{caption}  (x{n['member_count']})"
        nodes.append({"data": {
            "id": n["key"],
            "label": n["type"],
            "name": caption,
            "node_key": n["key"],
            "event_count": n["event_count"],
            "member_count": n["member_count"],
            "scenarios": ", ".join(n["scenarios"]),
        }})

    for i, e in enumerate(graph["edges"]):
        edges.append({"data": {
            "id": f"e{i}",
            "source": e["source"],
            "target": e["target"],
            "label": e["label"],
            "name": f"{e['label']} (x{e['weight']})",
            "weight": e["weight"],
        }})

    return {"nodes": nodes, "edges": edges}


def get_edge_labels(graph):
    """EdgeStyle 생성을 위한 라벨 목록."""
    return sorted({e["label"] for e in graph["edges"]})


def get_node_types(graph):
    """NodeStyle 생성을 위한 타입 목록."""
    return sorted({n["type"] for n in graph["nodes"]})


# ---------------------------------------------------------------------------
# 단독 실행 검증
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    import db

    lo, hi = db.get_time_range()

    print("=" * 66)
    print("병합 모드 x 미해석 정책 비교")
    print("=" * 66)
    for mode in (db.MODE_TGID, db.MODE_PATH):
        db.apply_node_key_mode(mode)
        rows = db.fetch_graph_rows(lo, hi + 1)
        for policy in ("include", "collapse", "drop"):
            g = build_graph(rows, unresolved_policy=policy)
            s = g["stats"]
            print(f"[{mode:<4}|{policy:<8}] 노드 {s['node_count']:>4} "
                  f"엣지 {s['edge_count']:>4} weight {s['weight_total']:>5} "
                  f"| {s['type_counts']}")

    # ---- 검증 1: 병합 모드가 바뀌어도 weight 총합은 같아야 한다 ----------
    print("\n[검증 1] 모드별 weight 총합 일치 (엣지 유실 없음)")
    totals = {}
    for mode in (db.MODE_TGID, db.MODE_PATH):
        db.apply_node_key_mode(mode)
        rows = db.fetch_graph_rows(lo, hi + 1)
        totals[mode] = build_graph(rows)["stats"]["weight_total"]
    print(f"  tgid={totals[db.MODE_TGID]} path={totals[db.MODE_PATH]} "
          f"-> {'OK' if totals[db.MODE_TGID] == totals[db.MODE_PATH] else 'MISMATCH'}")

    # ---- 검증 2: 좁은 기간은 넓은 기간의 부분집합 ------------------------
    print("\n[검증 2] 기간 필터 (path 모드)")
    db.apply_node_key_mode(db.MODE_PATH)
    full = build_graph(db.fetch_graph_rows(lo, hi + 1))
    full_keys = {n["key"] for n in full["nodes"]}
    day_sum = 0
    for d in range(3):
        s_ns = db.date_to_nanos(db.nanos_to_date(lo)) + d * 86_400 * 10**9
        e_ns = s_ns + 86_400 * 10**9
        g = build_graph(db.fetch_graph_rows(s_ns, e_ns))
        keys = {n["key"] for n in g["nodes"]}
        subset = keys <= full_keys
        day_sum += g["stats"]["weight_total"]
        print(f"  day{d}: 노드 {g['stats']['node_count']:>4} "
              f"weight {g['stats']['weight_total']:>5} "
              f"부분집합={'OK' if subset else 'FAIL'}")
    print(f"  일별 weight 합 {day_sum} vs 전체 {full['stats']['weight_total']} "
          f"-> {'OK' if day_sum == full['stats']['weight_total'] else 'DIFF'}")

    # ---- 검증 3: path 모드에서 firefox 노드 병합 확인 --------------------
    print("\n[검증 3] firefox 노드 병합 상세 (path 모드)")
    ff = next((n for n in full["nodes"] if "firefox" in n["label"]), None)
    if ff:
        print(f"  key={ff['key']}")
        print(f"  member_count={ff['member_count']} event_count={ff['event_count']}")
        members = db.fetch_node_members(ff["key"])
        print(f"  DB 조회 구성원 {len(members)}개:")
        for m in members:
            print(f"    tgid={m['tgid']:<6} cid={m['cid']:<6} uuid={m['uuid']}")

    # ---- elements 샘플 ---------------------------------------------------
    els = to_elements(full)
    print(f"\n[elements] 총 {len(els)}개 / 노드타입 {get_node_types(full)}")
    print(f"  엣지라벨 {len(get_edge_labels(full))}종")
    print("  샘플 노드:", json.dumps(els[0]["data"], ensure_ascii=False))

    db.apply_node_key_mode(db.MODE_TGID)
