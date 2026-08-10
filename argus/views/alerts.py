import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from utils import STATUSES, ACTIONS, get_incident, get_ai_chat_response
import streamlit as st

def get_sev_icon(sev):
    if sev == "High":
        return "⚠️"
    elif sev == "Medium":
        return "🚨"
    else:
        return "🛡️"

def render_alert_list():
    st.markdown("""
    <style>
        /* 1. 왼쪽 사건 리스트 버튼 스타일 */
        div[data-testid="column"] div.stButton > button {
            background-color: #161b22 !important;
            border: 1px solid #30363d !important;
            border-radius: 10px !important;
            color: #c9d1d9 !important;
            text-align: left !important;
            width: 100% !important;
            padding: 16px 20px !important;
            min-height: 80px !important;
        }
        div[data-testid="column"] div.stButton > button div[data-testid="stMarkdownContainer"] {
            display: flex !important;
            flex-direction: column !important;
            align-items: flex-start !important;
            text-align: left !important;
            width: 100% !important;
        }
        div[data-testid="column"] div.stButton > button div[data-testid="stMarkdownContainer"] p {
            margin: 0 !important;
            width: 100% !important;
        }
        div[data-testid="column"] div.stButton > button div[data-testid="stMarkdownContainer"] p:nth-child(1) {
            font-weight: 600 !important;
            font-size: 14px !important;
            color: #ffffff !important;
            margin-bottom: 6px !important;
        }
        div[data-testid="column"] div.stButton > button div[data-testid="stMarkdownContainer"] p:nth-child(2) {
            font-weight: 400 !important;
            font-size: 12px !important;
            color: #8b949e !important;
        }
        div[data-testid="column"] div.stButton > button:hover {
            border-color: #58a6ff !important;
            background-color: #1f6feb15 !important;
        }

        /* 2. 오른쪽 상태(Unread 등) 셀렉트박스 높이 및 스타일 맞춤 */
        div[data-testid="column"] div[data-testid="stSelectbox"] > div {
            min-height: 80px !important;
            display: flex !important;
            align-items: center !important;
        }
        div[data-testid="column"] div[data-testid="stSelectbox"] div[data-baseweb="select"] {
            background-color: #161b22 !important;
            border: 1px solid #30363d !important;
            border-radius: 10px !important;
            min-height: 52px !important;
        }
    </style>
""", unsafe_allow_html=True)

    f1, f2, f3, f4 = st.columns([2, 1, 1, 1])
    with f1:
        query = st.text_input("Search", placeholder="Search incidents...", label_visibility="collapsed")
    with f2:
        sev_f = st.selectbox("Severity", ["All", "High", "Medium", "Low"], key="alt_sev", label_visibility="collapsed")
    with f3:
        sta_f = st.selectbox("Status", ["All"] + STATUSES, key="alt_sta", label_visibility="collapsed")
    with f4:
        st.selectbox("Time", ["Today", "Last 7 days", "Last 30 days"], key="alt_time", label_visibility="collapsed")

    rows = [r for r in st.session_state.incidents if 
            (not query or query.lower() in r["name"].lower()) and
            (sev_f == "All" or r["severity"] == sev_f) and
            (sta_f == "All" or r["status"] == sta_f)]

    st.markdown("<div style='margin-bottom: 26px;'></div>", unsafe_allow_html=True)
    
    if not rows:
        st.info("No incidents found.")
        return

    for inc in rows:
        c_dot, c_card, c_status = st.columns([0.3, 5.7, 1])
    
        unread = inc["status"] == "Unread"
        sev_icon = get_sev_icon(inc["severity"])

        with c_dot:
            st.markdown(f"<div style='margin-top: 14px; color: #3b82f6; font-size: 14px;'>{'●' if unread else ''}</div>", unsafe_allow_html=True)
            
        with c_card:
            card_label = f"{sev_icon}  {inc['name']}\n{inc['ai']}"
            if st.button(card_label, key=f"select_card_{inc['id']}", use_container_width=True):
                # Unread 상태인 경우 강제로 상태 값을 In Progress로 일괄 갱신
                if inc["status"] == "Unread":
                    inc["status"] = "In Progress"
                    # 셀렉트박스 위젯의 세션 상태값도 함께 변경하여 위젯 싱크 맞추기
                    st.session_state[f"status_select_final_{inc['id']}"] = "In Progress"
                
                st.session_state.selected = inc["id"]
                st.rerun()
            
        with c_status:
            st.markdown("<div style='margin-top: 6px;'></div>", unsafe_allow_html=True)
            
            # 셀렉트박스 생성 시 session_state와 충돌 나지 않도록 key값 관리
            widget_key = f"status_select_final_{inc['id']}"
            
            # 만약 세션에 키가 없으면 현재 데이터의 status로 초기화
            if widget_key not in st.session_state:
                st.session_state[widget_key] = inc["status"]

            new_status = st.selectbox(
                "Status", STATUSES, 
                key=widget_key, 
                label_visibility="collapsed"
            )
            
            # 셀렉트박스에서 수동으로 상태를 바꿨을 때 반영
            if new_status != inc["status"]:
                inc["status"] = new_status
                st.rerun()

