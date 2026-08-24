import os
import json
import base64
import streamlit as st
from st_link_analysis import EdgeStyle, NodeStyle, st_link_analysis

# 페이지 기본 설정 (와이드 레이아웃 적용)
st.set_page_config(layout="wide", page_title="ARGUS")

# INCIDENTS랑 get_incident는 app.py에서 사용중
INCIDENTS = [
    {"id": "INC-001", "name": "phishing email", "severity": "High", "status": "Unread", "responded": False, "scenario_id": "10303"},
    {"id": "INC-002", "name": "GPPInstaller.exe detected as Ransomware", "severity": "High", "status": "In Progress", "responded": True, "scenario_id": "10311"},
    {"id": "INC-003", "name": "Accounting app executed a suspicious file", "severity": "Medium", "status": "Unread", "responded": False, "scenario_id": "10406"},
    {"id": "INC-004", "name": "Unusual outbound connection from host", "severity": "Low", "status": "Resolved", "responded": True, "scenario_id": "10408"}
]
STATUSES = ["Unread", "In Progress", "Resolved"]
ACTIONS = {
    "INC-001": [("프로세스 종료 (phishing email)", "해당 프로세스를 즉시 중단합니다."), ("호스트 격리", "이 호스트를 네트워크에서 분리합니다.")],
    "INC-002": [("프로세스 종료 (GPPInstaller.exe)", "암호화 시도를 중단합니다."), ("호스트 격리", "확산을 막기 위해 네트워크에서 분리합니다."), ("파일 복원", "암호화된 파일의 백업 복원을 시도합니다.")],
    "INC-003": [("파일 격리", "의심 파일을 격리 보관합니다.")],
    "INC-004": [("네트워크 연결 차단", "해당 외부 주소로의 연결을 차단합니다.")],
}
ALLOWLIST = [
    {"item": "backup_agent.exe", "reason": "정기 백업 도구", "date": "2026-01-02", "hidden": 3},
    {"item": "update_service.exe", "reason": "자동 업데이트", "date": "2026-01-05", "hidden": 41},
    {"item": "monitor.dll", "reason": "내부 모니터링", "date": "2026-01-08", "hidden": 7},
]

# 2. 공통 UI 및 이미지 함수들
def get_base64_image(image_filename):
    current_dir = os.path.dirname(os.path.abspath(__file__))
    full_path = os.path.join(current_dir, "image", image_filename)
    
    if os.path.exists(full_path):
        with open(full_path, "rb") as img_file:
            return f"data:image/png;base64,{base64.b64encode(img_file.read()).decode()}"
    return None

def get_incident(inc_id):
    incidents = st.session_state.get("incidents", INCIDENTS)
    return next((i for i in incidents if i["id"] == inc_id), None)

def render_top_header():
    current_dir = os.path.dirname(os.path.abspath(__file__))
    logo_path = os.path.join(current_dir, "image", "argus.png")
    
    if st.session_state.get("show_suppress_toast", False):
        st.toast("Alert suppressed successfully!", icon="✅")
        st.session_state.show_suppress_toast = False
        
    col_brand, col_popover = st.columns([11.5, 0.5])
    
    with col_brand:
        logo_src = get_base64_image("argus.png")
        if logo_src:
            st.markdown(f"""
                <div style="display: flex; align-items: center; gap: 12px; margin-bottom: 10px;">
                    <img src="{logo_src}" width="38" style="display: block; vertical-align: middle;">
                    <h2 style="margin: 0; padding: 0; color: #ffffff; font-weight: 700; line-height: 1.2;">ARGUS</h2>
                </div>
            """, unsafe_allow_html=True)
        else:
            st.markdown("<h2 style='color: #ffffff; margin: 0;'>ARGUS</h2>", unsafe_allow_html=True)

