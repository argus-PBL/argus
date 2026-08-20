import sys
import os
import streamlit as st

# utils 관련 함수 명시적 임포트
from utils import (
    render_custom_metric, 
    get_incident, 
    render_json_graph
)

# ai_service 함수들 명시적 임포트
from views.ai_service import (
    generate_ai_summary, 
    get_chat_response, 
    get_ai_explanation
)

# neo4j_service 함수들 명시적 임포트
from views.neo4j_service import (
    fetch_neo4j_graph, 
    get_all_scenario_ids
)

sys.path.append(os.path.dirname(os.path.abspath(__file__)))

# 그래프를 전체 화면(팝업)으로 확대해주는 다이얼로그 함수
@st.dialog("Attack Scenario Graph - Expanded View", width="large")
def show_expanded_graph(raw_json):
    st.markdown("전체 화면으로 확대된 공격 시나리오 그래프입니다. 마우스 드래그와 휠을 통해 탐색할 수 있습니다.")
    render_json_graph(raw_json, height=600)

def tab_dashboard():
    
    # 레이아웃 정렬 및 패널 세로 높이를 키우기 위한 CSS 커스텀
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
            
            /* 확대 버튼을 정사각형 크기로 고정하고 우측 라인에 정렬 */
            div[data-testid="column"] button[kind="secondary"] {
                height: 36px !important;
                width: 36px !important;
                min-width: 36px !important;
                padding: 0px !important;
                display: flex !important;
                align-items: center !important;
                justify-content: center !important;
                margin-top: 2px;
                float: right;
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

    # 세션 상태 초기화 (dash_selected를 scenario_id 기반으로 관리)
    if "dash_selected" not in st.session_state:
        st.session_state["dash_selected"] = None

    # 2. 레이아웃 설정
    is_panel_open = st.session_state.get("dash_selected") is not None

    if is_panel_open:
        col_main, col_panel = st.columns([1, 2.8], gap="medium")
    else:
        col_main, col_panel = st.columns([1, 1], gap="medium")

    # 3. Alerts 리스트
    with col_main:
        with st.container(border=True):
            st.markdown("### Alerts (All Scenarios)")
            
            scenario_ids = get_all_scenario_ids()
            
            if not scenario_ids:
                st.warning("DB에서 감지된 scenario_id가 없습니다.")
            else:
                if st.session_state["dash_selected"] is None or st.session_state["dash_selected"] not in scenario_ids:
                    st.session_state["dash_selected"] = scenario_ids[0]
                
                scenario_names = {}  # 필요시 사건 이름 매핑

                for sid in scenario_ids:
                    is_selected = st.session_state.dash_selected == sid
                    button_text = scenario_names.get(sid, f"Scenario ID: {sid}")
                    
                    c_btn, c_stat = st.columns([4, 1])
                    
                    with c_btn:
                        if st.button(button_text, key=f"btn_scenario_{sid}", use_container_width=True, 
                                     type="primary" if is_selected else "secondary"):
                            st.session_state.dash_selected = sid
                            st.rerun()
                    
                    with c_stat:
                        st.markdown("<div style='height: 10px;'></div>", unsafe_allow_html=True)
                        st.caption("Active")

    # 4. 상세 슬라이드 패널
    if is_panel_open:
        with col_panel:
            with st.container(border=True):
                current_incident_id = st.session_state.dash_selected  # 동적 ID
                
                # Neo4j 그래프 데이터 로딩
                with st.spinner("Neo4j에서 실시간 공격 그래프 로딩 중..."):
                    raw_json = fetch_neo4j_graph(current_incident_id)
                
                # 상세 슬라이드 패널 내부의 좌우 패널 구성 (그래프 | AI 요약 및 챗봇)
                left_panel, right_panel = st.columns([1.4, 1], gap="medium")
                
                with left_panel:
                    c_title, c_btn = st.columns([7, 0.4], gap="small")
                    with c_title:
                        st.markdown(f"### Attack Scenario: {current_incident_id}")
                    with c_btn:
                        if raw_json and "nodes" in raw_json and len(raw_json["nodes"]) > 0:
                            if st.button("⤢", key=f"expand_graph_btn_{current_incident_id}", help="전체 화면으로 확대"):
                                show_expanded_graph(raw_json)

                    # 그래프 렌더링 및 클릭 이벤트 연동 코드
                    if raw_json is not None and isinstance(raw_json, dict):
                        nodes = raw_json.get("nodes", [])
                        edges = raw_json.get("edges", raw_json.get("links", []))
                        
                        if len(nodes) > 0:
                            try:
                                # 1. 그래프 렌더링 및 클릭된 선택 데이터(selected_data) 수신
                                selected_data = render_json_graph(raw_json, height=400)
                                
                                st.markdown("---")
                                st.markdown("#### 🔍 노드 및 엣지 상세 분석")
                                
                                # 2. 그래프에서 직접 노드를 클릭했을 때의 처리
                                clicked_node = None
                                if selected_data and isinstance(selected_data, dict):
                                    selected_points = selected_data.get("selection", {}).get("points", [])
                                    if selected_points:
                                        point_idx = selected_points[0].get("pointIndex")
                                        if point_idx is not None and point_idx < len(nodes):
                                            clicked_node = nodes[point_idx].get("data", nodes[point_idx])
                                
                                # 3. 클릭된 노드가 없다면 기존처럼 셀렉트박스로도 선택 가능하도록 폴백 제공
                                node_options = {f"[{n.get('data', n).get('label', 'Node')}] {n.get('data', n).get('name', 'Unknown')} (ID: {n.get('data', n).get('id', 'N/A')[-6:]})": n.get('data', n) for n in nodes}
                                
                                if clicked_node:
                                    st.success(f"📌 그래프에서 선택된 노드: {clicked_node.get('name', 'Unknown')}")
                                else:
                                    selected_label = st.selectbox("또는 목록에서 노드를 직접 선택하세요:", list(node_options.keys()), key=f"edge_inspect_{current_incident_id}")
                                    if selected_label:
                                        clicked_node = node_options[selected_label]
                                
                                # 4. 선택된 노드가 존재할 경우 정보 및 연결된 엣지 출력
                                if clicked_node:
                                    clicked_node_id = clicked_node.get("id")
                                    
                                    col1, col2, col3 = st.columns(3)
                                    col1.metric("노드 이름", str(clicked_node.get("name", "Unknown")))
                                    col2.metric("노드 타입", str(clicked_node.get("label", "Node")))
                                    col3.metric("노드 색상", str(clicked_node.get("color", "N/A")))
                                    
                                    # 연결된 엣지 필터링
                                    related_edges = []
                                    for e in edges:
                                        edge_data = e.get("data", e)
                                        src = str(edge_data.get("source") or edge_data.get("from"))
                                        tgt = str(edge_data.get("target") or edge_data.get("to"))
                                        
                                        if src == str(clicked_node_id) or tgt == str(clicked_node_id):
                                            related_edges.append(edge_data)
                                            
                                    st.markdown(f"##### 🔀 연결된 엣지 관계 ({len(related_edges)}개)")
                                    if related_edges:
                                        for idx, re_edge in enumerate(related_edges):
                                            st.write(f"**Edge #{idx+1} 타입:** `{re_edge.get('label', 'UNKNOWN')}`")
                                            st.json(re_edge)
                                    else:
                                        st.info("이 노드와 직접 연결된 엣지 데이터를 찾지 못했습니다.")
                                
                            except Exception as e:
                                st.error(f"분석 중 오류 발생: {e}")
                        else:
                            st.warning("Neo4j에서 가져온 그래프 데이터에 노드가 없습니다.")
                    else:
                        st.warning(f"Neo4j DB에서 해당 시나리오(ID: {current_incident_id})의 그래프 데이터를 가져오지 못했습니다.")
                
                with right_panel:
                    st.markdown("### AI Summary")
                    
                    if raw_json:
                        with st.spinner("AI 분석 중..."):
                            dynamic_summary = generate_ai_summary(raw_json)
                    else:
                        dynamic_summary = "분석할 그래프 데이터가 없습니다."

                    st.markdown(f"""
                        <div class='ai-summary-box'>
                            <div>{dynamic_summary}</div>
                        </div>
                    """, unsafe_allow_html=True)
                    
                    st.markdown("<br>", unsafe_allow_html=True)
                    if st.button("Alerts 탭에서 자세히 보기", key="go_to_alerts_tab", use_container_width=True, type="primary"):
                        st.session_state.selected = current_incident_id
                        st.session_state.current_tab_name = "Alerts"
                        st.query_params["tab"] = "Alerts"
                        st.rerun()

                    st.markdown("<br>", unsafe_allow_html=True)
                    st.markdown("#### Chat")
                    
                    dash_history = st.session_state.setdefault("chat", {}).setdefault(current_incident_id, [])
                    
                    for msg in dash_history:
                        with st.chat_message(msg["role"]):
                            st.write(msg["text"])
                    
                    if prompt := st.chat_input("Ask about this alert...", key="dash_chat_in"):
                        dash_history.append({"role": "user", "text": prompt})
                        
                        with st.spinner("답변 생성 중..."):
                            openai_history = [{"role": m["role"], "content": m["text"]} for m in dash_history[:-1]]
                            ai_response = get_chat_response(raw_json if raw_json else {}, prompt, openai_history)
                            
                        dash_history.append({"role": "assistant", "text": ai_response})
                        st.rerun()
                        
