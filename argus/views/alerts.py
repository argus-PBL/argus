import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from utils import STATUSES, ACTIONS, get_incident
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
            div[data-testid="column"] div.stButton > button {
                background-color: #161b22 !important;
                border: 1px solid #30363d !important;
                border-radius: 8px !important;
                color: #c9d1d9 !important;
                text-align: left !important;
                width: 100% !important;
                padding: 8px 12px !important;
                min-height: 42px !important;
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
                font-size: 13px !important;
                color: #ffffff !important;
                margin-bottom: 2px !important;
            }
            div[data-testid="column"] div.stButton > button div[data-testid="stMarkdownContainer"] p:nth-child(2) {
                font-weight: 400 !important;
                font-size: 11px !important;
                color: #8b949e !important;
            }
            div[data-testid="column"] div.stButton > button:hover {
                border-color: #58a6ff !important;
                background-color: #1f6feb15 !important;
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
            # 사건 카드를 클릭할 때 상태가 Unread라면 In Progress로 자동 변경 및 위젯 상태 동기화
            card_label = f"{sev_icon}  {inc['name']}\n{inc['ai']}"
            if st.button(card_label, key=f"select_card_{inc['id']}", use_container_width=True):
                if inc["status"] == "Unread":
                    inc["status"] = "In Progress"
                    # 셀렉트박스의 세션 상태값도 함께 강제로 업데이트하여 즉시 반영되도록 함
                    st.session_state[f"status_select_final_{inc['id']}"] = "In Progress"
                st.session_state.selected = inc["id"]
                st.rerun()
            
        with c_status:
            st.markdown("<div style='margin-top: 6px;'></div>", unsafe_allow_html=True)
            
            # 셀렉트박스로 상태를 바꿀 때 모달 없이 즉시 반영
            new_status = st.selectbox(
                "Status", STATUSES, 
                index=STATUSES.index(inc["status"]),
                key=f"status_select_final_{inc['id']}", 
                label_visibility="collapsed"
            )
            
            if new_status != inc["status"]:
                inc["status"] = new_status
                st.rerun()

def render_detail_panel(inc):
    with st.container(border=True, height=620):
        h1, h2 = st.columns([9, 1])
        sev_icon = get_sev_icon(inc['severity'])
        
        h1.markdown(f"### {sev_icon} {inc['name']}")
        h1.caption(f"Severity &nbsp; **{inc['severity']}**")
        
        if h2.button("✕", key="close_panel"):
            st.session_state.selected = None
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
            history.append({"role": "assistant", "text": f"Yes. A related alert or context regarding '{inc['name']}' has been analyzed securely."})
            st.rerun()

def tab_alerts_view():
    st.markdown("## Alerts")
    
    if st.session_state.get("selected"):
        left, right = st.columns([1.2, 1])
        with left:
            render_alert_list()
        with right:
            render_detail_panel(get_incident(st.session_state.selected))
    else:
        render_alert_list()