def render_custom_metric(col, icon_filename, label, value, sub_text):
    img_src = get_base64_image(icon_filename)
    icon_html = f"<img src='{img_src}' width='40' style='filter: invert(1);'>" if img_src else ""
    
    col.markdown(f"""
        <style>
            .kpi-block {{
                background-color: #0e1117;
                padding: 20px;
                border-radius: 10px;
                border: 1px solid #262730;
                margin-bottom: 10px;
            }}
        </style>
        <div class='kpi-block'>
            <div style='display: flex; align-items: center; gap: 15px;'>
                {icon_html}
                <div>
                    <div style='font-size: 13px; color: #94a3b8;'>{label}</div>
                    <div style='font-size: 24px; font-weight: 700; color: #ffffff;'>{value}</div>
                </div>
            </div>
            <div style='font-size: 11px; color: #64748b; margin-top: 10px;'>{sub_text}</div>
        </div>
    """, unsafe_allow_html=True)

# # 3. st-link-analysis를 활용한 그래프 렌더링 함수
# def render_json_graph(raw_json, height=600):
#     if not raw_json:
#         st.warning("표시할 시나리오 데이터가 없습니다.")
#         return None

#     if isinstance(raw_json, dict):
#         nodes_data = raw_json.get("nodes", [])
#         edges_data = raw_json.get("edges", [])
#     elif isinstance(raw_json, list):
#         nodes_data = []
#         edges_data = raw_json
#     else:
#         nodes_data = []
#         edges_data = []

#     if not nodes_data and not edges_data:
#         st.warning("표시할 그래프 데이터에 노드가 없습니다.")
#         return None

#     nodes_list = []
#     edges_list = []
#     processed_node_ids = set()
#     processed_edges = set()
#     unique_labels = set()

#     for node in nodes_data:
#         n_data = node.get("data", node) if isinstance(node, dict) else node
#         if not isinstance(n_data, dict):
#             continue

#         n_id = str(n_data.get("id", "")).strip()
#         if not n_id or n_id in processed_node_ids:
#             continue
#         processed_node_ids.add(n_id)

#         n_label = str(n_data.get("label", "Entity")).strip()
#         n_caption = str(n_data.get("name", n_id)).strip()

#         nodes_list.append({
#             "id": n_id,
#             "label": n_label,
#             "caption": n_caption,
#             "properties": n_data.get("properties", n_data)
#         })

#     for edge in edges_data:
#         e_data = edge.get("data", edge) if isinstance(edge, dict) else edge
#         if not isinstance(e_data, dict):
#             continue

#         src = str(e_data.get("source", "")).strip()
#         tgt = str(e_data.get("target", "")).strip()
#         e_label = str(e_data.get("label", "RELATED")).strip()

#         if not src or not tgt:
#             continue

#         if e_label:
#             unique_labels.add(e_label)

#         edge_key = (src, tgt, e_label)
#         if edge_key not in processed_edges:
#             processed_edges.add(edge_key)
#             edges_list.append({
#                 "source": src,
#                 "target": tgt,
#                 "label": e_label
#             })

#     if not nodes_list:
#         st.warning("파싱된 노드가 없습니다.")
#         return None

#     edge_styles = [
#         EdgeStyle(label=lbl, color="#a0aec0") for lbl in unique_labels
#     ]
#     if not edge_styles:
#         edge_styles = [EdgeStyle(label="RELATED", color="#a0aec0")]

#     all_elements = []
#     for n in nodes_list:
#         all_elements.append({"data": n})
#     for e in edges_list:
#         all_elements.append({"data": e})

#     return st_link_analysis(
#         elements=all_elements,
#         edge_styles=edge_styles,
#         height=height
#     )

# ---------------------------------------------------------------------------
# [NEW] DB 기반 그래프 렌더링 render_json_graph 사용하지 않고 -> render_graph로 변경(json 안 만듦)
# ---------------------------------------------------------------------------
NODE_STYLE_SPEC = {
    "PROCESS":    ("#58a6ff", "memory"),
    "FILE":       ("#3fb950", "description"),
    "NETFLOW":    ("#f0883e", "lan"),
    "MEMORY":     ("#a371f7", "memory"),
    "UNRESOLVED": ("#6e7681", "help"),
    "PRINCIPAL":  ("#db61a2", "person"),
    "UNKNOWN":    ("#6e7681", "help"),
}

