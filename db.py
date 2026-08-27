"""
DB 접근 계층. DB 쿼리문 전부 포함
Streamlit 의존성 없음

병합 기준 바꿀 경우 graph_node_key를 전부 교체하는 update문 수행 
현재 더미 데이터에서 -> ... 

결과로 출력되는 노드 키는 화면에 그려질 노드 수

MemoryObject를 저장하지 않기로 했으니 참조할 행이 없음 
-> 별도 처리 로직 없으니 UNRESOLVED:<uuid> 형태로 uuid마다 하나씩 노드 생성

PROCESS 노드
- tgid 모드에서는 firefox가 여러 노드로 생성됨
- path 모드에서는 PROCESS:/usr/lib/firefox/firefox 하나로 잡힘
=> 이에 따라 전체 노드키도 줄어들 수 있음.
"""

import os
import sqlite3
from datetime import datetime, date, timedelta, timezone

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "theia_6r_partial.db")

# 그래프 노드로 해석 가능한 엔티티 타입 (Host/MemoryObject는 저장하지 않음)
ENTITY_TYPES = ("Subject", "FileObject", "NetFlowObject")

MODE_TGID = "tgid"
MODE_PATH = "path"

#CLASS_ROLE_STRONG = "strong_anchor"
#CLASS_ROLE_CORRELATION = "correlation_anchor"

def as_utc(s):
    """'2018-04-10 12:28:00' (미국 동부시간, EDT=UTC-4 기준) -> UTC datetime.
    DB의 timestamp_nanos는 UTC로 저장되어 있어 +4시간 보정."""
    naive = datetime.strptime(s, "%Y-%m-%d %H:%M:%S")
    edt = naive.replace(tzinfo=timezone(timedelta(hours=-4)))
    return edt.astimezone(timezone.utc)


# scenario_id(대시보드에 노출되는 버튼 ID) -> 고정 공격 시간창
# DB의 scenario_id 컬럼은 신뢰할 수 없으므로(NEEDS_REVIEW 등) 시간 기준으로 대체
ATTACK_WINDOWS = {
    "10406": {"name": "theia_phishing_link",       "start": as_utc("2018-04-10 12:28:00"), "end": as_utc("2018-04-10 13:45:59")},
    "10303": {"name": "theia_firefox_drakon",      "start": as_utc("2018-04-10 13:41:00"), "end": as_utc("2018-04-10 15:05:59")},
    "10311": {"name": "theia_browser_ext_microapt","start": as_utc("2018-04-12 12:44:00"), "end": as_utc("2018-04-12 13:35:59")},
    # "10408": theia_exec_attachment -> 아직 미배정, 생략
}


def get_scenario_window_ns(scenario_id):
    """scenario_id에 매핑된 고정 시간창을 (start_ns, end_ns)로 반환. 없으면 None.
    end는 초 단위까지 포함하도록 1초를 더해 exclusive 경계로 변환."""
    w = ATTACK_WINDOWS.get(str(scenario_id))
    if not w:
        return None
    start_ns = date_to_nanos(w["start"])
    end_ns = date_to_nanos(w["end"]) + NS  # 마지막 초까지 포함
    return start_ns, end_ns


# ---------------------------------------------------------------------------
# 커넥션
# ---------------------------------------------------------------------------
_conn = None


def get_conn():
    """모듈 단위 싱글턴 커넥션. Streamlit 멀티스레드 대응으로 check_same_thread=False."""
    global _conn
    if _conn is None:
        if not os.path.exists(DB_PATH):
            raise FileNotFoundError(
                f"DB 파일이 없습니다: {DB_PATH}\n먼저 generate_dummy.py 를 실행하세요."
            )
        _conn = sqlite3.connect(DB_PATH, check_same_thread=False)
        _conn.row_factory = sqlite3.Row
        _ensure_indexes(_conn)
    return _conn

def _ensure_indexes(conn):
    """조회 성능을 위한 복합 인덱스. 이미 있으면 건너뜀 (IF NOT EXISTS)."""
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_event_attack_ts "
        "ON cdm_log(datum_type, is_attack, timestamp_nanos)"
    )
    conn.commit()

def close_conn():
    global _conn
    if _conn is not None:
        _conn.close()
        _conn = None


# ---------------------------------------------------------------------------
# 시간 변환 (date_input 값 <-> timestamp_nanos)
# ---------------------------------------------------------------------------
NS = 1_000_000_000


def date_to_nanos(d, end_exclusive=False):
    """date/datetime -> UTC 자정 기준 nanos. end_exclusive=True면 다음날 자정."""
    if isinstance(d, datetime):
        dt = d if d.tzinfo else d.replace(tzinfo=timezone.utc)
    else:
        dt = datetime(d.year, d.month, d.day, tzinfo=timezone.utc)
    if end_exclusive:
        dt += timedelta(days=1)
    return int(dt.timestamp() * NS)


