import os
import json
import base64
import streamlit as st
from streamlit_echarts import st_echarts

# 1. 데이터 및 설정값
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
    
    # 일치하는 인시던트가 없을 경우 StopIteration 대신 None을 반환하도록 수정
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

# 3. Apache ECharts를 활용한 가독성 높은 공격 경로 그래프 렌더링 함수
def render_json_graph(raw_json, height=460):
    nodes_data = raw_json.get("nodes", []) if raw_json else []
    edges_data = raw_json.get("edges", []) if raw_json else []
    
    if not nodes_data:
        st.warning("Neo4j에서 불러온 실시간 공격 시나리오 데이터가 없습니다.")
        return None

    echarts_nodes = []
    echarts_edges = []
    
    # 노드 데이터 변환 및 색상 지정 로직
    for node in nodes_data:
        n_data = node.get("data", node)
        n_id = str(n_data.get("id"))
        n_name = str(n_data.get("name", "Unknown"))
        
        # 색상 자동 판별
        is_ip_or_net = any(char.isdigit() for char in n_name) and ("." in n_name or ":" in n_name) and len(n_name.split('.')) == 4
        is_path_or_file = "/" in n_name or "\\" in n_name or n_name.endswith(".exe") or n_name.endswith(".dll")
        
        if is_ip_or_net:
            node_color = "#EF4444"  # 빨간색 (IP / 네트워크)
        elif is_path_or_file:
            node_color = "#3B82F6"  # 파란색 (파일 / 경로 / 프로세스)
        else:
            node_color = "#10B981"  # 초록색 (기타 컴포넌트)

        echarts_nodes.append({
            "id": n_id,
            "name": n_name,
            "symbolSize": 36,
            "itemStyle": {"color": node_color},
            "label": {
                "show": True,
                "position": "bottom",
                "formatter": "{b}",
                "color": "#ffffff",
                "fontSize": 11
            }
        })
        
    # 엣지 데이터 변환
    for edge in edges_data:
        e_data = edge.get("data", edge)
        src = str(e_data.get("source") or e_data.get("from"))
        tgt = str(e_data.get("target") or e_data.get("to"))
        e_label = str(e_data.get("label", ""))
        
        echarts_edges.append({
            "source": src,
            "target": tgt,
            "label": {
                "show": True,
                "formatter": e_label,
                "fontSize": 9,
                "color": "#94a3b8"
            },
            "lineStyle": {
                "color": "#475569",
                "curveness": 0.2
            }
        })

    # ECharts 레이아웃 설정 (물리 엔진 가중치를 주어 노드 간 겹침 방지)
    options = {
        "backgroundColor": "transparent",
        "tooltip": {
            "trigger": "item",
            "formatter": "<b>{b}</b>"
        },
        "series": [{
            "type": "graph",
            "layout": "force",
            "data": echarts_nodes,
            "links": echarts_edges,
            "roam": True,
            "draggable": True,
            "force": {
                "repulsion": 350,   # 노드끼리 서로 밀어내는 힘을 키워 간격을 넓힘
                "edgeLength": 130   # 연결선 기본 길이 확보
            },
            "lineStyle": {
                "color": "source",
                "curveness": 0.2
            }
        }]
    }

    return st_echarts(options=options, height=f"{height}px")