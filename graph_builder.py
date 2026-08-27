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
from functools import lru_cache

import re

# ---------------------------------------------------------------------------
# 인프라 노이즈 필터링
#   - 공격 그래프 분석에 의미 없는 OS/데스크톱 인프라 프로세스·파일을 제외
#   - 부분 문자열 매칭(토큰) / 정확 일치(제네릭 디렉토리) / 정규식(공유 라이브러리)
#     세 가지 방식을 병행
# ---------------------------------------------------------------------------
INFRA_STOPLIST_TOKENS = {
    "fluxbox", "Xvnc4", "dbus-daemon", "console-kit-daemon", "polkitd",
    "whoopsie", "rtkit-daemon", "NetworkManager", "/usr/bin/Xorg",
    "gnome-settings-daemon", "unity-panel-service",
    "/usr/lib/postgresql/9.1/bin/postgres", "/etc/cron.weekly",
    "/etc/ld.so.cache", "/sys/devices/system/cpu/online",
    "/etc/passwd", "/dev/urandom",
    "/usr/bin/pulseaudio",
    "/usr/bin/lsb_release",   # 배포판 버전 체크
}

# 브라우저/메일 클라이언트 등이 정상적으로 항상 건드리는 자기 프로필 데이터.
BROWSER_PROFILE_TOKENS = {
    "/.mozilla/firefox/", "/.cache/mozilla/firefox/",
    "/.thunderbird/", "/.cache/thunderbird/",
    "safebrowsing-updating", "shavar.pset", ".sbstore",
    "cookies.sqlite", "formhistory.sqlite", "places.sqlite",
    "prefs-1.js", "blocklist.xml", "/Xauthority", ".Xauthority",
}

FIREFOX_BUNDLE_TOKENS = {
    "/Downloads/firefox/browser/", "/Downloads/firefox/gmp-",
    "/Downloads/firefox/omni.ja", "/Downloads/firefox/defaults/",
    "/Downloads/firefox/dependentlibs.list", "/Downloads/firefox/icudt",
    "/Downloads/firefox/update.locale",
    "/usr/share/mozilla/extensions/",
    "/.mozilla/native-messaging-hosts",
}

# python 관련 디렉토리/설정 파일 (파일 확장자 무관, 경로 자체가 표준 설치 위치)
PYTHON_INFRA_TOKENS = {
    "/dist-packages", "/usr/include/python", "/config/Makefile",
    "/sitecustomize.py", "/usercustomize.py",
}

# 압축 해제된 애플리케이션 번들(Firefox tarball 등)의 자체 라이브러리
_APP_BUNDLE_LIB_RE = re.compile(r".*/(lib[a-zA-Z0-9_]*\.so(\.\d+)*)$")

# 데스크톱/GUI 앱이 시작 시 항상 건드리는 시스템 표준 파일
DESKTOP_STARTUP_TOKENS = {
    "/etc/lsb-release", "/etc/localtime", "/etc/mailcap",
    "/etc/nsswitch.conf", "/etc/locale.alias", "/etc/gnome/defaults.list",
    "/etc/fonts/conf.avail/", "/etc/fonts/conf.d/",
    "/etc/fonts/fonts.conf", 
    "/var/lib/dbus/machine-id",
    "/proc/meminfo", "/sys/devices/system/cpu",
    "/usr/share/fonts/", "/usr/share/sounds/",
    "/usr/local/share/applications/mimeinfo.cache",
    "/.local/share/applications/mimeinfo.cache",
}

# 데스크톱 환경 리소스 (테마, 런처 등)
DESKTOP_RESOURCE_TOKENS = {
    "/usr/share/applications/", "/usr/share/themes/", "/usr/share/icons/",
    ".desktop", "/pixmaps", "/share/applications", "/mimeapps.list",
}

# 네트워크 설정/DNS 
NETWORK_CONFIG_TOKENS = {
    "/etc/hosts", "/run/resolvconf/resolv.conf", "/etc/resolv.conf", "/etc/host.conf",
}

GENERIC_TOPLEVEL_DIRS = {
    "/", "/etc", "/usr", "/var", "/var/log", "/root",
    "/root/Documents", "/tmp", "/dev", "/home", "/home/admin", "/usr/share",
}

