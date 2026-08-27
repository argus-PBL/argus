"""
지금 dashboard.py와 alerts.py에서 그래프를 그리는 흐름은 아래와 같음.
raw_json = fetch_mock_graph_data(current_incident_id)   # {"nodes": [], "edges": []}
...
render_json_graph(raw_json, height=400)

그런데 위의 코드에서 incident_id 방식은 이제 구식 -> 활용 못 함.

로컬 db에서 가져오려면 목 함수가 사라지고 -> DB 조회와 그래프 변환
rows = db.fetch_graph_rows(start_ns, end_ns, ...)
graph = build_graph(rows)
clicked = render_graph(graph, height=400)
=> render_json_graph에 넘기던 인자 자체가 달라짐
"""


import sys
import os
import streamlit as st

# from utils import (
#     render_custom_metric,
#     render_json_graph,
# )

from utils import render_custom_metric
from views.graph_section import render_graph_section
from views.ai_service import get_chat_response
from views.graph_section import render_graph_filters, render_graph_section

import db

from views.ai_service import (
    generate_ai_summary, 
    get_chat_response, 
    get_ai_explanation
)

sys.path.append(os.path.dirname(os.path.abspath(__file__)))

# 안 쓰는 내용(밑) 주석처리
# def get_mock_scenario_ids():
#     return ["10303", "10311", "10406", "10408"]

# DB에서 조회하도록 변경! (에스더)
def get_mock_scenario_ids():
    return db.get_scenario_ids()          

def fetch_mock_graph_data(scenario_id):
    # 시나리오별 데이터를 따로 넣지 않으므로 빈 템플릿 반환
    return {"nodes": [], "edges": []}

# 안 쓰는 내용(밑) 주석처리
# @st.dialog("Attack Scenario Graph - Expanded View", width="large")
# def show_expanded_graph(raw_json):
#     st.markdown("전체 화면으로 확대된 공격 시나리오 그래프입니다. 마우스 드래그와 휠을 통해 탐색할 수 있습니다.")
#     render_json_graph(raw_json, height=600)

# 새로운 그래프 렌더링 방식 적용 -> utils에 정의해둠
@st.dialog("Attack Scenario Graph - Expanded View", width="large")
def show_expanded_graph(scenario_id):
    st.markdown("전체 화면으로 확대된 공격 시나리오 그래프입니다.")
    conf = render_graph_filters("dash_zoom", scenario_id=scenario_id)
    render_graph_section("dash_zoom", conf, scenario_id=scenario_id, height=700)