def nanos_to_datetime(nanos):
    return datetime.fromtimestamp(nanos / NS, tz=timezone.utc)


def nanos_to_date(nanos):
    return nanos_to_datetime(nanos).date()


def nanos_to_utc_str(nanos):
    if nanos is None:
        return ""
    return nanos_to_datetime(nanos).strftime("%Y-%m-%d %H:%M:%S.%f")[:-3] + "Z"


# ---------------------------------------------------------------------------
# 메타 조회 (필터 위젯의 기본값/경계용)
# ---------------------------------------------------------------------------
def get_time_range():
    """이벤트 시간의 (min_nanos, max_nanos). 데이터가 없으면 (None, None)."""
    row = get_conn().execute(
        "SELECT MIN(timestamp_nanos) AS lo, MAX(timestamp_nanos) AS hi "
        "FROM cdm_log WHERE datum_type = 'Event'"
    ).fetchone()
    return (row["lo"], row["hi"]) if row and row["lo"] is not None else (None, None)


def get_date_range():
    """이벤트 시간 범위를 date 튜플로. date_input 의 min/max 에 그대로 사용."""
    lo, hi = get_time_range()
    if lo is None:
        return None, None
    return nanos_to_date(lo), nanos_to_date(hi)


def get_scenario_ids():
    rows = get_conn().execute(
        "SELECT DISTINCT scenario_id FROM cdm_log "
        "WHERE datum_type='Event' AND scenario_id IS NOT NULL ORDER BY scenario_id"
    ).fetchall()
    return [r["scenario_id"] for r in rows]


def get_event_types():
    rows = get_conn().execute(
        "SELECT DISTINCT event_type FROM cdm_log "
        "WHERE datum_type='Event' AND event_type IS NOT NULL ORDER BY event_type"
    ).fetchall()
    return [r["event_type"] for r in rows]


# ---------------------------------------------------------------------------
# 노드 병합 모드 (graph_node_key 재계산) + 각 엔티티 별 병합 조건 추가
# ---------------------------------------------------------------------------
MODE_TGID = "tgid"
MODE_PATH = "path"

NETFLOW_IP_PORT = "ip_port"
NETFLOW_IP_ONLY = "ip_only"

_META_DDL = """
CREATE TABLE IF NOT EXISTS graph_meta (
    k TEXT PRIMARY KEY,
    v TEXT
)
"""

_UPDATE_SQL = {
    MODE_TGID: [
        ("UPDATE cdm_log SET graph_node_key = 'PROCESS:' || tgid, "
         "graph_node_label = path WHERE datum_type = 'Subject'"),
        ("UPDATE cdm_log SET "
         "graph_node_key = CASE WHEN filename IS NULL OR filename = 'NA' "
         "                      THEN 'UNRESOLVED:' || uuid ELSE 'FILE:' || inode END, "
         "graph_node_label = CASE WHEN filename IS NULL OR filename = 'NA' "
         "                        THEN uuid ELSE filename END "
         "WHERE datum_type = 'FileObject'"),
    ],
    MODE_PATH: [
        ("UPDATE cdm_log SET graph_node_key = 'PROCESS:' || path, "
         "graph_node_label = path WHERE datum_type = 'Subject'"),
        ("UPDATE cdm_log SET "
         "graph_node_key = CASE WHEN filename IS NULL OR filename = 'NA' "
         "                      THEN 'UNRESOLVED:' || uuid ELSE 'FILE:' || filename END, "
         "graph_node_label = CASE WHEN filename IS NULL OR filename = 'NA' "
         "                        THEN uuid ELSE filename END "
         "WHERE datum_type = 'FileObject'"),
    ],
}

_NETFLOW_SQL = {
    NETFLOW_IP_PORT: (
        "UPDATE cdm_log SET "
        "graph_node_key = CASE "
        "  WHEN remote_address IS NULL OR remote_address = 'NA' THEN 'UNRESOLVED:' || uuid "
        "  ELSE 'NETFLOW:' || remote_address || ':' || remote_port "
        "END, "
        "graph_node_label = CASE "
        "  WHEN remote_address IS NULL OR remote_address = 'NA' THEN uuid "
        "  ELSE remote_address || ':' || remote_port "
        "END "
        "WHERE datum_type = 'NetFlowObject'"
    ),
    NETFLOW_IP_ONLY: (
        "UPDATE cdm_log SET "
        "graph_node_key = CASE "
        "  WHEN remote_address IS NULL OR remote_address = 'NA' THEN 'UNRESOLVED:' || uuid "
        "  ELSE 'NETFLOW:' || remote_address "
        "END, "
        "graph_node_label = CASE "
        "  WHEN remote_address IS NULL OR remote_address = 'NA' THEN uuid "
        "  ELSE remote_address "
        "END "
        "WHERE datum_type = 'NetFlowObject'"
    ),
}