# 사운드/오디오 관련
AUDIO_TOKENS = {
    "/dev/gtx_alsa", "/dev/snd/", "/.pulse", "/etc/pulse/",
    "/usr/lib/mozilla/plugins",
}
# 오디오 디바이스는 문자열 정확도에 의존하지 말고 패턴으로 넓게 잡기
_ALSA_DEVICE_RE = re.compile(r"^/dev/.*alsa.*$", re.IGNORECASE)

# /proc/PID/task/TID/... 형태 스레드별 가상 파일
_PROC_TASK_RE = re.compile(
    r"^/proc/\d+/task/\d+/(stat|status|cmdline|maps)$"
)

# /run/shm 디렉토리 자체 (하위 파일은 기존 _SHM_RE가 처리)
_SHM_DIR_EXACT = {"/run/shm"}

# /lib, /usr/lib, /lib64 밑의 공유 라이브러리(.so, .so.1 등)
_SHARED_LIB_RE = re.compile(r"^(/lib(64)?|/usr/lib)(/.*)?\.so(\.\d+)*$")
_SHARED_LIB_RE = re.compile(r"^(/lib(64)?|/usr/lib)(/.*)?\.(so(\.\d+)*|pyc|pyo|h)$")

# GTK/GNOME 데스크톱 초기화 시 항상 건드리는 캐시/설정 (정확 일치 X, 패턴 포함)
GTK_DESKTOP_TOKENS = {
    "/gdk-pixbuf-2.0/", "loaders.cache",
    "/gtk-3.0/", "immodules.cache", "settings.ini",
    "/gio/modules/", "giomodule.cache",
    "/var/cache/fontconfig/",
    "/etc/fonts/conf.d/", "/etc/fonts/conf.d",
    "/.config/user-dirs.dirs",
    "/etc/drirc",
    "channel-prefs.js",
    "/browser/chrome/icons/default/",
    "/gconv/gconv-modules.cache", "/pango/1.6.0/",
    "/usr/lib/locale/locale-archive", "/gio/modules",
    "/.fontconfig/", "cache-3", "cache-2", "cache-1",
}

# gvfs 원격 볼륨 모니터 (파일시스템 자동탐색 데몬)
GVFS_MONITOR_TOKENS = {
    "/usr/share/gvfs/remote-volume-monitors/",
    "/usr/share/gvfs/remote-volume-monitors",
}

# /proc 가상 파일 중 PID 없이 전역으로 존재하는 것들
PROC_GLOBAL_TOKENS = {
    "/proc/filesystems", "/proc/cpuinfo",
}
_PROC_NET_RE = re.compile(r"^/proc/\d+/net/.*$")

# mimeapps.list의 임시 파일(원자적 쓰기 시 랜덤 suffix가 붙음)
_MIMEAPPS_TMP_RE = re.compile(r".*/mimeapps\.list\.[A-Za-z0-9]+$")

# Python 표준 라이브러리 소스 (.py) — 프로그램 시작 시 항상 로드
_PYTHON_STDLIB_RE = re.compile(r"^/usr/lib/python2\.7/.*\.py$")

# 공유 메모리 세그먼트 (chromium, pulseaudio 등이 매번 랜덤 이름으로 생성)
_SHM_RE = re.compile(r"^/run/shm/.*$")

# .pth 파일 (파이썬 패키지 경로 등록, 어디에 있든)
_PTH_FILE_RE = re.compile(r".*\.pth$")

# 확장 (부분 문자열 토큰)
MISC_DESKTOP_TOKENS = {
    "/.pulse-cookie", "/.pulse/",
    "/usr/share/xul-ext/", "/xul-ext/ubufox/",
    "/.cache/event-sound-cache", "/.cache/fontconfig/",
    "/.mozilla/native-messaging-hosts/",
    "/usr/share/locale-langpack/", "LC_MESSAGES",
    "/usr/share/glib-2.0/schemas/gschemas.compiled",
    "/usr/share/mime/",
    "/usr/share/pyshared/",
    "/home/admin/Downloads/firefox/dictionaries",
    "/home/admin/Downloads/firefox/chrome.manifest",
    "/home/admin/Downloads/firefox/update.test",
    "/home/admin/Downloads/firefox/browser/extensions/",
    "/home/admin/Downloads/firefox/browser/features/",
    "/.config/dconf/user", "/.cache/dconf/user",
    "/usr/bin/dbus-launch", "/dev/null",
    "/etc/xul-ext/", "/usr/share/icons",
    "/tmp/firefox_", "_.parentlock",
    "/var/tmp", "/etc/mime.types",
    "/home/admin/.local/share/mime/mime.cache",
}

