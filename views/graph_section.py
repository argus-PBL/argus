# 두 탭(dash, alerts)에서 공통으로 사용
"""그래프 섹션 공통 컴포넌트: 기간/병합모드 필터 + DB 조회 + 렌더 + 클릭 상세."""

import streamlit as st
from datetime import datetime, time, timezone

import db
from graph_builder import build_graph, DEFAULT_UNRESOLVED_POLICY
from utils import render_graph, render_node_detail

# 수정 전에는 @st.cache_data 데코레이터가 붙은 함수 안에서 db.apply_node_key_mode(mode) 를 호출
# 캐시가 히트되면 함수 본문이 실행되지 않아 노드 키 UPDATE가 건너뛰어짐 
# -> 그래서 DB의 graph_node_key 는 이전 모드로 남고, 
# 캐시를 타지 않는 fetch_node_members 가 어긋난 레코드를 집어와 Subject가 FILE로 보이는 거였는데
# 캐시되는 조회부와 캐시되지 않는 UPDATE부를 분리해서 해결 (fetch, load)
@st.cache_data(ttl=300, show_spinner=False)
def _fetch_graph(mode, netflow_mode, start_ns, end_ns, scenario_ids, policy, edge_detail, attack_only, filter_infra, max_nodes):
    rows = db.fetch_graph_rows(start_ns, end_ns,
                               scenario_ids=list(scenario_ids) if scenario_ids else None,
                               attack_only=attack_only)
    return build_graph(rows, unresolved_policy=policy, edge_detail=edge_detail,
                       filter_infra=filter_infra, max_nodes=max_nodes)


def _load_graph(mode, netflow_mode, start_ns, end_ns, scenario_ids, policy, edge_detail, attack_only, filter_infra=True, max_nodes=300):
    db.apply_node_key_mode(mode, netflow_mode=netflow_mode) # 캐시 밖에서 항상 실행
    return _fetch_graph(mode, netflow_mode, start_ns, end_ns, scenario_ids, policy, edge_detail, attack_only, filter_infra, max_nodes)

def _shared_prefix(key_prefix):
    """'dash_zoom' -> 'dash', 'alt_zoom' -> 'alt' 처럼 확대뷰와 본체가
    같은 저장값을 공유하도록 접미사를 제거한 공통 네임스페이스를 반환."""
    if key_prefix.endswith("_zoom"):
        return key_prefix[: -len("_zoom")]
    return key_prefix

