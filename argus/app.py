import streamlit as st
from utils import INCIDENTS, SEV_COLOR, ACTIONS, ALLOWLIST, STATUSES, get_incident, render_top_header
from views.dashboard import tab_dashboard
from views.alerts import tab_alerts_view
from views.allowlist import tab_allowlist_view

# ---------------------------------------------------------------------------
# 페이지 설정 & 다크 테마 CSS
# ---------------------------------------------------------------------------

# 페이지 설정을 가장 먼저 호출하여 레이아웃을 100% 꽉 찬 화면(Wide)으로 고정
st.set_page_config(
    page_title="Argus Security Dashboard",
    layout="wide",  # 이 부분이 화면을 100% 넓게 사용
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
            padding-top: 2rem !important; /* 상단 잘림 방지를 위해 여백 확보 */
        }
        
        /* Streamlit 기본 상단 헤더 패딩 조정 */
        header[data-testid="stHeader"] {
            background: transparent !important;
        }
        
        /* 1. 극도로 어두운 배경 (이미지와 일치) */
        [data-testid="stAppViewContainer"] {
            background-color: #03060a !important;
        }

        /* 2. 카드형 블록: 배경과 미세한 명도 차이만 둠 */
        div[data-testid="stVerticalBlockBorderWrapper"] {
            background-color: #080d14 !important; 
            border: 1px solid #141c26 !important;
            border-radius: 8px !important;
            padding: 20px !important;
        }

        /* 3. KPI 전용 블록: 조금 더 강조된 네이비 */
        .kpi-block {
            background-color: #0c121c !important; 
            border: 1px solid #1a2533 !important;
            border-radius: 8px !important;
            padding: 20px !important;
        }

        /* 4. 텍스트 컬러: 아주 연한 블루/그레이 톤으로 가독성 확보 */
        h1, h2, h3, span, p { color: #d1d9e6 !important; }
        
        /* 5. Alerts 컨테이너 내부의 버튼만 스타일링하여 체크박스 오염 방지 */
        div[data-testid="stVerticalBlock"] div.stButton > button {
            background-color: #0f1721 !important;
            color: #a0aec0 !important;
            border: 1px solid #2d3748 !important;
            border-radius: 6px !important;
        }
        .ai-summary-box {
            background-color: #0c121c !important; /* 배경과 대비되는 어두운 네이비 */
            border: 1px solid #1a2533 !important;
            padding: 15px !important;
            border-radius: 8px !important;
            color: #e2e8f0 !important; /* 밝은 회색 텍스트 */
            font-size: 14px !important;
        }
        /* 6. Alerts 리스트 컨테이너 */
        .alerts-container {
            display: flex;
            flex-direction: column;
            gap: 10px;
        }
        /* 7. 탭 스타일 */
        button[data-baseweb="tab"] {
            background-color: transparent !important;
            color: #a0aec0 !important;
            border-bottom: 2px solid transparent !important;
        }
        button[aria-selected="true"] {
            color: #58a6ff !important;
            border-bottom: 2px solid #58a6ff !important;
        }
        /* 8. 리스트 항목 간격 */
        .alert-item {
            display: flex;
            align-items: center;
            gap: 10px;
            padding: 10px 0;
            border-bottom: 1px solid #141c26;
        }  
        /* 9. 일반 버튼 (Secondary) 스타일 - 체크박스 오염 방지 */
        div.stButton > button[kind="secondary"] {
            background-color: #0f1721 !important;
            color: #a0aec0 !important;
            border: 1px solid #2d3748 !important;
            border-radius: 6px !important;
        }
        /* 10. 선택된 버튼 (Primary) 스타일 */
        div[data-testid="stVerticalBlock"] div.stButton > button[kind="primary"]{
            background-color: #253347 !important; /* 세련된 밝은 네이비 */
            border: 1px solid #58a6ff !important; /* 깔끔한 파란 테두리 */
            color: #ffffff !important;           
            font-weight: bold !important;
            border-radius: 6px !important;
        }

        /* 11. 마우스를 올렸을 때(Hover)의 효과 - 가장 강력한 우선순위 */
        div.stButton > button:hover {
            border-color: #58a6ff !important;
            border-width: 1px !important;
            border-style: solid !important;
            box-shadow: 0 0 8px rgba(88, 166, 255, 0.4) !important; /* 살짝 빛나는 효과 추가 */
            cursor: pointer !important;
        }

        /* 클릭 시 기본 효과 무력화 */
        div.stButton > button:active {
            border-color: #58a6ff !important;
            outline: none !important;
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
    st.session_state.selected = None            # Alerts 탭 상세 패널 대상
if "dash_selected" not in st.session_state:
    st.session_state.dash_selected = "INC-001"  # Dashboard 그래프/AI 대상
if "chat" not in st.session_state:
    st.session_state.chat = {}                   # 사건별 채팅
if "dash_chat" not in st.session_state:
    st.session_state.dash_chat = []
if "confirm_resolve" not in st.session_state:
    st.session_state.confirm_resolve = None


# 메인 실행부에서 호출 (기존 위치 그대로 유지)
render_top_header()

# 탭 구성 시작
tab_dash, tab_alerts, tab_allow = st.tabs(["Dashboard", "Alerts", "Allowlist"])

with tab_dash:
    tab_dashboard()
with tab_alerts:
    tab_alerts_view()
with tab_allow:
    tab_allowlist_view()