def render_detail_panel(inc):
    # 전체 화면 여부에 따라 컨테이너 높이 조절
    is_fs = st.session_state.get("is_fullscreen", False)
    container_height = 750 if is_fs else 620

    with st.container(border=True, height=container_height):
        # 타이틀, 전체화면 버튼, 닫기 버튼 배치 영역 수정 ([7, 1, 1] 비율)
        h1, h2, h3 = st.columns([7, 1, 1])
        sev_icon = get_sev_icon(inc['severity'])
        
        h1.markdown(f"### {sev_icon} {inc['name']}")
        h1.caption(f"Severity &nbsp; **{inc['severity']}**")
        
        # 전체화면 토글 버튼 (🗖 확대 / 🗗 축소)
        zoom_label = "🗗" if is_fs else "🗖"
        if h2.button(zoom_label, key="toggle_fullscreen", use_container_width=True):
            st.session_state.is_fullscreen = not is_fs
            st.rerun()
            
        if h3.button("✕", key="close_panel", use_container_width=True):
            st.session_state.selected = None
            st.session_state.is_fullscreen = False  # 닫을 때 전체화면 상태도 초기화
            st.rerun()
            
        st.divider()

        st.markdown("#### 🤖 AI Explanation")
        st.markdown(f"<div style='background-color: #161b22; padding: 12px; border-radius: 6px; border: 1px solid #30363d; font-size: 13px; color: #c9d1d9;'>{inc['detail']}</div>", unsafe_allow_html=True)
        st.markdown("<br>", unsafe_allow_html=True)
        st.divider()

        st.markdown("#### ⚡ Recommended Actions")
        for name, impact in ACTIONS.get(inc["id"], []):
            a1, a2 = st.columns([3.5, 1.5])
            a1.markdown(f"**{name}**<br><span style='color:#8b949e; font-size: 12px;'>{impact}</span>", unsafe_allow_html=True)
            if a2.button("Kill Process" if "프로세스" in name else ("Isolate Host" if "격리" in name else "Block Connection"), key=f"act_{inc['id']}_{name}", use_container_width=True, type="primary" if "격리" in name or "종료" in name else "secondary"):
                inc["responded"] = True
                st.toast(f"Action executed: {name}")
        st.divider()

        st.markdown("#### 💬 Ask about this incident")
        history = st.session_state.chat.setdefault(inc["id"], [])
        for msg in history:
            with st.chat_message(msg["role"]):
                st.write(msg["text"])
                
        if prompt := st.chat_input("Ask a follow-up question about this incident...", key=f"chat_input_{inc['id']}"):
            history.append({"role": "user", "text": prompt})
            
            # [수정] 실제 AI 응답 함수 호출
            ai_response = get_ai_chat_response(inc['name'], inc['detail'], prompt)
            history.append({"role": "assistant", "text": ai_response})
            
            st.rerun()

def tab_alerts_view():
    st.markdown("## Alerts")
    
    # 전체 화면 상태값 초기화
    if "is_fullscreen" not in st.session_state:
        st.session_state.is_fullscreen = False

    # [추가] 탭에 진입했거나 사건이 열렸을 때, 해당 사건이 Unread 상태라면 자동으로 In Progress로 변경
    if st.session_state.get("selected"):
        current_inc = get_incident(st.session_state.selected)
        if current_inc and current_inc["status"] == "Unread":
            current_inc["status"] = "In Progress"
            st.session_state[f"status_select_final_{current_inc['id']}"] = "In Progress"

    if st.session_state.get("selected"):
        if st.session_state.is_fullscreen:
            render_detail_panel(get_incident(st.session_state.selected))
        else:
            left, right = st.columns([1.2, 1])
            with left:
                render_alert_list()
            with right:
                render_detail_panel(get_incident(st.session_state.selected))
    else:
        st.session_state.is_fullscreen = False
        render_alert_list()