import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from utils import STATUSES, ACTIONS, get_incident # , render_json_graph
from .ai_service import get_chat_response, generate_ai_summary
import streamlit as st

# 새로 추가된 import
from views.graph_section import render_graph_filters, render_graph_section


# def fetch_mock_graph_data(scenario_id):
#     # 시나리오별 데이터를 따로 넣지 않으므로 빈 템플릿 반환
#     return {"nodes": [], "edges": []}

def get_sev_icon(sev):
    if sev == "High":
        return "⚠️"
    elif sev == "Medium":
        return "🚨"
    else:
        return "🛡️"

# @st.dialog("Attack Scenario Graph - Expanded View", width="large")
# def show_expanded_graph(raw_json):
#     st.markdown("전체 화면으로 확대된 공격 시나리오 그래프입니다. 마우스 드래그와 휠을 통해 탐색할 수 있습니다.")
#     render_json_graph(raw_json, height=600)

@st.dialog("Attack Scenario Graph - Expanded View", width="large")
def show_expanded_graph(scenario_id):
    st.markdown("전체 화면으로 확대된 공격 시나리오 그래프입니다.")
    conf = render_graph_filters("alt_zoom", scenario_id=scenario_id)
    render_graph_section("alt_zoom", conf, scenario_id=scenario_id, height=600)

