import streamlit as st
import pandas as pd

# 그래프 컴포넌트 (없거나 버전 문제 시 대체 표시)
try:
    from st_link_analysis import st_link_analysis, NodeStyle, EdgeStyle
    HAS_GRAPH = True
except Exception:
    HAS_GRAPH = False

# ---------------------------------------------------------------------------
# 페이지 설정 & 다크 테마 CSS
# ---------------------------------------------------------------------------
st.set_page_config(page_title="ARGUS EDR", layout="wide", page_icon="🛡️")

st.markdown(
    """
    <style>
      .stApp { background-color: #0d1117; }
      h1, h2, h3, h4, p, span, label { color: #e6edf3 !important; }
      div[data-testid="stMetric"] {
          background-color: #161b22;
          border: 1px solid #30363d;
          border-radius: 12px;
          padding: 16px;
      }
      div[data-testid="stMetricValue"] { color: #58a6ff; }
      div[data-testid="stVerticalBlockBorderWrapper"] {
          background-color: #161b22;
          border-radius: 12px;
      }
    </style>
    """,
    unsafe_allow_html=True,
)

# ---------------------------------------------------------------------------
# 더미 데이터
# ---------------------------------------------------------------------------
INCIDENTS = [
    {"id": "INC-001", "name": "mimikatz.exe detected as InfoStealer",
     "severity": "High", "status": "Unread",
     "ai": "A tool that steals passwords was found running.",
     "detail": ("mimikatz는 시스템 메모리에서 계정 자격 증명을 탈취하는 데 널리 쓰이는 "
                "도구입니다. 이 프로세스 실행은 공격자가 이미 호스트에 접근했을 가능성을 "
                "의미합니다."),
     "responded": False},
    {"id": "INC-002", "name": "GPPInstaller.exe detected as Ransomware",
     "severity": "High", "status": "In Progress",
     "ai": "A suspicious installer tried to encrypt files.",
     "detail": ("정상 설치 프로그램으로 위장한 실행 파일이 다수의 문서를 암호화하려 "
                "시도했습니다. 랜섬웨어의 전형적인 초기 행위입니다."),
     "responded": True},
    {"id": "INC-003", "name": "Accounting app executed a suspicious file",
     "severity": "Medium", "status": "Unread",
     "ai": "An accounting program executed an unusual file.",
     "detail": ("회계 프로그램이 평소와 다른 위치에서 알 수 없는 실행 파일을 실행했습니다. "
                "정상 업데이트일 수도 있으나 확인이 필요합니다."),
     "responded": False},
    {"id": "INC-004", "name": "Unusual outbound connection from host",
     "severity": "Low", "status": "Resolved",
     "ai": "A host connected to an unfamiliar external address.",
     "detail": ("호스트가 평소 통신하지 않던 외부 IP로 연결을 시도했습니다. 이미 대응이 "
                "완료된 사건입니다."),
     "responded": True},
]

SEV_COLOR = {"High": "🔴", "Medium": "🟡", "Low": "🔵"}
STATUSES = ["Unread", "In Progress", "Resolved"]

ACTIONS = {
    "INC-001": [("프로세스 종료 (mimikatz.exe)", "해당 프로세스를 즉시 중단합니다."),
                ("호스트 격리", "이 호스트를 네트워크에서 분리합니다.")],
    "INC-002": [("프로세스 종료 (GPPInstaller.exe)", "암호화 시도를 중단합니다."),
                ("호스트 격리", "확산을 막기 위해 네트워크에서 분리합니다."),
                ("파일 복원", "암호화된 파일의 백업 복원을 시도합니다.")],
    "INC-003": [("파일 격리", "의심 파일을 격리 보관합니다.")],
    "INC-004": [("네트워크 연결 차단", "해당 외부 주소로의 연결을 차단합니다.")],
}

ALLOWLIST = [
    {"item": "backup_agent.exe", "reason": "정기 백업 도구", "date": "2026-01-02", "hidden": 3},
    {"item": "update_service.exe", "reason": "자동 업데이트", "date": "2026-01-05", "hidden": 41},
    {"item": "monitor.dll", "reason": "내부 모니터링", "date": "2026-01-08", "hidden": 7},
]

# ---------------------------------------------------------------------------
# 그래프 데이터 & 스타일
# ---------------------------------------------------------------------------
def build_graph(inc_id):
    return {
        "nodes": [
            {"data": {"id": "host", "label": "HOST", "name": "TheBorg-PHX"}},
            {"data": {"id": "proc", "label": "PROCESS", "name": inc_id}},
            {"data": {"id": "file", "label": "FILE", "name": "payload.bin"}},
        ],
        "edges": [
            {"data": {"id": "e1", "source": "host", "target": "proc", "label": "SPAWNED"}},
            {"data": {"id": "e2", "source": "proc", "target": "file", "label": "WROTE"}},
        ],
    }

