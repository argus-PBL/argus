import streamlit as st
from utils import render_custom_metric, render_graph, get_incident

def tab_dashboard():
    
    # [수정] 양쪽 컨테이너의 높이를 정확히 일치시키기 위한 강화된 CSS
    st.markdown("""
        <style>
            /* 메인 컬럼 내의 컨테이너들이 수직으로 꽉 차도록 설정 */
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

    # 2. 레이아웃 설정 (패널이 열릴 때와 안 열릴 때의 비율 최적화)
    is_panel_open = st.session_state.get("dash_selected") is not None

    if is_panel_open:
        # 패널이 열려있을 때: Alerts 목록을 1, 상세 패널을 2.8 비율로 배분하여 공간 확보
        col_main, col_panel = st.columns([1, 2.8], gap="medium")
    else:
        # 패널이 닫혀있을 때: Alerts 목록을 조금 더 여유 있게 표시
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
                    
                    st.markdown("<br>", unsafe_allow_html=True)
                    st.markdown("#### Chat")
                    
                    for msg in st.session_state.dash_chat:
                        with st.chat_message(msg["role"]):
                            st.write(msg["text"])
                    
                    if prompt := st.chat_input("Ask about this alert...", key="dash_chat_in"):
                        st.session_state.dash_chat.append({"role": "user", "text": prompt})
                        st.rerun()