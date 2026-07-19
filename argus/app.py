import streamlit as st
from utils import INCIDENTS, SEV_COLOR, ACTIONS, ALLOWLIST, STATUSES, get_incident, render_top_header
from views.dashboard import tab_dashboard
from views.alerts import tab_alerts_view
from views.allowlist import tab_allowlist_view

# ---------------------------------------------------------------------------
# 페이지 설정 & 다크 테마 CSS
# ---------------------------------------------------------------------------
st.set_page_config(layout="wide")

st.markdown(
    """
    <style>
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
        
        /* 5. 버튼: 배경과 거의 일체화된 세련된 디자인 */
        div.stButton > button {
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
        /* Alerts 리스트 컨테이너 */
        .alerts-container {
            display: flex;
            flex-direction: column;
            gap: 10px;
        }
        /* 탭 스타일 */
        button[data-baseweb="tab"] {
            background-color: transparent !important;
            color: #a0aec0 !important;
            border-bottom: 2px solid transparent !important;
        }
        button[aria-selected="true"] {
            color: #58a6ff !important;
            border-bottom: 2px solid #58a6ff !important;
     }
        /* 리스트 항목 간격 */
        .alert-item {
            display: flex;
            align-items: center;
            gap: 10px;
            padding: 10px 0;
            border-bottom: 1px solid #141c26;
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
