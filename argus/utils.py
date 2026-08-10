import os
import base64
import streamlit as st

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
    current_dir = os.path.dirname(os.path.abspath(__file__))
    full_path = os.path.join(current_dir, "image", image_filename)
    
    if os.path.exists(full_path):
        with open(full_path, "rb") as img_file:
            return f"data:image/png;base64,{base64.b64encode(img_file.read()).decode()}"
    return None

# st.dialog 데코레이터를 이용해 안정적으로 동작하는 알림 억제 모달창
@st.dialog("Suppress Alert")
def open_suppress_dialog():
    # 실제 Unread 상태인 사건들을 불러와서 단일 리스트로 표시
    unread_incidents = [inc for inc in st.session_state.get("incidents", INCIDENTS) if inc.get("status") == "Unread"]
    
    st.markdown("#### Detected Alerts List")
    if unread_incidents:
        for inc in unread_incidents:
            st.markdown(f"- ⚠️ **{inc['name']}**")
    else:
        st.markdown("<span style='color: #8b949e; font-size: 13px;'>No unread alerts found.</span>", unsafe_allow_html=True)
        
    st.markdown("---")
    
    suppress_scope = st.radio(
        "Suppress Scope",
        [
            "Suppress this specific alert (host based)",
            "Suppress this alert once for all hosts"
        ],
        label_visibility="collapsed"
    )
    
    opt3 = st.checkbox("Suppress for duration")
    
    duration_options = ["1 hour", "1 day", "1 week", "Indefinitely", "Custom"]
    duration = st.radio(
        "Duration",
        duration_options,
        label_visibility="collapsed",
        disabled=not opt3
    )
    
    if opt3 and duration == "Custom":
        col_c1, col_c2 = st.columns([2, 1])
        with col_c1:
            custom_value = st.slider("Custom Value", min_value=1, max_value=90, value=10, label_visibility="collapsed")
        with col_c2:
            custom_unit = st.selectbox("Unit", ["Minutes", "Hours", "Days", "Weeks"], label_visibility="collapsed")
    
    st.markdown("<br>", unsafe_allow_html=True)
    reason = st.text_area(
        "Reason for suppression (optional):",
        placeholder="Enter the reason for suppressing this alert...",
        max_chars=500
    )
    
    c_cancel, c_submit = st.columns(2)
    with c_cancel:
        if st.button("Cancel", use_container_width=True):
            st.rerun()
    with c_submit:
        if st.button("Suppress", type="primary", use_container_width=True):
            st.session_state.show_suppress_toast = True
            st.rerun()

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
            
    with col_popover:
        # [수정] 세션 상태에 저장된 incidents를 기반으로 Unread 개수를 동적으로 계산
        current_incidents = st.session_state.get("incidents", INCIDENTS)
        unread_count = sum(1 for inc in current_incidents if inc.get("status") == "Unread")
        
        st.markdown("""
            <style>
                .bell-btn-wrapper {
                    display: flex;
                    justify-content: flex-end;
                    margin-top: 5px;
                }
            </style>
        """, unsafe_allow_html=True)
        
        btn_label = f"🔔  {unread_count}" if unread_count > 0 else "🔔"
        
        if st.button(btn_label, use_container_width=True, key="bell_notification_btn"):
            open_suppress_dialog()
            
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

def get_incident(inc_id):
    return next(i for i in st.session_state.incidents if i["id"] == inc_id)

def render_graph(inc_id, height=350):
    if HAS_GRAPH:
        data = {"nodes": [{"data": {"id": "host", "label": "HOST", "name": "TheBorg-PHX"}}, {"data": {"id": "proc", "label": "PROCESS", "name": inc_id}}, {"data": {"id": "file", "label": "FILE", "name": "payload.bin"}}],
                "edges": [{"data": {"id": "e1", "source": "host", "target": "proc", "label": "SPAWNED"}}, {"data": {"id": "e2", "source": "proc", "target": "file", "label": "WROTE"}}]}
        st_link_analysis(data, layout="cose", node_styles=NODE_STYLES, edge_styles=EDGE_STYLES, height=height)
    else:
        st.info("그래프 컴포넌트가 설치되지 않았습니다.")
        
# AI 챗봇 응답 생성 함수
def get_ai_chat_response(incident_name, incident_detail, user_prompt):
    # TODO: OpenAI API 등 실제 AI 모델 호출 코드를 여기에 작성
    # 예시:
    # response = openai.ChatCompletion.create(...)
    # return response.choices[0].message.content
    
    # 임시로 사용자의 질문을 반영한 동적 응답 생성
    return f"'{incident_name}' 사건과 관련하여 질문하신 내용('{user_prompt}')을 분석한 결과입니다. 현재 탐지된 로그와 시스템 상태를 검토했을 때 추가적인 위협 흔적은 발견되지 않았습니다."