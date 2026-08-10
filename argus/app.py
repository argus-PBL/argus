import streamlit as st
from utils import INCIDENTS, SEV_COLOR, ACTIONS, ALLOWLIST, STATUSES, get_incident, render_top_header
from views.dashboard import tab_dashboard
from views.alerts import tab_alerts_view
from views.allowlist import tab_allowlist_view

# ---------------------------------------------------------------------------
# 페이지 설정 & 다크 테마 CSS
# ---------------------------------------------------------------------------
if "suppressed_alerts" not in st.session_state:
    st.session_state.suppressed_alerts = [
        "7z.exe detected as Malware",
        "Suspicious PowerShell execution"
    ]

st.set_page_config(
    page_title="Argus Security Dashboard",
    layout="wide",
    initial_sidebar_state="expanded"
)

st.markdown(
    """
    <style>
        /* 메인 컨테이너 상하 여백을 대폭 확장 */
        .block-container {
            max-width: 100% !important;
            padding-left: 2.5rem !important;
            padding-right: 2.5rem !important;
            padding-top: 3.5rem !important;
            padding-bottom: 5rem !important;
        }
        
        header[data-testid="stHeader"] {
            background: transparent !important;
        }
        
        [data-testid="stAppViewContainer"] {
            background-color: #03060a !important;
        }

        /* 메인 콘텐츠 카드들의 세로 높이를 시원하게 확장 */
        div[data-testid="stVerticalBlockBorderWrapper"] {
            background-color: #080d14 !important; 
            border: 1px solid #141c26 !important;
            border-radius: 12px !important;
            padding: 40px 28px !important;
            min-height: 480px !important;
        }

        /* 상단 KPI 카드 세로 높이 확장 */
        .kpi-block {
            background-color: #0c121c !important; 
            border: 1px solid #1a2533 !important;
            border-radius: 12px !important;
            padding: 32px 24px !important;
            min-height: 150px !important;
        }

        h1, h2, h3, span, p { color: #d1d9e6 !important; }
        
        .ai-summary-box {
            background-color: #0c121c !important;
            border: 1px solid #1a2533 !important;
            padding: 24px !important;
            border-radius: 10px !important;
            color: #e2e8f0 !important;
            font-size: 14px !important;
        }

        div.stButton > button[kind="secondary"] {
            background-color: #0f1721 !important;
            color: #a0aec0 !important;
            border: 1px solid #2d3748 !important;
            border-radius: 6px !important;
            padding: 12px 20px !important;
        }
        
        div[data-testid="stVerticalBlock"] div.stButton > button[kind="primary"]{
            background-color: #253347 !important;
            border: 1px solid #58a6ff !important;
            color: #ffffff !important;        
            font-weight: bold !important;
            border-radius: 6px !important;
            padding: 12px 20px !important;
        }

        div.stButton > button:hover {
            border-color: #58a6ff !important;
            box-shadow: 0 0 8px rgba(88, 166, 255, 0.4) !important;
            cursor: pointer !important;
        }
    </style>
    """,
    unsafe_allow_html=True,
)

# ---------------------------------------------------------------------------
# session_state 초기화
# ---------------------------------------------------------------------------
if "incidents" not in st.session_state:
    st.session_state.incidents = [dict(i) for i in INCIDENTS]
if "selected" not in st.session_state:
    st.session_state.selected = None
if "dash_selected" not in st.session_state:
    st.session_state.dash_selected = "INC-001"
if "chat" not in st.session_state:
    st.session_state.chat = {}
if "dash_chat" not in st.session_state:
    st.session_state.dash_chat = []
if "confirm_resolve" not in st.session_state:
    st.session_state.confirm_resolve = None

# 메인 실행부 헤더 호출
render_top_header()

# ---------------------------------------------------------------------------
# 탭 상태 관리 및 내비게이션 바 (st.pills 적용)
# ---------------------------------------------------------------------------
tabs = ["Dashboard", "Alerts", "Allowlist"]

# URL 쿼리 파라미터에서 초기 탭 읽기 (없으면 기본값 Dashboard)
query_tab = st.query_params.get("tab", "Dashboard")
if query_tab not in tabs:
    query_tab = "Dashboard"

if "current_tab_name" not in st.session_state:
    st.session_state.current_tab_name = query_tab

# st.pills를 통한 즉시 반응형 탭 네비게이션
selected_tab_name = st.pills(
    "Navigation", 
    tabs, 
    default=st.session_state.current_tab_name,
    label_visibility="collapsed"
)

# 선택된 탭이 변경되면 세션과 쿼리 파라미터 동시 갱신
if selected_tab_name and selected_tab_name != st.session_state.current_tab_name:
    st.session_state.current_tab_name = selected_tab_name
    st.query_params["tab"] = selected_tab_name
    st.rerun()

# 현재 선택된 탭에 따라 해당 뷰 함수 호출
if st.session_state.current_tab_name == "Dashboard":
    tab_dashboard()
elif st.session_state.current_tab_name == "Alerts":
    tab_alerts_view()
elif st.session_state.current_tab_name == "Allowlist":
    tab_allowlist_view()