# /proc/PID/mounts 도 PID별로 매번 다르게 찍히는 거 방지
_PROC_VIRTUAL_RE = re.compile(
    r"^/proc/\d+/(maps|mountinfo|mounts|status|stat|cmdline|environ|fd(/.*)?)$"
)

_ALL_SUBSTRING_TOKENS = (
    INFRA_STOPLIST_TOKENS | BROWSER_PROFILE_TOKENS | FIREFOX_BUNDLE_TOKENS |
    DESKTOP_RESOURCE_TOKENS | NETWORK_CONFIG_TOKENS | DESKTOP_STARTUP_TOKENS |
    GTK_DESKTOP_TOKENS | GVFS_MONITOR_TOKENS | MISC_DESKTOP_TOKENS |
    PYTHON_INFRA_TOKENS | AUDIO_TOKENS
)
_COMBINED_TOKEN_RE = re.compile(
    "|".join(re.escape(tok) for tok in _ALL_SUBSTRING_TOKENS)
)

@lru_cache(maxsize=None)
def _is_infra_noise(label):
    if not label:
        return False
    if label in GENERIC_TOPLEVEL_DIRS or label in PROC_GLOBAL_TOKENS:
        return True
    if label in _SHM_DIR_EXACT:
        return True
    if _ALSA_DEVICE_RE.match(label):
        return True
    if _SHARED_LIB_RE.match(label):
        return True
    if _PROC_VIRTUAL_RE.match(label):
        return True
    if _PROC_TASK_RE.match(label):
        return True
    if _PROC_NET_RE.match(label):
        return True
    if _APP_BUNDLE_LIB_RE.match(label):
        return True
    if _MIMEAPPS_TMP_RE.match(label):
        return True
    if _PYTHON_STDLIB_RE.match(label):
        return True
    if _SHM_RE.match(label):
        return True
    if _PTH_FILE_RE.match(label):
        return True
    if _COMBINED_TOKEN_RE.search(label):   # 통합 정규식 쓰고 있다면 세트에 위 추가분 다 넣기
        return True
    return False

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
DEFAULT_UNRESOLVED_POLICY = "drop"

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
                max_nodes=None, edge_detail="simple", filter_infra=True):
    """
    edge_detail: "simple"   -> 노드쌍당 엣지 1개, label_counts에 세부 집계 보존
                 "detailed" -> event_type별로 별도 엣지 (기존 방식)
    """
    nodes = {}   # key -> node dict
    edges = {}   # (src, dst, label) -> edge dict

    dropped_edges = 0
    dropped_nodes = set()
    dropped_infra_edges = 0        # 추가: 인프라 필터로 버려진 엣지 카운트
    dropped_infra_nodes = set()    # 추가

    def touch_node(key, label, ntype, ts):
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
                "self_loop_count": 0,
                "self_loop_labels": {},
            }
        n["event_count"] += 1
        if ts is not None:
            if n["first_seen"] is None or ts < n["first_seen"]:
                n["first_seen"] = ts
            if n["last_seen"] is None or ts > n["last_seen"]:
                n["last_seen"] = ts
        return n

    def touch_edge(src, dst, label, ts, event_uuid):
        edge_key = (src, dst) if edge_detail == "simple" else (src, dst, label)
        e = edges.get(edge_key)
        if e is None:
            e = edges[edge_key] = {
                "source": src, "target": dst,
                "label": label,
                "weight": 0, "first_seen": ts, "last_seen": ts,
                "sample_event": event_uuid,
                "label_counts": {},
            }
        e["weight"] += 1
        e["label_counts"][label] = e["label_counts"].get(label, 0) + 1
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

        src_label = r.get("src_label") or src_key
        dst_label = r.get("dst_label") or dst_key

        # ---- 인프라 노이즈 필터 (미해석 정책보다 먼저 체크) ----------------
        if filter_infra and (_is_infra_noise(src_label) or _is_infra_noise(dst_label)):
            if _is_infra_noise(src_label):
                dropped_infra_nodes.add(src_key)
            if _is_infra_noise(dst_label):
                dropped_infra_nodes.add(dst_key)
            dropped_infra_edges += 1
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
        if src_key == dst_key:
            # self-loop: 그래프에는 안 그리고 노드에 카운트만 누적
            sn["self_loop_count"] += 1
            sn["self_loop_labels"][etype] = sn["self_loop_labels"].get(etype, 0) + 1
        else:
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
            "edge_detail": edge_detail,
            "weight_total": sum(e["weight"] for e in edges.values()),
            "unresolved_policy": unresolved_policy,
            "unresolved_dropped_nodes": len(dropped_nodes),
            "unresolved_dropped_edges": dropped_edges,
            "infra_filter_enabled": filter_infra,          # 추가
            "infra_dropped_nodes": len(dropped_infra_nodes), # 추가
            "infra_dropped_edges": dropped_infra_edges,      # 추가
            "truncated": truncated,
            "type_counts": _count_types(nodes),
            "self_loop_total": sum(n["self_loop_count"] for n in nodes.values()),
        },
    }