if HAS_GRAPH:
    NODE_STYLES = [
        NodeStyle("HOST", "#58a6ff", "name"),
        NodeStyle("PROCESS", "#f0883e", "name"),
        NodeStyle("FILE", "#e6edf3", "name"),
    ]
    EDGE_STYLES = [EdgeStyle("SPAWNED", labeled=True), EdgeStyle("WROTE", labeled=True)]

def render_graph(inc_id, height=350):
    if HAS_GRAPH:
        st_link_analysis(build_graph(inc_id), layout="cose",
                         node_styles=NODE_STYLES, edge_styles=EDGE_STYLES, height=height)
    else:
        st.info("그래프 컴포넌트(st-link-analysis)가 설치되지 않아 데이터로 대체 표시합니다.")
        st.json(build_graph(inc_id))

# ---------------------------------------------------------------------------
# session_state 초기화
# ---------------------------------------------------------------------------
if "incidents" not in st.session_state:
    st.session_state.incidents = [dict(i) for i in INCIDENTS]
if "selected" not in st.session_state:
    st.session_state.selected = None            # Alerts 탭 상세 패널 대상
if "dash_selected" not in st.session_state:
    st.session_state.dash_selected = "INC-001"  # Dashboard 그래프/AI 대상
if "chat" not in st.session_state:
    st.session_state.chat = {}                   # 사건별 채팅
if "dash_chat" not in st.session_state:
    st.session_state.dash_chat = []
if "confirm_resolve" not in st.session_state:
    st.session_state.confirm_resolve = None

def get_incident(inc_id):
    return next(i for i in st.session_state.incidents if i["id"] == inc_id)

# ---------------------------------------------------------------------------
# Resolved 확인 모달 (ALT-05)
# ---------------------------------------------------------------------------
@st.dialog("Mark this incident as Resolved?")
def resolve_modal(inc):
    st.write(f"**{inc['name']}**")
    st.caption(f"🤖 {inc['ai']}")
    if not inc["responded"]:
        st.warning("No response action (isolation / blocking) has been taken on "
                   "this incident yet. Are you sure you want to mark it as Resolved?")
    c1, c2 = st.columns(2)
    if c1.button("Cancel", use_container_width=True):
        st.session_state.confirm_resolve = None
        st.rerun()
    if c2.button("Mark as Resolved", type="primary", use_container_width=True):
        inc["status"] = "Resolved"
        st.session_state.confirm_resolve = None
        st.rerun()

# ---------------------------------------------------------------------------
# 상세 슬라이드 오버 패널 (SOP-01 ~ SOP-04)
# ---------------------------------------------------------------------------
def render_detail_panel(inc):
    with st.container(border=True):
        h1, h2 = st.columns([5, 1])
        h1.markdown(f"### {SEV_COLOR[inc['severity']]} {inc['name']}")
        if h2.button("✕", key="close_panel", help="닫기"):
            st.session_state.selected = None
            st.rerun()
        st.divider()

        st.markdown("#### 🤖 AI Explanation")
        st.write(inc["detail"])
        st.divider()

        st.markdown("#### ⚡ Recommended Actions")
        for name, impact in ACTIONS.get(inc["id"], []):
            a1, a2 = st.columns([4, 1])
            a1.markdown(f"**{name}**  \n<span style='color:#8b949e'>{impact}</span>",
                        unsafe_allow_html=True)
            a2.button("실행", key=f"act_{inc['id']}_{name}", use_container_width=True)
        st.divider()

        st.markdown("#### 💬 Ask about this incident")
        history = st.session_state.chat.setdefault(inc["id"], [])
        for msg in history:
            with st.chat_message(msg["role"]):
                st.write(msg["text"])
        if prompt := st.chat_input("Ask a follow-up question about this incident..."):
            history.append({"role": "user", "text": prompt})
            history.append({"role": "assistant",
                            "text": f"(demo) '{inc['name']}' 관련 답변이 여기 표시됩니다."})
            st.rerun()

