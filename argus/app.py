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
        /* 12. st.radio를 기업형 모던 탭(Segmented Control)으로 완벽 변환 */
        div[data-testid="stRadio"] > div {
            background-color: #0c121c !important;
            border: 1px solid #1a2533 !important;
            padding: 4px !important;
            border-radius: 8px !important;
            display: inline-flex !important;
            gap: 4px !important;
        }
        
        /* 라디오 버튼의 동그라미(input) 영역 완전 숨기기 */
        div[data-testid="stRadio"] input[type="radio"] {
            display: none !important;
        }
        
        /* 개별 탭 버튼 디자인 */
        div[data-testid="stRadio"] label {
            background-color: transparent !important;
            border: none !important;
            padding: 6px 16px !important;
            border-radius: 6px !important;
            color: #8b949e !important;
            font-weight: 500 !important;
            cursor: pointer !important;
            transition: all 0.2s ease-in-out;
        }

        /* 마우스 올렸을 때(Hover) 효과 */
        div[data-testid="stRadio"] label:hover {
            color: #c9d1d9 !important;
            background-color: #161b22 !important;
        }

        /* 선택된(Active) 탭 디자인 (엔터프라이즈 솔루션 스타일) */
        div[data-testid="stRadio"] label[data-baseweb="radio"] input:checked + div,
        div[data-testid="stRadio"] label:has(input:checked) {
            background-color: #1f6feb !important;
            color: #ffffff !important;
            font-weight: 600 !important;
            box-shadow: 0 1px 3px rgba(0, 0, 0, 0.3);
        }
        
        /* 라디오 내부 텍스트 레이블 정렬 */
        div[data-testid="stRadio"] div[data-testid="stMarkdownContainer"] p {
            color: inherit !important;
            margin: 0 !important;
        }
        /* 13. Suppress Alert 모달 내 라디오 버튼 및 폼 요소 세련되게 다듬기 */
        div[data-testid="stRadio"] div[data-baseweb="radio"] {
            background-color: transparent !important;
        }

        /* 선택된 라디오 버튼의 캡슐(배경)을 차분한 다크 네이비 + 미세한 테두리로 변경 */
        div[data-testid="stRadio"] label:has(input:checked) {
            background-color: #161b22 !important;
            border: 1px solid #30363d !important;
            border-radius: 6px !important;
        }

        /* 선택된 라디오의 원형 포인트 색상을 부드러운 블루 계열로 정돈 */
        div[data-testid="stRadio"] input[type="radio"]:checked + div {
            background-color: #58a6ff !important;
            border-color: #58a6ff !important;
        }

        /* 슬라이더 바 색상 조정 (눈부신 파란색 완화) */
        [data-testid="stSlider"] [data-baseweb="slider"] div[role="slider"] {
            background-color: #58a6ff !important;
            border-color: #58a6ff !important;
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

# ---------------------------------------------------------------------------
# 쿼리 파라미터를 이용한 탭 제어 연동 (수정본)
# ---------------------------------------------------------------------------
query_params = st.query_params
current_tab_name = query_params.get("tab", "Dashboard")

tab_name_to_index = {"Dashboard": 0, "Alerts": 1, "Allowlist": 2}
default_tab_index = tab_name_to_index.get(current_tab_name, 0)

if "current_tab" not in st.session_state:
    st.session_state.current_tab = default_tab_index

# [핵심 수정] key="nav_radio"를 제거하여 상태 충돌(덮어쓰기)을 방지합니다.
selected_tab_name = st.radio(
    "Navigation", 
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