def _finalize_nodes(nodes):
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
            "self_loop_count": n["self_loop_count"],
            "self_loop_labels": n["self_loop_labels"],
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
        if n.get("self_loop_count", 0) > 0:
            caption = f"{caption}  ↻{n['self_loop_count']}"
        nodes.append({"data": {
            "id": n["key"],
            "label": n["type"],
            "name": caption,
            "node_key": n["key"],
            "event_count": n["event_count"],
            "member_count": n["member_count"],
            "scenarios": ", ".join(n["scenarios"]),
            "self_loop_count": n.get("self_loop_count", 0),
        }})

    for i, e in enumerate(graph["edges"]):
        counts = e.get("label_counts", {})
        if len(counts) > 1:
            # 라벨 여러 종류 -> 종류 수 + 총 건수만 요약
            #name = f"{e['label']} 등 {len(counts)}종 (x{e['weight']})"
            name = f"{e['weight']}건 ({len(counts)}종)"
            label = "MULTI"
            # 라벨별 건수를 사람이 읽을 수 있는 문자열로 변환 (건수 내림차순)
            detail_str = ", ".join(
                f"{lbl} ({cnt}건)" for lbl, cnt in sorted(counts.items(), key=lambda x: -x[1])
            )
        else:
            name = f"{e['label']} (x{e['weight']})"
            label = e["label"]
            detail_str = f"{e['label']} ({e['weight']}건)"

        edges.append({"data": {
            "id": f"e{i}",
            "source": e["source"],
            "target": e["target"],
            "label": label,
            "name": name,
            "weight": e["weight"],
            "type_detail": detail_str,   # <- dict 대신 사람이 읽는 문자열
        }})

    return {"nodes": nodes, "edges": edges}


def get_edge_labels(graph):
    """EdgeStyle 생성을 위한 라벨 목록."""
    return sorted({e["label"] for e in graph["edges"]})


def get_node_types(graph):
    """NodeStyle 생성을 위한 타입 목록."""
    return sorted({n["type"] for n in graph["nodes"]})

# ---------------------------------------------------------------------------
# AI 요약 전에 한번 json으로 필드 축약해서 넘기기
# ---------------------------------------------------------------------------
def to_ai_context(graph, max_nodes=50, max_edges=80):
    """
    AI 요약/채팅용으로 축약된 JSON.
    '사건이 어떤 순서로 벌어졌는지' 서술형 요약이 목적이므로,
    엣지는 weight(빈도)가 아니라 first_seen(발생 시각) 기준으로 정렬한다.
    (max_nodes/max_edges 상한, 자르는 전략은 실데이터 규모 확인 후 재조정 예정)
    """
    import db

    if not graph:
        return {"nodes": [], "edges": [], "summary_stats": {}}

    nodes = sorted(graph.get("nodes", []), key=lambda n: -n["event_count"])[:max_nodes]
    edges_all = [e for e in graph.get("edges", []) if e.get("first_seen") is not None]
    edges = sorted(edges_all, key=lambda e: e["first_seen"])[:max_edges]

    return {
        "nodes": [
            {"id": n["key"], "type": n["type"], "label": n["label"], "event_count": n["event_count"]}
            for n in nodes
        ],
        "edges": [
            {
                "source": e["source"], "target": e["target"], "label": e["label"],
                "weight": e["weight"],
                "first_seen": db.nanos_to_utc_str(e.get("first_seen")),
                "last_seen": db.nanos_to_utc_str(e.get("last_seen")),
            }
            for e in edges
        ],
        "summary_stats": {
            "node_count": graph.get("stats", {}).get("node_count", len(nodes)),
            "edge_count": graph.get("stats", {}).get("edge_count", len(edges)),
            "event_total": graph.get("stats", {}).get("weight_total", 0),
        },
    }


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
