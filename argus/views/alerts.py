import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from utils import SEV_COLOR, STATUSES, ACTIONS, get_incident
import streamlit as st

@st.dialog("Mark this incident as Resolved?")
def resolve_modal(inc):
    st.write(f"**{inc['name']}**")
    st.caption(f"🤖 {inc['ai']}")
    if not inc["responded"]:
        st.warning("No response action has been taken yet. Proceed anyway?")
    
    c1, c2 = st.columns(2)
    if c1.button("Cancel", use_container_width=True):
        st.session_state.confirm_resolve = None
        st.rerun()
    if c2.button("Mark as Resolved", type="primary", use_container_width=True):
        inc["status"] = "Resolved"
        st.session_state.confirm_resolve = None
        st.rerun()

def render_alert_list():
    # 필터 영역 레이아웃 조정
    f1, f2, f3, f4 = st.columns([2, 1, 1, 1])
    query = f1.text_input("Search", placeholder="Search incidents...", label_visibility="collapsed")
    sev_f = f2.selectbox("Severity", ["All", "High", "Medium", "Low"], key="alt_sev")
    sta_f = f3.selectbox("Status", ["All"] + STATUSES, key="alt_sta")
    f4.selectbox("Time", ["Today", "Last 7 days", "Last 30 days"], key="alt_time")

    rows = [r for r in st.session_state.incidents if 
            (not query or query.lower() in r["name"].lower()) and
            (sev_f == "All" or r["severity"] == sev_f) and
            (sta_f == "All" or r["status"] == sta_f)]

    if not rows:
        st.info("No incidents found.")
        return

    for inc in rows:
        c1, c2, c3 = st.columns([0.5, 4, 1.6])
        c1.markdown(f"<div style='margin-top: 10px;'>{SEV_COLOR[inc['severity']]}</div>", unsafe_allow_html=True)
        
        with c2:
            unread = inc["status"] == "Unread"
            label = f"**{inc['name']}**" if not unread else f"🔵 **{inc['name']}**"
            if st.button(label, key=f"open_{inc['id']}", use_container_width=True):
                if unread: inc["status"] = "In Progress"
                st.session_state.selected = inc["id"]
                st.rerun()
            st.caption(f"🤖 {inc['ai']}")
            
        with c3:
            # 상태 변경 로직
            new_status = st.selectbox("Status", STATUSES, index=STATUSES.index(inc["status"]),
                                      key=f"st_{inc['id']}", label_visibility="collapsed")
            if new_status != inc["status"]:
                if new_status == "Resolved":
                    st.session_state.confirm_resolve = inc["id"]
                else:
                    inc["status"] = new_status
                st.rerun()

# ---------------------------------------------------------------------------
# 상세 슬라이드 오버 패널 (SOP-01 ~ SOP-04)
# ---------------------------------------------------------------------------
def render_detail_panel(inc):
    # 패널 높이 고정 및 스크롤 설정
    with st.container(border=True, height=600):
        h1, h2 = st.columns([5, 1])
        h1.markdown(f"### {SEV_COLOR[inc['severity']]} {inc['name']}")
        if h2.button("✕", key="close_panel"):
            st.session_state.selected = None
            st.rerun()
        st.divider()

        st.markdown("#### 🤖 AI Explanation")
        st.markdown(f"<div class='ai-summary-box'>{inc['detail']}</div>", unsafe_allow_html=True)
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


def tab_alerts_view():
    st.subheader("Alerts")
    
    # 이전 상태처럼 상세 패널이 열려있을 때와 아닐 때의 레이아웃 구분
    if st.session_state.selected:
        left, right = st.columns([1, 1])
        with left:
            render_alert_list()
        with right:
            render_detail_panel(get_incident(st.session_state.selected))
    else:
        render_alert_list()

    # Resolved 확인 모달 처리
    if st.session_state.confirm_resolve:
        resolve_modal(get_incident(st.session_state.confirm_resolve))