EDGE_COLOR_DEFAULT = "#8b949e"


def render_graph(graph, height=420, key="graph", layout="cose",
                 max_nodes_warn=300):
    """
    graph: graph_builder.build_graph() 결과
    반환: 사용자가 노드를 확장(더블클릭)했을 때 그 노드 키, 없으면 None
    """
    from graph_builder import to_elements, get_edge_labels, get_node_types

    if not graph or not graph.get("nodes"):
        st.warning("표시할 그래프 데이터가 없습니다. 기간·필터 조건을 확인하세요.")
        return None

    n_cnt = len(graph["nodes"])
    if n_cnt > max_nodes_warn:
        st.warning(f"노드가 {n_cnt}개입니다. 기간을 좁히거나 필터를 적용하면 보기 편합니다.")

    elements = to_elements(graph)

    node_styles = []
    for t in get_node_types(graph):
        color, icon = NODE_STYLE_SPEC.get(t, NODE_STYLE_SPEC["UNKNOWN"])
        node_styles.append(NodeStyle(t, color, "name", icon))

    edge_styles = [EdgeStyle(lbl, caption="name", directed=True)
                   for lbl in get_edge_labels(graph)]

    result = st_link_analysis(
        elements=elements,
        layout=layout,
        node_styles=node_styles,
        edge_styles=edge_styles,
        height=height,
        key=key,
        node_actions=["expand"],   # 더블클릭 시 파이썬으로 노드 id 반환
    )
    return _extract_clicked_node(result)


def _extract_clicked_node(result):
    """컴포넌트 반환값에서 노드 id 하나를 안전하게 추출."""
    if not result or not isinstance(result, dict):
        return None
    data = result.get("data", result)
    for k in ("node_ids", "target_id", "id", "nodes"):
        v = data.get(k) if isinstance(data, dict) else None
        if isinstance(v, list) and v:
            return str(v[0])
        if isinstance(v, str):
            return v
    return None


def render_node_detail(node_key, start_ns, end_ns, scenario_ids=None):
    """노드에 병합된 모든 엔티티 속성 + 이벤트 통계 표시."""
    import pandas as pd
    import db

    members = db.fetch_node_members(node_key, scenario_ids)
    st.markdown(f"##### 🔎 `{node_key}`")
    if not members:
        st.info("이 노드에 해당하는 원본 레코드가 없습니다 (저장하지 않는 타입).")
        return

    st.caption(f"병합된 레코드 {len(members)}건")

    dtypes = {m["datum_type"] for m in members}
    if "Subject" in dtypes:
        cols = ["uuid", "tgid", "cid", "ppid", "path", "cmd_line",
                "start_timestamp_nanos", "parent_subject_uuid",
                "local_principal_uuid", "scenario_id"]
    elif "FileObject" in dtypes:
        cols = ["uuid", "inode", "filename", "scenario_id"]
    elif "NetFlowObject" in dtypes:
        cols = ["uuid", "local_address", "local_port",
                "remote_address", "remote_port", "scenario_id"]
    else:
        cols = ["uuid", "datum_type", "scenario_id"]

    df = pd.DataFrame(members)
    df = df[[c for c in cols if c in df.columns]]
    if "start_timestamp_nanos" in df.columns:
        df["start_time"] = df["start_timestamp_nanos"].apply(
            lambda v: db.nanos_to_utc_str(v) if v else "")
        df = df.drop(columns=["start_timestamp_nanos"])
    st.dataframe(df, use_container_width=True, hide_index=True)

    stats = db.fetch_node_event_stats(node_key, start_ns, end_ns, scenario_ids)
    if stats:
        with st.expander(f"이벤트 통계 ({sum(s['total'] for s in stats)}건)"):
            st.dataframe(pd.DataFrame(stats), use_container_width=True,
                         hide_index=True)