# ---------------------------------------------------------------------------
# Alerts 목록 (ALT-01 ~ ALT-05)
# ---------------------------------------------------------------------------
def render_alert_list():
    f1, f2, f3, f4 = st.columns([2, 1, 1, 1])
    query = f1.text_input("Search", placeholder="Search incidents...",
                          label_visibility="collapsed")
    sev_f = f2.selectbox("Severity", ["All", "High", "Medium", "Low"], key="alt_sev")
    sta_f = f3.selectbox("Status", ["All"] + STATUSES, key="alt_sta")
    f4.selectbox("Time", ["Today", "Last 7 days", "Last 30 days"], key="alt_time")

    rows = st.session_state.incidents
    if query:
        rows = [r for r in rows if query.lower() in r["name"].lower()]
    if sev_f != "All":
        rows = [r for r in rows if r["severity"] == sev_f]
    if sta_f != "All":
        rows = [r for r in rows if r["status"] == sta_f]

    if not rows:
        st.info("표시할 사건이 없습니다.")

    for inc in rows:
        c1, c2, c3 = st.columns([0.5, 4, 1.6])
        c1.write(SEV_COLOR[inc["severity"]])
        with c2:
            unread = inc["status"] == "Unread"
            title = f"{'🔵 ' if unread else ''}{inc['name']}"
            if st.button(title, key=f"open_{inc['id']}", use_container_width=True):
                inc["status"] = "In Progress" if unread else inc["status"]
                st.session_state.selected = inc["id"]
                st.rerun()
            st.caption(f"🤖 {inc['ai']}")
        with c3:
            new_status = st.selectbox("status", STATUSES,
                                      index=STATUSES.index(inc["status"]),
                                      key=f"st_{inc['id']}", label_visibility="collapsed")
            if new_status != inc["status"]:
                if new_status == "Resolved":
                    st.session_state.confirm_resolve = inc["id"]
                else:
                    inc["status"] = new_status
                    st.rerun()

# ---------------------------------------------------------------------------
# 탭별 렌더 함수
# ---------------------------------------------------------------------------
def tab_dashboard():
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Host Threat Score", "9 / 100")
    k2.metric("New Detections", "4,769")
    k3.metric("Total Hunting Leads", "60,201")
    k4.metric("Remediated (90d)", "11")

    st.divider()
    left, center, right = st.columns([1, 1.4, 1])

    with left:  # DSH-02
        st.subheader("Alerts")
        for inc in st.session_state.incidents:
            label = f"{SEV_COLOR[inc['severity']]} {inc['name']}"
            if st.button(label, key=f"dash_{inc['id']}", use_container_width=True):
                st.session_state.dash_selected = inc["id"]
                st.rerun()

    with center:  # DSH-03
        st.subheader("Interconnected Alert Graph")
        render_graph(st.session_state.dash_selected)

    with right:  # DSH-04
        st.subheader("AI Summary")
        sel = get_incident(st.session_state.dash_selected)
        st.info(f"**{sel['name']}**\n\n🤖 {sel['ai']}")
        for msg in st.session_state.dash_chat:
            with st.chat_message(msg["role"]):
                st.write(msg["text"])
        if prompt := st.chat_input("Ask about this host or alert...", key="dash_chat_in"):
            st.session_state.dash_chat.append({"role": "user", "text": prompt})
            st.session_state.dash_chat.append(
                {"role": "assistant",
                 "text": f"(demo) '{sel['name']}' 관련 질문을 처리하는 자리입니다."})
            st.rerun()


def tab_alerts_view():
    st.subheader("Alerts")
    if st.session_state.selected:
        left, right = st.columns([1, 1])
        with left:
            render_alert_list()
        with right:
            render_detail_panel(get_incident(st.session_state.selected))
    else:
        render_alert_list()

    if st.session_state.confirm_resolve:
        resolve_modal(get_incident(st.session_state.confirm_resolve))


def tab_allowlist_view():
    # ALW-01 요약 배너 + 목록
    total = len(ALLOWLIST)
    hidden_7d = sum(a["hidden"] for a in ALLOWLIST)
    st.info(f"현재 **{total}개** 항목이 정상으로 등록되어 있으며, "
            f"지난 **7일간 {hidden_7d}건**의 알림이 이 규칙들에 의해 숨겨졌습니다.")

    df = pd.DataFrame([
        {"항목": a["item"], "사유": a["reason"],
         "등록일": a["date"], "숨긴 알림 수": a["hidden"]} for a in ALLOWLIST
    ])
    st.dataframe(df, use_container_width=True, hide_index=True)

    # ALW-02 복원 + 억제 영향도 강조
    st.caption("복원할 항목을 선택하세요. (🟠 = 억제량 많음)")
    for a in ALLOWLIST:
        c1, c2 = st.columns([4, 1])
        highlight = "🟠 " if a["hidden"] > 30 else ""
        c1.write(f"{highlight}**{a['item']}** — {a['hidden']}건 숨김")
        c2.button("복원", key=f"restore_{a['item']}", use_container_width=True)

# ---------------------------------------------------------------------------
# 메인 — 탭 구성
# ---------------------------------------------------------------------------
st.title("🛡️ ARGUS EDR")
tab_dash, tab_alerts, tab_allow = st.tabs(["Dashboard", "Alerts", "Allowlist"])

with tab_dash:
    tab_dashboard()
with tab_alerts:
    tab_alerts_view()
with tab_allow:
    tab_allowlist_view()