def render_alert_list():
    st.markdown("""
    <style>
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

    rows = [r for r in st.session_state.get("incidents", []) if 
            (not query or query.lower() in str(r.get("scenario_id", r["id"])).lower() or query.lower() in r["name"].lower()) and
            (sev_f == "All" or r.get("severity", "High") == sev_f) and
            (sta_f == "All" or r["status"] == sta_f)]

    st.markdown("<div style='margin-bottom: 26px;'></div>", unsafe_allow_html=True)
    
    if not rows:
        st.info("No incidents found.")
        return

    for inc in rows:
        scenario_id = inc.get("scenario_id", inc["id"])
        sev_icon = get_sev_icon(inc.get('severity', 'High'))
        unread = inc["status"] == "Unread"
        
        c_dot, c_card, c_status = st.columns([0.3, 5.7, 1.3])

        with c_dot:
            st.markdown(f"<div style='margin-top: 14px; color: #3b82f6; font-size: 14px;'>{'●' if unread else ''}</div>", unsafe_allow_html=True)
            
        with c_card:
            card_label = f"{sev_icon}  Scenario ID: {scenario_id}"
            if st.button(card_label, key=f"select_card_alt_{inc['id']}", use_container_width=True):
                if inc["status"] == "Unread":
                    inc["status"] = "In Progress"
                    st.session_state[f"status_select_final_{inc['id']}"] = "In Progress"
                
                st.session_state.selected = inc["id"]
                st.rerun()
            
        with c_status:
            st.markdown("<div style='margin-top: 6px;'></div>", unsafe_allow_html=True)
            widget_key = f"status_select_final_{inc['id']}"
            
            if widget_key not in st.session_state:
                st.session_state[widget_key] = inc["status"]

            new_status = st.selectbox(
                "Status", STATUSES, 
                key=widget_key, 
                label_visibility="collapsed"
            )
            
            if new_status != inc["status"]:
                inc["status"] = new_status
                st.rerun()

def render_detail_panel(inc):
    if not inc:
        return

    is_fs = st.session_state.get("is_fullscreen", False)
    container_height = 850 if is_fs else 720

    with st.container(border=True, height=container_height):
        h1, h2, h3 = st.columns([7, 1, 1])
        sev_icon = get_sev_icon(inc.get('severity', 'High'))
        incident_id = inc.get("scenario_id", inc["id"])
        
        h1.markdown(f"### {sev_icon} Scenario ID: {incident_id}")
        h1.caption(f"Severity &nbsp; **{inc.get('severity', 'High')}**")
        
        zoom_label = "🗗" if is_fs else "🗖"
        if h2.button(zoom_label, key="toggle_fullscreen_alt", use_container_width=True):
            st.session_state.is_fullscreen = not is_fs
            st.rerun()
            
        if h3.button("✕", key="close_panel_alt", use_container_width=True):
            st.session_state.selected = None
            st.session_state.is_fullscreen = False 
            st.rerun()
            
        st.divider()

                # [OLD] raw_json = fetch_mock_graph_data(incident_id)
        graph = None

        if is_fs:
            left_panel, right_panel = st.columns([1.3, 1], gap="medium")
            with left_panel:
                c_title, c_filter, c_btn = st.columns([6, 1, 0.4], gap="small")
                with c_title:
                    st.markdown(f"#### Attack Scenario: {incident_id}")
                with c_filter:
                    conf = render_graph_filters("alt", scenario_id=incident_id)
                with c_btn:
                    if st.button("⤢", key=f"expand_graph_btn_alt_{inc['id']}",
                                 help="전체 화면으로 확대"):
                        show_expanded_graph(incident_id)
                graph = render_graph_section("alt", conf, scenario_id=incident_id, height=420)
            target_container = right_panel
        else:
            c_title, c_filter = st.columns([6, 1.4], gap="small")
            with c_title:
                st.markdown(f"#### Attack Scenario: {incident_id}")
            with c_filter:
                conf = render_graph_filters("alt", scenario_id=incident_id)
            graph = render_graph_section("alt", conf, scenario_id=incident_id, height=400)
            target_container = st.container()


        # raw_json = fetch_mock_graph_data(incident_id)

        # if is_fs:
        #     left_panel, right_panel = st.columns([1.3, 1], gap="medium")
        #     with left_panel:
        #         c_title, c_btn = st.columns([7, 0.4], gap="small")
        #         with c_title:
        #             st.markdown(f"#### Attack Scenario: {incident_id}")
        #         with c_btn:
        #             if raw_json and raw_json.get("nodes"):
        #                 if st.button("⤢", key=f"expand_graph_btn_alt_{inc['id']}", help="전체 화면으로 확대"):
        #                     show_expanded_graph(raw_json)

        #         if raw_json and raw_json.get("nodes"):
        #             render_json_graph(raw_json, height=420)
        #         else:
        #             st.warning("그래프 데이터를 찾을 수 없습니다.")
        #     target_container = right_panel
        # else:
        #     if raw_json and raw_json.get("nodes"):
        #         render_json_graph(raw_json, height=400)
        #     else:
        #         st.warning("그래프 데이터를 찾을 수 없습니다.")
        #     target_container = st.container()

        with target_container:
            st.markdown("#### AI Summary")
            if graph and graph.get("nodes"):
                with st.spinner("AI 분석 중..."):
                    # ai_explanation = generate_ai_summary(graph)
                    ai_explanation = "AI 요약문 생성 기능은 현재 토큰 제한으로 인해 비활성화되어 있습니다."             
            else:
                ai_explanation = "분석할 그래프 데이터가 없습니다."
                
            # st.markdown("#### AI Summary") 이후 원래 코드 -> 주석처리 
            # if raw_json and raw_json.get("nodes"):
            #     with st.spinner("AI 분석 중..."):
            #         # ai_explanation = generate_ai_summary(raw_json)
            #         ai_explanation = "AI 요약문 생성 기능은 현재 토큰 제한으로 인해 비활성화되어 있습니다."
            # else:
            #     ai_explanation = "분석할 그래프 데이터가 없습니다."

            st.markdown(f"""
                <div style='background-color: #161b22; padding: 12px; border-radius: 6px; border: 1px solid #30363d; font-size: 13px; color: #c9d1d9; line-height: 1.5;'>
                    {ai_explanation}
                </div>
            """, unsafe_allow_html=True)
            
            st.markdown("<br>", unsafe_allow_html=True)
            st.markdown("#### Recommended Actions")
            for name, impact in ACTIONS.get(inc["id"], []):
                a1, a2 = st.columns([3.5, 1.5])
                a1.markdown(f"**{name}**<br><span style='color:#8b949e; font-size: 11px;'>{impact}</span>", unsafe_allow_html=True)
                if a2.button("Kill" if "프로세스" in name else ("Isolate" if "격리" in name else "Block"), key=f"act_alt_{inc['id']}_{name}", use_container_width=True, type="primary" if "격리" in name or "종료" in name else "secondary"):
                    inc["responded"] = True
                    st.toast(f"Action executed: {name}")

        st.divider()

        st.markdown("#### 💬 Ask about this incident")
        history = st.session_state.chat.setdefault(inc["id"], [])
        for msg in history:
            with st.chat_message(msg["role"]):
                st.write(msg["text"])
                
        if prompt := st.chat_input("Ask a follow-up question about this incident...", key=f"chat_input_alt_{inc['id']}"):
            history.append({"role": "user", "text": prompt})
            with st.spinner("답변 생성 중..."):
                openai_history = [{"role": m["role"], "content": m["text"]} for m in history[:-1]]
                # ai_response = get_chat_response(raw_json if raw_json else {}, prompt, openai_history)
                ai_response = get_chat_response(graph or {}, prompt, openai_history)
            history.append({"role": "assistant", "text": ai_response})
            st.rerun()

def tab_alerts_view():
    st.markdown("## Alerts")
    
    if "is_fullscreen" not in st.session_state:
        st.session_state.is_fullscreen = False

    if "selected_incident" in st.session_state and st.session_state.selected_incident is not None:
        target_inc = next((i for i in st.session_state.get("incidents", []) if str(i.get("scenario_id")) == str(st.session_state.selected_incident)), None)
        if target_inc:
            st.session_state.selected = target_inc["id"]
        st.session_state.selected_incident = None

    selected_id = st.session_state.get("selected")
    current_inc = get_incident(selected_id) if selected_id else None

    if current_inc:
        if current_inc["status"] == "Unread":
            current_inc["status"] = "In Progress"
            st.session_state[f"status_select_final_{current_inc['id']}"] = "In Progress"

        if st.session_state.is_fullscreen:
            render_detail_panel(current_inc)
        else:
            left, right = st.columns([1.2, 1], gap="medium")
            with left:
                render_alert_list()
            with right:
                render_detail_panel(current_inc)
    else:
        st.session_state.is_fullscreen = False
        render_alert_list()