def get_current_mode():
    conn = get_conn()
    conn.execute(_META_DDL)
    row = conn.execute("SELECT v FROM graph_meta WHERE k = 'node_key_mode'").fetchone()
    return row["v"] if row else f"{MODE_TGID}|{NETFLOW_IP_ONLY}"


def apply_node_key_mode(mode, netflow_mode=NETFLOW_IP_ONLY, force=False):
    """
    graph_node_key / graph_node_label 을 모드에 맞게 갱신.
    이미 같은 모드면 UPDATE를 건너뛴다(rerun 마다 전체 UPDATE 방지).
    반환값: 실제로 갱신했는지 여부.
    """
    if mode not in _UPDATE_SQL:
        raise ValueError(f"알 수 없는 병합 모드: {mode}")
    if netflow_mode not in _NETFLOW_SQL:
        raise ValueError(f"알 수 없는 netflow 모드: {netflow_mode}")

    conn = get_conn()
    conn.execute(_META_DDL)
    wanted = f"{mode}|{netflow_mode}"
    if not force and get_current_mode() == wanted:
        return False

    cur = conn.cursor()
    for sql in _UPDATE_SQL[mode]:
        cur.execute(sql)
    cur.execute(_NETFLOW_SQL[netflow_mode])

    cur.execute(
        "INSERT INTO graph_meta (k, v) VALUES ('node_key_mode', ?) "
        "ON CONFLICT(k) DO UPDATE SET v = excluded.v", (wanted,)
    )
    conn.commit()
    return True


# ---------------------------------------------------------------------------
# 그래프 조회 (self-join 으로 uuid -> 노드 키 해석)
# ---------------------------------------------------------------------------
_ENTITY_IN = ",".join(f"'{t}'" for t in ENTITY_TYPES)

_GRAPH_SQL = f"""
SELECT
    e.uuid                AS event_uuid,
    e.event_type          AS event_type,
    e.timestamp_nanos     AS ts,
    e.scenario_id         AS scenario_id,
    e.classification_role AS role,
    e.event_properties    AS props,

    e.subject_uuid                                              AS src_uuid,
    COALESCE(s.graph_node_key,  'UNRESOLVED:' || e.subject_uuid) AS src_key,
    COALESCE(s.graph_node_label, e.subject_uuid)                 AS src_label,
    COALESCE(s.graph_node_type, 'UNRESOLVED')                    AS src_type,

    e.predicate_object_uuid                                              AS dst_uuid,
    COALESCE(o1.graph_node_key,  'UNRESOLVED:' || e.predicate_object_uuid) AS dst_key,
    COALESCE(o1.graph_node_label, e.predicate_object_uuid)                 AS dst_label,
    COALESCE(o1.graph_node_type, 'UNRESOLVED')                            AS dst_type,

    e.predicate_object2_uuid AS dst2_uuid,
    o2.graph_node_key        AS dst2_key,
    o2.graph_node_label      AS dst2_label,
    o2.graph_node_type       AS dst2_type
FROM cdm_log AS e
LEFT JOIN cdm_log AS s INDEXED BY idx_uuid
       ON s.uuid = e.subject_uuid AND s.datum_type = 'Subject'
LEFT JOIN cdm_log AS o1 INDEXED BY idx_uuid
       ON o1.uuid = e.predicate_object_uuid AND o1.datum_type IN ({_ENTITY_IN})
LEFT JOIN cdm_log AS o2 INDEXED BY idx_uuid
       ON o2.uuid = e.predicate_object2_uuid AND o2.datum_type IN ({_ENTITY_IN})
WHERE e.datum_type = 'Event'
  AND e.timestamp_nanos >= :start_ns
  AND e.timestamp_nanos <  :end_ns
"""


