import streamlit as st
from utils import render_custom_metric, render_graph, get_incident

def tab_dashboard():
    
    # 1. 상단 KPI
    k1, k2, k3, k4 = st.columns(4)
    render_custom_metric(k1, "warning.png", "Host Threat Score", "9%", "Last refreshed: 11:06:17")
    render_custom_metric(k2, "loupe.png", "New Detections", "4,769", "Last refreshed: 11:06:17")
    render_custom_metric(k3, "hunting.png", "Total Hunting Leads", "60,201", "Last refreshed: 11:06:17")
    render_custom_metric(k4, "solution.png", "Remediated", "11", "Last refreshed: 11:06:17")

    st.markdown("<br>", unsafe_allow_html=True)

    # 2. 상태에 따른 동적 레이아웃 설정
    is_panel_open = st.session_state.get("dash_selected") is not None

    if is_panel_open:
        col_main, col_panel = st.columns([1, 2])
    else:
        # 패널이 닫혀있을 때 중앙 배치
        _, col_main, _ = st.columns([1, 2, 1])

    # 3. Alerts 리스트
    with col_main:
        with st.container(border=True):
            st.markdown("### Alerts")
            for inc in st.session_state.incidents:
                is_selected = st.session_state.dash_selected == inc['id']
                
                # 버튼과 상태 문구를 좌우로 배치 (비율 4:1)
                c_btn, c_stat = st.columns([4, 1])
                
                with c_btn:
                    if st.button(inc['name'], key=f"btn_{inc['id']}", use_container_width=True, 
                                   type="primary" if is_selected else "secondary"):
                        st.session_state.dash_selected = inc['id']
                        st.rerun()
                
                with c_stat:
                    st.markdown("<div style='height: 10px;'></div>", unsafe_allow_html=True)
                    st.caption(inc["status"])

    # 4. 상세 슬라이드 패널 (클릭 시에만 생성)
    if is_panel_open:
        with col_panel:
            with st.container(border=True):
                sel = get_incident(st.session_state.dash_selected)
                
                # 상단 헤더 및 닫기 버튼
                c_header, c_close = st.columns([10, 1])
                
                with c_header:
                    st.markdown(f"### {sel['name']} Details")
                
                with c_close:
                    if st.button("✕", key="close_btn", use_container_width=True):
                        st.session_state.dash_selected = None
                        st.rerun()
                
                # 메인 영역: 좌측 그래프 / 우측 (AI Summary + Chat)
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
                    
                    # 채팅 기록 출력
                    for msg in st.session_state.dash_chat:
                        with st.chat_message(msg["role"]):
                            st.write(msg["text"])
                    
                    # 채팅 입력창
                    if prompt := st.chat_input("Ask about this alert...", key="dash_chat_in"):
                        st.session_state.dash_chat.append({"role": "user", "text": prompt})
                        st.rerun()

    