def render_graph_filters(key_prefix, scenario_id=None):
    """기간 + 시간대 + 병합 기준 컨트롤 (팝오버). 반환: (mode, netflow_mode, start_ns, end_ns, policy, class_role)"""
    lo_d, hi_d = db.get_date_range()
    if lo_d is None:
        st.error("DB에 이벤트 데이터가 없습니다.")
        return None

    shared = _shared_prefix(key_prefix)

    # 시나리오에 고정 시간창이 있으면 그 값으로 위젯을 채우고 잠근다.
    scenario_window = db.get_scenario_window_ns(scenario_id) if scenario_id else None
    locked_by_scenario = scenario_window is not None

    with st.popover("조건", use_container_width=False):
        st.markdown("**기간**")

        if locked_by_scenario:
            w_start_ns, w_end_ns = scenario_window
            w_start_dt = db.nanos_to_datetime(w_start_ns)
            w_end_dt = db.nanos_to_datetime(w_end_ns)
            st.caption(f"🔒 이 시나리오는 고정 시간창을 사용합니다: "
                       f"{w_start_dt.strftime('%Y-%m-%d %H:%M')} ~ {w_end_dt.strftime('%Y-%m-%d %H:%M')}")
            s_d, e_d = w_start_dt.date(), w_end_dt.date()
            s_t, e_t = w_start_dt.time(), w_end_dt.time()
            # 날짜/시간 위젯은 참고용으로만 비활성 표시
            dc1, dc2 = st.columns(2)
            dc1.date_input("시작일", value=s_d, disabled=True, key=f"{key_prefix}_s_date_locked")
            dc2.date_input("종료일", value=e_d, disabled=True, key=f"{key_prefix}_e_date_locked")
            tc1, tc2 = st.columns(2)
            tc1.time_input("시작 시각", value=s_t, disabled=True, key=f"{key_prefix}_start_t_locked")
            tc2.time_input("종료 시각", value=e_t, disabled=True, key=f"{key_prefix}_end_t_locked")
        else:
            saved_s_date_key = f"{shared}_s_date_saved"
            saved_e_date_key = f"{shared}_e_date_saved"
            saved_s_d = st.session_state.get(saved_s_date_key, lo_d)
            saved_e_d = st.session_state.get(saved_e_date_key, hi_d)

            dc1, dc2 = st.columns(2)
            s_d = dc1.date_input("시작일", value=saved_s_d, min_value=lo_d, max_value=hi_d,
                                 key=f"{key_prefix}_s_date", format="YYYY-MM-DD")
            e_d = dc2.date_input("종료일", value=saved_e_d, min_value=lo_d, max_value=hi_d,
                                 key=f"{key_prefix}_e_date", format="YYYY-MM-DD")
            if e_d < s_d:
                e_d = s_d
            st.session_state[saved_s_date_key] = s_d
            st.session_state[saved_e_date_key] = e_d

            saved_s_t_key = f"{shared}_s_t_saved"
            saved_e_t_key = f"{shared}_e_t_saved"
            saved_s_t = st.session_state.get(saved_s_t_key, time(0, 0))
            saved_e_t = st.session_state.get(saved_e_t_key, time(23, 59, 59))

            tc1, tc2 = st.columns(2)
            s_t = tc1.time_input("시작 시각", value=saved_s_t, key=f"{key_prefix}_start_t")
            e_t = tc2.time_input("종료 시각", value=saved_e_t, key=f"{key_prefix}_end_t")
            st.session_state[saved_s_t_key] = s_t
            st.session_state[saved_e_t_key] = e_t

        st.divider()

        st.markdown("**병합 기준**")
        mode_opts = ["tgid (프로세스 인스턴스)", "path (프로그램)"]
        saved_key = f"{shared}_mode_saved"
        saved = st.session_state.get(saved_key, mode_opts[0])
        mode_label = st.radio("노드 병합 기준", mode_opts,
                              index=mode_opts.index(saved) if saved in mode_opts else 0,
                              key=f"{key_prefix}_mode")
        st.session_state[saved_key] = mode_label
        mode = db.MODE_PATH if mode_label.startswith("path") else db.MODE_TGID

        netflow_opts = ["ip만 (기본)", "ip:port"]
        saved_nf_key = f"{shared}_netflow_saved"
        saved_nf = st.session_state.get(saved_nf_key, netflow_opts[0])
        netflow_label = st.radio("NetFlow 병합 기준", netflow_opts,
                                 index=netflow_opts.index(saved_nf) if saved_nf in netflow_opts else 0,
                                 key=f"{key_prefix}_netflow_mode")
        st.session_state[saved_nf_key] = netflow_label
        netflow_mode = db.NETFLOW_IP_PORT if netflow_label.startswith("ip:port") else db.NETFLOW_IP_ONLY

        saved_policy_key = f"{shared}_policy_saved"
        saved_policy = st.session_state.get(saved_policy_key, DEFAULT_UNRESOLVED_POLICY)
        policy_opts = ["include", "collapse", "drop"]
        policy = st.selectbox("미해석 노드", policy_opts,
                            index=policy_opts.index(saved_policy) if saved_policy in policy_opts else 0,
                            key=f"{key_prefix}_policy",
                            help="MemoryObject 등 저장하지 않는 타입의 참조 처리 방식")
        st.session_state[saved_policy_key] = policy

        st.divider()

        st.markdown("**표시 노드 수 제한**")
        saved_maxn_key = f"{shared}_max_nodes_saved"
        saved_maxn = st.session_state.get(saved_maxn_key, 300)
        max_nodes = st.slider(
            "최대 노드 수", min_value=50, max_value=2000, step=50,
            value=saved_maxn, key=f"{key_prefix}_max_nodes",
            help="활동량(event_count)이 많은 노드부터 이 개수만큼만 표시합니다. "
                 "너무 많으면 렌더링이 느려집니다."
        )
        st.session_state[saved_maxn_key] = max_nodes

        st.divider()

        # ---- classification_role 기반 필터: strong_anchor/correlation_anchor로는
        #      원하는 만큼 걸러지지 않아 보류. is_attack=1 필터로 대체.
        #      나중에 필요해지면 아래 주석을 풀고 사용.
        # st.markdown("**분류 기준**")
        # class_role_opts = ["strong_anchor", "correlation_anchor"]
        # saved_cr_key = f"{shared}_class_role_saved"
        # saved_cr = st.session_state.get(saved_cr_key, db.CLASS_ROLE_STRONG)
        # class_role = st.radio(
        #     "Classification Role", class_role_opts,
        #     index=class_role_opts.index(saved_cr) if saved_cr in class_role_opts else 0,
        #     key=f"{key_prefix}_class_role",
        #     help="이벤트의 classification_role 기준으로 필터링",
        # )
        # st.session_state[saved_cr_key] = class_role

    edge_detail = "simple"   # 엣지 표시는 항상 간단 모드 고정
    attack_only = True       # is_attack=1 인 이벤트만 조회 (고정, UI 노출 안 함)

    if locked_by_scenario:
        return mode, netflow_mode, w_start_ns, w_end_ns, policy, edge_detail, attack_only, max_nodes

    start_dt = datetime.combine(s_d, s_t).replace(tzinfo=timezone.utc)
    end_dt = datetime.combine(e_d, e_t).replace(tzinfo=timezone.utc)

    if start_dt >= end_dt:
        st.error("종료 시각이 시작 시각보다 뒤여야 합니다.")
        return None

    return mode, netflow_mode, db.date_to_nanos(start_dt), db.date_to_nanos(end_dt), policy, edge_detail, attack_only, max_nodes

