import streamlit as st
from utils import INCIDENTS, SEV_COLOR, ACTIONS, ALLOWLIST, STATUSES, get_incident, render_top_header
from views.dashboard import tab_dashboard
from views.alerts import tab_alerts_view
from views.allowlist import tab_allowlist_view

# ---------------------------------------------------------------------------
# 페이지 설정 & 다크 테마 CSS
# ---------------------------------------------------------------------------

st.set_page_config(
    page_title="Argus Security Dashboard",
    layout="wide",
    initial_sidebar_state="expanded"
)

st.markdown(
    """
    <style>
        /* 메인 컨테이너 최대 너비 해제 및 상단 여백 확보 */
        .block-container {
            max-width: 100% !important;
            padding-left: 2rem !important;
            padding-right: 2rem !important;
            padding-top: 2rem !important;
        }
        
        header[data-testid="stHeader"] {
            background: transparent !important;
        }
        
        [data-testid="stAppViewContainer"] {
            background-color: #03060a !important;
        }

        div[data-testid="stVerticalBlockBorderWrapper"] {
            background-color: #080d14 !important; 
            border: 1px solid #141c26 !important;
            border-radius: 8px !important;
            padding: 20px !important;
        }

        .kpi-block {
            background-color: #0c121c !important; 
            border: 1px solid #1a2533 !important;
            border-radius: 8px !important;
            padding: 20px !important;
        }

        h1, h2, h3, span, p { color: #d1d9e6 !important; }
        
        .ai-summary-box {
            background-color: #0c121c !important;
            border: 1px solid #1a2533 !important;
            padding: 15px !important;
            border-radius: 8px !important;
            color: #e2e8f0 !important;
            font-size: 14px !important;
        }

        div.stButton > button[kind="secondary"] {
            background-color: #0f1721 !important;
            color: #a0aec0 !important;
            border: 1px solid #2d3748 !important;
            border-radius: 6px !important;
        }
        
        div[data-testid="stVerticalBlock"] div.stButton > button[kind="primary"]{
            background-color: #253347 !important;
            border: 1px solid #58a6ff !important;
            color: #ffffff !important;          
            font-weight: bold !important;
            border-radius: 6px !important;
        }

        div.stButton > button:hover {
            border-color: #58a6ff !important;
            box-shadow: 0 0 8px rgba(88, 166, 255, 0.4) !important;
            cursor: pointer !important;
        }

        /* ---------------------------------------------------------------------------
           [요청하신 디자인 반영] 가로형 박스 스타일 라디오 버튼 탭 네비게이션
           --------------------------------------------------------------------------- */
        div[data-testid="stRadio"] > div {
            background-color: #0c121c !important;
            border: 1px solid #1a2533 !important;
            padding: 6px 12px !important;
            border-radius: 8px !important;
            display: inline-flex !important;
            flex-direction: row !important;
            align-items: center !important;
            gap: 12px !important;
        }

        div[data-testid="stRadio"] label {
            background-color: transparent !important;
            border: 1px solid transparent !important;
            padding: 6px 14px !important;
            border-radius: 6px !important;
            color: #8b949e !important;
            font-weight: 500 !important;
            cursor: pointer !important;
            display: flex !important;
            align-items: center !important;
            gap: 8px !important;
            transition: all 0.2s ease !important;
        }

        div[data-testid="stRadio"] label:hover {
            color: #c9d1d9 !important;
        }

        div[data-testid="stRadio"] label:has(input:checked) {
            background-color: #161b22 !important;
            border: 1px solid #30363d !important;
            color: #ffffff !important;
            font-weight: 600 !important;
            box-shadow: 0 1px 3px rgba(0, 0, 0, 0.2) !important;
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
# 쿼리 파라미터를 이용한 탭 제어 연동
# ---------------------------------------------------------------------------
query_params = st.query_params
current_tab_name = query_params.get("tab", "Dashboard")

tab_name_to_index = {"Dashboard": 0, "Alerts": 1, "Allowlist": 2}
default_tab_index = tab_name_to_index.get(current_tab_name, 0)

if "current_tab" not in st.session_state:
    st.session_state.current_tab = default_tab_index

# 가로형 박스 스타일이 적용된 라디오 내비게이션
selected_tab_name = st.radio(
    "",
    ["Dashboard", "Alerts", "Allowlist"], 
    index=st.session_state.current_tab,
    horizontal=True, 
    label_visibility="collapsed"
)

# 선택된 탭에 따라 상태 동기화 및 뷰 호출
if selected_tab_name == "Dashboard":
    st.session_state.current_tab = 0
    st.query_params["tab"] = "Dashboard"
    tab_dashboard()
elif selected_tab_name == "Alerts":
    st.session_state.current_tab = 1
    st.query_params["tab"] = "Alerts"
    tab_alerts_view()
elif selected_tab_name == "Allowlist":
    st.session_state.current_tab = 2
    st.query_params["tab"] = "Allowlist"
    tab_allowlist_view()