def tab_dashboard():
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

    # # 1. 상단 KPI (수정해야함)
    # k1, k2, k3, k4 = st.columns(4)
    # render_custom_metric(k1, "warning.png", "Host Threat Score", "9%", "Last refreshed: 11:06:17")
    # render_custom_metric(k2, "loupe.png", "New Detections", "4,769", "Last refreshed: 11:06:17")
    # render_custom_metric(k3, "hunting.png", "Total Hunting Leads", "60,201", "Last refreshed: 11:06:17")
    # render_custom_metric(k4, "solution.png", "Remediated", "11", "Last refreshed: 11:06:17")

    st.markdown("<br>", unsafe_allow_html=True)

    # 만약 사용자가 dashboard 탭에서 선택한 '사건(탭 왼쪽 리스트)'이 없으면 None으로 설정
    if "dash_selected" not in st.session_state:
        st.session_state["dash_selected"] = None

    # def get_mock_scenario_ids():
    #     return ["10303", "10311", "10406", "10408"]
    scenario_ids = get_mock_scenario_ids() # scenario_ids에는 이미 정의된 시나리오 리스트가 담김
    
    # (현재 선택된 시나리오가 없거나(or)선택된 시나리오가 scenario_ids에 없고) - 동시에(and) scenario_ids에 값(list)이 존재하면
    #  session_state["dash_selected"]를 "첫 번째 시나리오의 ID(10303)"로 설정
    if scenario_ids and (st.session_state["dash_selected"] is None or st.session_state["dash_selected"] not in scenario_ids):
        st.session_state["dash_selected"] = scenario_ids[0]

    # session_state["dash_selected"]에는 시나리오 ID가 들어있고, 
    # 이 값을 current_incident_id에 담아 현재 선택된 시나리오 ID를 확인
    current_incident_id = st.session_state.get("dash_selected")

    # 그리고 이 current_incident_id가 None이 아니면 -> 우측 값은 True -> is_panel_open도 True
    # 현재 선택된 시나리오가 있을 때 is_panel_open은 True가 되어 우측 패널이 열리게 됨
    is_panel_open = current_incident_id is not None

    if is_panel_open:
        # 대시보드 상에서 시나리오(그래프)가 선택되면, 좌측 컬럼은 1, 우측 컬럼은 2.8의 비율로 설정
        # 좌측 컬럼은 1, 우측 컬럼은 2.8의 비율로 설정
        col_main, col_panel = st.columns([1, 2.8], gap="medium")
    else:
        # 시나리오 X -> 좌측 컬럼은 1, 우측 컬럼은 0.5의 비율로 설정
        col_main, col_panel = st.columns([1, 1], gap="medium")

    # 3. Alerts 리스트 
    with col_main:
        with st.container(border=True):
            st.markdown("### Alerts")
            
            if not scenario_ids:
                st.warning("표시할 시나리오 ID가 없습니다.")
            else:
                scenario_names = {
                    "10303": "Scenario ID: 10303",
                    "10311": "Scenario ID: 10311",
                    "10406": "Scenario ID: 10406",
                    "10408": "Scenario ID: 10408"
                }

                for sid in scenario_ids:
                    is_selected = current_incident_id == sid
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
    if is_panel_open and current_incident_id:
        with col_panel:
            with st.container(border=True):
                # [OLD] raw_json = fetch_mock_graph_data(current_incident_id)

                left_panel, right_panel = st.columns([1.4, 1], gap="medium")

                with left_panel:
                    c_title, c_filter, c_btn = st.columns([6, 1, 0.4], gap="small")
                    with c_title:
                        st.markdown(f"### Attack Scenario: {current_incident_id}")
                    with c_filter:
                        conf = render_graph_filters("dash", scenario_id=current_incident_id)
                    with c_btn:
                        if st.button("⤢", key=f"expand_graph_btn_{current_incident_id}",
                                    help="전체 화면으로 확대"):
                            show_expanded_graph(current_incident_id)

                    graph = render_graph_section("dash", conf, scenario_id=current_incident_id, height=400)
                with right_panel:
                    st.markdown("#### AI Summary")

                    if graph and graph.get("nodes"):
                        # with st.spinner("AI 분석 중..."):
                        #     ai_explanation = generate_ai_summary(graph)
                        ai_explanation = "AI 요약문 생성 기능은 현재 토큰 제한으로 인해 비활성화되어 있습니다."
                    else:
                        ai_explanation = "분석할 그래프 데이터가 없습니다."

                    st.markdown(ai_explanation)


        # 여기서부터 if is_panel_open and current_incident_id: 이후의 기존코드 -> 주석처리
        # with col_panel:
        #     with st.container(border=True):
                
        #         raw_json = fetch_mock_graph_data(current_incident_id)

        #         left_panel, right_panel = st.columns([1.4, 1], gap="medium")
                
        #         with left_panel:
        #             c_title, c_btn = st.columns([7, 0.4], gap="small")
        #             with c_title:
        #                 st.markdown(f"### Attack Scenario: {current_incident_id}")
        #             with c_btn:
        #                 if raw_json and "nodes" in raw_json and len(raw_json["nodes"]) > 0:
        #                     if st.button("⤢", key=f"expand_graph_btn_{current_incident_id}", help="전체 화면으로 확대"):
        #                         show_expanded_graph(raw_json)
                                
        #         # right_panel에는 AI Summary 및 Chat 기능
        #         with right_panel:
        #             st.markdown("### AI Summary")
        #             st.markdown("<br>", unsafe_allow_html=True)
                    
        #             # 1. raw_json이 제대로 들어왔는지 확인하고 요약문 생성
        #             if raw_json and "nodes" in raw_json and len(raw_json["nodes"]) > 0:
        #                 #summary_text = generate_ai_summary(raw_json) -> 토큰때문에 우선 주석처리함.
        #                 summary_text = "AI 요약문 생성 기능은 현재 토큰 제한으로 인해 비활성화되어 있습니다."
        #                 st.info(summary_text)
        #             else:
        #                 st.info("raw_json에 분석 가능한 데이터가 없습니다. AI를 호출하지 않습니다.")
                    
        #             if st.button("Alerts 탭에서 자세히 보기", key="go_to_alerts_tab", use_container_width=True, type="primary"):
        #                 # st.session_state.selected 대신 Alerts 탭이 감지하는 selected_incident에 시나리오 ID를 전달합니다.
        #                 st.session_state.selected_incident = current_incident_id
                        
        #                 # 탭 전환 상태 설정 (앱 구조에 맞게 유지)
        #                 st.session_state.current_tab_name = "Alerts"
        #                 st.query_params["tab"] = "Alerts"
        #                 st.rerun()

        #             st.markdown("<br>", unsafe_allow_html=True)
        #             st.markdown("#### Chat")
                    
        #             dash_history = st.session_state.setdefault("chat", {}).setdefault(current_incident_id, [])
                    
        #             for msg in dash_history:
        #                 with st.chat_message(msg["role"]):
        #                     st.write(msg["text"])
                    
        #             if prompt := st.chat_input("Ask about this alert...", key="dash_chat_in"):
        #                 dash_history.append({"role": "user", "text": prompt})
                        
        #                 with st.spinner("답변 생성 중..."):
        #                     openai_history = [{"role": m["role"], "content": m["text"]} for m in dash_history[:-1]]
        #                     ai_response = get_chat_response(raw_json if raw_json else {}, prompt, openai_history)
                            
        #                 dash_history.append({"role": "assistant", "text": ai_response})
        #                 st.rerun()