def render_graph_section(key_prefix, conf, scenario_id=None, height=420, show_detail=True):
    """
    그래프 섹션 렌더링. conf는 render_graph_filters()의 반환값을 그대로 받는다.
    (필터 UI 자체는 호출부에서 원하는 위치에 배치)
    반환: build_graph 결과(AI 요약 등에 재사용)
    """
    if conf is None:
        lo, hi = db.get_time_range()
        mode, start_ns, end_ns = db.get_current_mode(), lo, (hi or 0) + 1
        netflow_mode = db.NETFLOW_IP_ONLY
        policy = DEFAULT_UNRESOLVED_POLICY
        edge_detail = "simple"
        attack_only = True
        max_nodes = 300
    else:
        mode, netflow_mode, start_ns, end_ns, policy, edge_detail, attack_only, max_nodes = conf

    # 시나리오 버튼별 고정 시간창이 있으면 날짜 필터 대신 이걸 강제 사용
    window = db.get_scenario_window_ns(scenario_id) if scenario_id else None
    if window:
        start_ns, end_ns = window

    scenarios = None  # scenario_id 컬럼은 더 이상 필터 조건으로 쓰지 않음
    #scenarios = (scenario_id,) if scenario_id else None

    ctx_state = f"{key_prefix}_last_ctx"
    ctx = (mode, netflow_mode, scenario_id)
    if st.session_state.get(ctx_state) != ctx:
        st.session_state[ctx_state] = ctx
        st.session_state.pop(f"{key_prefix}_selected_node", None)

    graph = _load_graph(mode, netflow_mode, start_ns, end_ns, scenarios, policy, edge_detail, attack_only,
                        filter_infra=True, max_nodes=max_nodes)

    s = graph["stats"]
    truncated_note = " (상한 초과, 상위 노드만 표시)" if s.get("truncated") else ""
    st.caption(f"노드 {s['node_count']} · 엣지 {s['edge_count']} · "
               f"이벤트 {s['weight_total']} · 병합기준 {mode}/{netflow_mode} · "
               f"인프라필터 {s.get('infra_dropped_edges', 0)}건 제외{truncated_note}")

    sig = f"{scenario_id}_{start_ns}_{end_ns}_{mode}_{netflow_mode}_{policy}_{edge_detail}_{attack_only}_{max_nodes}"
    clicked = render_graph(graph, height=height, key=f"{key_prefix}_graph_{sig}")

    state_key = f"{key_prefix}_selected_node"
    if clicked:
        st.session_state[state_key] = clicked

    if show_detail:
        node_key = st.session_state.get(state_key)
        if node_key:
            with st.container(border=True):
                cA, cB = st.columns([8, 1])
                cB.button("✕", key=f"{key_prefix}_close_node",
                          on_click=lambda: st.session_state.pop(state_key, None))
                render_node_detail(node_key, start_ns, end_ns, scenarios)
        else:
            st.caption("노드를 더블클릭하면 병합된 레코드 전체를 볼 수 있습니다.")

    return graph