def fetch_graph_rows(start_ns, end_ns, scenario_ids=None, event_types=None,
                     attack_only=False, limit=None, classification_role=None):
    """
    기간 내 Event 행 + 양 끝 노드 키를 해석해서 반환.
    classification_role: 지정 시 e.classification_role = ? 조건 추가
    반환: list[dict]  (2단계 build_graph 의 입력)
    """
    sql = _GRAPH_SQL
    params = {"start_ns": int(start_ns), "end_ns": int(end_ns)}

    if attack_only:
        sql += " AND e.is_attack = 1"

    if classification_role:
        sql += " AND e.classification_role = :class_role"
        params["class_role"] = classification_role

    if scenario_ids:
        keys = [f"sc{i}" for i in range(len(scenario_ids))]
        sql += " AND e.scenario_id IN (" + ",".join(f":{k}" for k in keys) + ")"
        params.update(dict(zip(keys, scenario_ids)))

    if event_types:
        keys = [f"et{i}" for i in range(len(event_types))]
        sql += " AND e.event_type IN (" + ",".join(f":{k}" for k in keys) + ")"
        params.update(dict(zip(keys, event_types)))

    sql += " ORDER BY e.timestamp_nanos"
    if limit:
        sql += f" LIMIT {int(limit)}"

    rows = get_conn().execute(sql, params).fetchall()
    return [dict(r) for r in rows]


# ---------------------------------------------------------------------------
# 노드 클릭 -> 병합된 구성원 전체 조회
# ---------------------------------------------------------------------------
_MEMBER_COLS = """
    id, datum_type, uuid,
    tgid, cid, path, cmd_line, ppid,
    parent_subject_uuid, local_principal_uuid, start_timestamp_nanos,
    inode, filename,
    local_address, local_port, remote_address, remote_port,
    scenario_id, is_attack,
    graph_node_type, graph_node_key, graph_node_label
"""

def fetch_node_members(node_key, scenario_ids=None):
    """노드 하나에 병합된 엔티티 원본 레코드 목록."""
    sql = ("SELECT * FROM cdm_log "
           "WHERE graph_node_key = ? AND datum_type != 'Event'")
    params = [node_key]
    if scenario_ids:
        sql += " AND scenario_id IN (%s)" % ",".join("?" * len(scenario_ids))
        params += list(scenario_ids)
    sql += " ORDER BY datum_type, uuid"

    conn = get_conn()
    conn.row_factory = sqlite3.Row
    rows = conn.execute(sql, params).fetchall()
    return [dict(r) for r in rows]

def fetch_node_event_stats(node_key, start_ns, end_ns, scenario_ids=None):
    """이 노드가 주체 또는 대상으로 참여한 이벤트를 event_type별로 집계."""
    sql = """
        SELECT e.event_type, COUNT(*) AS total
          FROM cdm_log e
          LEFT JOIN cdm_log s  ON s.uuid = e.subject_uuid
                              AND s.datum_type = 'Subject'
          LEFT JOIN cdm_log o1 ON o1.uuid = e.predicate_object_uuid
                              AND o1.datum_type IN ('FileObject','NetFlowObject','Subject')
         WHERE e.datum_type = 'Event'
           AND e.timestamp_nanos >= ? AND e.timestamp_nanos < ?
           AND (s.graph_node_key = ? OR o1.graph_node_key = ?)
    """
    params = [start_ns, end_ns, node_key, node_key]
    if scenario_ids:
        sql += " AND e.scenario_id IN (%s)" % ",".join("?" * len(scenario_ids))
        params += list(scenario_ids)
    sql += " GROUP BY e.event_type ORDER BY total DESC"

    conn = get_conn()
    conn.row_factory = sqlite3.Row
    rows = conn.execute(sql, params).fetchall()
    return [dict(r) for r in rows]

# ---------------------------------------------------------------------------
# 단독 실행 검증
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    lo, hi = get_time_range()
    print(f"기간: {nanos_to_utc_str(lo)} ~ {nanos_to_utc_str(hi)}")
    print(f"시나리오: {get_scenario_ids()}")
    print(f"event_type {len(get_event_types())}종")
    print(f"현재 모드: {get_current_mode()}")

    for mode in (MODE_TGID, MODE_PATH):
        changed = apply_node_key_mode(mode)
        rows = fetch_graph_rows(lo, hi + 1)
        keys = {r["src_key"] for r in rows} | {r["dst_key"] for r in rows}
        procs = sorted(k for k in keys if k.startswith("PROCESS:"))
        print(f"\n[{mode}] (updated={changed}) 행 {len(rows)} / 노드키 {len(keys)}")
        print(f"  PROCESS 노드 {len(procs)}개: {procs}")

    # path 모드에서 firefox 노드에 묶인 Subject 전체 확인
    apply_node_key_mode(MODE_PATH)
    members = fetch_node_members("PROCESS:/usr/lib/firefox/firefox")
    print(f"\nfirefox 병합 구성원 {len(members)}개")
    for m in members:
        print(f"  uuid={m['uuid']} tgid={m['tgid']} cid={m['cid']} ppid={m['ppid']}")
        print(f"    cmd={m['cmd_line']}")

    apply_node_key_mode(MODE_TGID)
    print("\n기본 모드(tgid) 복귀")
