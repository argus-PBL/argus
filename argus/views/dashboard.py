import streamlit as st
from utils import render_custom_metric, render_graph, get_incident

def tab_dashboard():
    # 1. 상단 KPI
    k1, k2, k3, k4 = st.columns(4)
    # 이미지 경로를 실제 존재하는 파일명으로 확인하세요 (예: warning.png 등)
    render_custom_metric(k1, "warning.png", "Host Threat Score", "9%", "Last refreshed: 11:06:17")
    render_custom_metric(k2, "loupe.png", "New Detections", "4,769", "Last refreshed: 11:06:17")
    render_custom_metric(k3, "hunting.png", "Total Hunting Leads", "60,201", "Last refreshed: 11:06:17")
    render_custom_metric(k4, "solution.png", "Remediated", "11", "Last refreshed: 11:06:17")

    st.markdown("<br>", unsafe_allow_html=True)
    
    left, center, right = st.columns([1, 1.4, 1])

    # 2. Alerts 블록
    with left:
        with st.container(border=True):
            st.markdown("### Alerts")
            tab1, tab2, tab3 = st.tabs(["Recent", "Filters", "Status"])
            
            with tab1:
                # 리스트 컨테이너 높이 제한 (스크롤 가능하게)
                with st.container(height=300):
                    for inc in st.session_state.incidents:
                        c1, c2, c3 = st.columns([0.2, 3, 1])
                        c1.checkbox("", key=f"dash_check_{inc['id']}", label_visibility="collapsed")
                        
                        # 선택된 항목 강조 스타일
                        is_selected = st.session_state.dash_selected == inc['id']
                        btn_type = "primary" if is_selected else "secondary"
                        
                        if c2.button(inc["name"], key=f"dash_title_{inc['id']}", use_container_width=True, type=btn_type):
                            st.session_state.dash_selected = inc["id"]
                            st.rerun()
                        c3.caption(inc["status"])

    # 3. Graph 블록
    with center:
        with st.container(border=True):
            st.markdown("### Interconnected Alert Graph")
            render_graph(st.session_state.dash_selected, height=350)

    # 4. AI Summary 블록
    with right:
        with st.container(border=True, height=435): # 높이를 고정하여 균형 맞춤
            st.markdown("### AI Summary")
            sel = get_incident(st.session_state.dash_selected)
            
            st.markdown(f"""
                <div class='ai-summary-box'>
                    <div style='font-weight: bold; margin-bottom: 8px;'>{sel['name']}</div>
                    <div>🤖 {sel['ai']}</div>
                </div>
            """, unsafe_allow_html=True)
            
            # 채팅 영역
            for msg in st.session_state.dash_chat:
                with st.chat_message(msg["role"]):
                    st.write(msg["text"])
            
            if prompt := st.chat_input("Ask about this host or alert...", key="dash_chat_in"):
                st.session_state.dash_chat.append({"role": "user", "text": prompt})
                # 여기에 간단한 더미 응답 추가 로직을 넣으면 더 좋습니다.
                st.rerun()