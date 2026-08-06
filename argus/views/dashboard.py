import streamlit as st
from utils import render_custom_metric, render_graph, get_incident, get_ai_chat_response

def tab_dashboard():
    
    # 양쪽 컨테이너의 높이를 정확히 일치시키기 위한 CSS
    st.markdown("""
        <style>
            div[data-testid="column"] {
                display: flex;
                flex-direction: column;
            }
            div[data-testid="column"] > div[data-testid="stVerticalBlock"] {
                flex: 1;
                display: flex;
                flex-direction: column;
            }
            div[data-testid="column"] > div[data-testid="stVerticalBlock"] > div[data-testid="stVerticalBlockBorderWrapper"] {
                flex: 1;
                display: flex;
                flex-direction: column;
            }
            div[data-testid="column"] > div[data-testid="stVerticalBlock"] > div[data-testid="stVerticalBlockBorderWrapper"] > div {
                flex: 1;
                display: flex;
                flex-direction: column;
            }

        </style>
    """, unsafe_allow_html=True)

    # 1. 상단 KPI
    k1, k2, k3, k4 = st.columns(4)
    render_custom_metric(k1, "warning.png", "Host Threat Score", "9%", "Last refreshed: 11:06:17")
    render_custom_metric(k2, "loupe.png", "New Detections", "4,769", "Last refreshed: 11:06:17")
    render_custom_metric(k3, "hunting.png", "Total Hunting Leads", "60,201", "Last refreshed: 11:06:17")
    render_custom_metric(k4, "solution.png", "Remediated", "11", "Last refreshed: 11:06:17")

    st.markdown("<br>", unsafe_allow_html=True)

    # 2. 레이아웃 설정
    is_panel_open = st.session_state.get("dash_selected") is not None

    if is_panel_open:
        col_main, col_panel = st.columns([1, 2.8], gap="medium")
    else:
        col_main, col_panel = st.columns([1, 1], gap="medium")

    # 3. Alerts 리스트
    with col_main:
        with st.container(border=True):
            st.markdown("### Alerts")
            for inc in st.session_state.incidents:
                is_selected = st.session_state.dash_selected == inc['id']
                
                c_btn, c_stat = st.columns([4, 1])
                
                with c_btn:
                    if st.button(inc['name'], key=f"btn_{inc['id']}", use_container_width=True, 
                                 type="primary" if is_selected else "secondary"):
                        st.session_state.dash_selected = inc['id']
                        st.rerun()
                
                with c_stat:
                    st.markdown("<div style='height: 10px;'></div>", unsafe_allow_html=True)
                    st.caption(inc["status"])

    # 4. 상세 슬라이드 패널
    if is_panel_open:
        with col_panel:
            with st.container(border=True):
                sel = get_incident(st.session_state.dash_selected)
                
                st.markdown(f"### {sel['name']} Details")
                
                left_panel, right_panel = st.columns([1.4, 1])
                
                with left_panel:
                    render_graph(sel['id'], height=350)
                    
                with right_panel:
                    st.markdown("### AI Summary")
                    st.markdown(f"""
                        <div class='ai-summary-box'>
                            <div>🤖 {sel['ai']}</div>
                        </div>
                    """, unsafe_allow_html=True)
                    
                    # [추가] 버튼 클릭 시 Alerts 탭으로 즉시 이동 및 선택 사건 연동
                    st.markdown("<br>", unsafe_allow_html=True)
                    if st.button("Alerts 탭에서 자세히 보기", key="go_to_alerts_tab", use_container_width=True, type="primary"):
                        st.session_state.selected = sel['id']        # Alerts 탭이 열릴 사건 ID 지정
                        st.session_state.current_tab = 1             # Alerts 탭 인덱스
                        st.query_params["tab"] = "Alerts"            # URL 쿼리 파라미터 변경
                        st.rerun()                                   # 새로고침하여 즉시 탭 전환

                    st.markdown("<br>", unsafe_allow_html=True)
                    st.markdown("#### Chat")
                    
                    dash_history = st.session_state.chat.setdefault(sel["id"], [])
                    
                    for msg in dash_history:
                        with st.chat_message(msg["role"]):
                            st.write(msg["text"])
                    
                    if prompt := st.chat_input("Ask about this alert...", key="dash_chat_in"):
                        dash_history.append({"role": "user", "text": prompt})
                        ai_response = get_ai_chat_response(sel['name'], sel['detail'], prompt)
                        dash_history.append({"role": "assistant", "text": ai_response})
                        st.rerun()