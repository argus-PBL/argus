import streamlit as st
import os
import base64

# 1. 데이터 및 설정값
INCIDENTS = [
    {"id": "INC-001", "name": "mimikatz.exe detected as InfoStealer", "severity": "High", "status": "Unread", "ai": "A tool that steals passwords was found running.", "detail": "mimikatz는 시스템 메모리에서 계정 자격 증명을 탈취하는 데 널리 쓰이는 도구입니다. 이 프로세스 실행은 공격자가 이미 호스트에 접근했을 가능성을 의미합니다.", "responded": False},
    {"id": "INC-002", "name": "GPPInstaller.exe detected as Ransomware", "severity": "High", "status": "In Progress", "ai": "A suspicious installer tried to encrypt files.", "detail": "정상 설치 프로그램으로 위장한 실행 파일이 다수의 문서를 암호화하려 시도했습니다. 랜섬웨어의 전형적인 초기 행위입니다.", "responded": True},
    {"id": "INC-003", "name": "Accounting app executed a suspicious file", "severity": "Medium", "status": "Unread", "ai": "An accounting program executed an unusual file.", "detail": "회계 프로그램이 평소와 다른 위치에서 알 수 없는 실행 파일을 실행했습니다. 정상 업데이트일 수도 있으나 확인이 필요합니다.", "responded": False},
    {"id": "INC-004", "name": "Unusual outbound connection from host", "severity": "Low", "status": "Resolved", "ai": "A host connected to an unfamiliar external address.", "detail": "호스트가 평소 통신하지 않던 외부 IP로 연결을 시도했습니다. 이미 대응이 완료된 사건입니다.", "responded": True},
]

SEV_COLOR = {"High": "🔴", "Medium": "🟡", "Low": "🔵"}
STATUSES = ["Unread", "In Progress", "Resolved"]
ACTIONS = {
    "INC-001": [("프로세스 종료 (mimikatz.exe)", "해당 프로세스를 즉시 중단합니다."), ("호스트 격리", "이 호스트를 네트워크에서 분리합니다.")],
    "INC-002": [("프로세스 종료 (GPPInstaller.exe)", "암호화 시도를 중단합니다."), ("호스트 격리", "확산을 막기 위해 네트워크에서 분리합니다."), ("파일 복원", "암호화된 파일의 백업 복원을 시도합니다.")],
    "INC-003": [("파일 격리", "의심 파일을 격리 보관합니다.")],
    "INC-004": [("네트워크 연결 차단", "해당 외부 주소로의 연결을 차단합니다.")],
}
ALLOWLIST = [
    {"item": "backup_agent.exe", "reason": "정기 백업 도구", "date": "2026-01-02", "hidden": 3},
    {"item": "update_service.exe", "reason": "자동 업데이트", "date": "2026-01-05", "hidden": 41},
    {"item": "monitor.dll", "reason": "내부 모니터링", "date": "2026-01-08", "hidden": 7},
]

# 2. 그래프 설정
try:
    from st_link_analysis import st_link_analysis, NodeStyle, EdgeStyle
    HAS_GRAPH = True
    NODE_STYLES = [NodeStyle("HOST", "#58a6ff", "name"), NodeStyle("PROCESS", "#f0883e", "name"), NodeStyle("FILE", "#e6edf3", "name")]
    EDGE_STYLES = [EdgeStyle("SPAWNED", caption=True), EdgeStyle("WROTE", caption=True)]
except Exception:
    HAS_GRAPH = False
    NODE_STYLES, EDGE_STYLES = [], []

# 3. 공통 함수들
def get_base64_image(image_filename):
    # 실행 중인 파일(utils.py)의 위치를 기준으로 image 폴더 내의 파일을 찾습니다.
    # 이렇게 하면 코드가 어떤 PC에 있든 상관없이 항상 해당 경로를 찾아갑니다.
    current_dir = os.path.dirname(os.path.abspath(__file__))
    full_path = os.path.join(current_dir, "image", image_filename)
    
    if os.path.exists(full_path):
        with open(full_path, "rb") as img_file:
            return f"data:image/png;base64,{base64.b64encode(img_file.read()).decode()}"
    return None

def render_top_header():
    # 파일 경로 설정 (절대 경로 보장)
    current_dir = os.path.dirname(os.path.abspath(__file__))
    logo_path = os.path.join(current_dir, "image", "argus.png")
    
    # 1. 파일 존재 여부 먼저 확인
    if os.path.exists(logo_path):
        # st.image가 HTML 직접 주입보다 안정적입니다
        st.markdown(f"""
            <div style='display: flex; align-items: center; gap: 15px; margin-bottom: 20px;'>
                <img src='data:image/png;base64,{base64.b64encode(open(logo_path, "rb").read()).decode()}' width='50'>
                <h1 style='margin: 0; padding: 0;'>ARGUS</h1>
            </div>
        """, unsafe_allow_html=True)
    else:
        # 파일이 없을 경우 대비
        st.markdown("<h1>ARGUS</h1>", unsafe_allow_html=True)
        st.error(f"로고 파일을 찾을 수 없습니다: {logo_path}")

def render_custom_metric(col, icon_filename, label, value, sub_text):
    # CSS 스타일을 포함한 마크다운 (kpi-block 스타일 정의 추가)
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

def get_incident(inc_id):
    return next(i for i in st.session_state.incidents if i["id"] == inc_id)

def render_graph(inc_id, height=350):
    if HAS_GRAPH:
        data = {"nodes": [{"data": {"id": "host", "label": "HOST", "name": "TheBorg-PHX"}}, {"data": {"id": "proc", "label": "PROCESS", "name": inc_id}}, {"data": {"id": "file", "label": "FILE", "name": "payload.bin"}}],
                "edges": [{"data": {"id": "e1", "source": "host", "target": "proc", "label": "SPAWNED"}}, {"data": {"id": "e2", "source": "proc", "target": "file", "label": "WROTE"}}]}
        st_link_analysis(data, layout="cose", node_styles=NODE_STYLES, edge_styles=EDGE_STYLES, height=height)
    else:
        st.info("그래프 컴포넌트가 설치되지 않았습니다.")