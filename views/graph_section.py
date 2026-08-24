# 두 탭(dash, alerts)에서 공통으로 사용
"""그래프 섹션 공통 컴포넌트: 기간/병합모드 필터 + DB 조회 + 렌더 + 클릭 상세."""

import streamlit as st

import db
from graph_builder import build_graph, DEFAULT_UNRESOLVED_POLICY
from utils import render_graph, render_node_detail

# 수정 전에는 @st.cache_data 데코레이터가 붙은 함수 안에서 db.apply_node_key_mode(mode) 를 호출
# 캐시가 히트되면 함수 본문이 실행되지 않아 노드 키 UPDATE가 건너뛰어짐 
# -> 그래서 DB의 graph_node_key 는 이전 모드로 남고, 
# 캐시를 타지 않는 fetch_node_members 가 어긋난 레코드를 집어와 Subject가 FILE로 보이는 거였는데
# 캐시되는 조회부와 캐시되지 않는 UPDATE부를 분리해서 해결 (fetch, load)
@st.cache_data(ttl=300, show_spinner=False)
def _fetch_graph(mode, start_ns, end_ns, scenario_ids, policy):
    rows = db.fetch_graph_rows(start_ns, end_ns,
                               scenario_ids=list(scenario_ids) if scenario_ids else None)
    return build_graph(rows, unresolved_policy=policy)

def _load_graph(mode, start_ns, end_ns, scenario_ids, policy):
    db.apply_node_key_mode(mode)          # 캐시 밖에서 항상 실행
    return _fetch_graph(mode, start_ns, end_ns, scenario_ids, policy)


def render_graph_filters(key_prefix, scenario_id=None):
    """기간 + 병합 기준 컨트롤. 반환: (mode, start_ns, end_ns, policy)"""
    lo_d, hi_d = db.get_date_range()
    if lo_d is None:
        st.error("DB에 이벤트 데이터가 없습니다.")
        return None

    c1, c2, c3 = st.columns([2, 1.2, 1.2])

    saved_dates_key = f"{key_prefix}_dates_saved"
    saved_dates = st.session_state.get(saved_dates_key, (lo_d, hi_d))

    with c1:
        picked = st.date_input(
            "기간", value=saved_dates, min_value=lo_d, max_value=hi_d,
            key=f"{key_prefix}_dates", format="YYYY-MM-DD",
        )
        if isinstance(picked, (list, tuple)) and len(picked) == 2:
            s_d, e_d = picked
        else:
            s_d = e_d = picked[0] if isinstance(picked, (list, tuple)) else picked
        st.session_state[saved_dates_key] = (s_d, e_d)

    mode_opts = ["tgid (프로세스 인스턴스)", "path (프로그램)"]
    saved_key = f"{key_prefix}_mode_saved"
    saved = st.session_state.get(saved_key, mode_opts[0])

    with c2:
        mode_label = st.radio(
            "노드 병합 기준", mode_opts,
            index=mode_opts.index(saved) if saved in mode_opts else 0,
            key=f"{key_prefix}_mode", horizontal=False,
        )
        st.session_state[saved_key] = mode_label
        mode = db.MODE_PATH if mode_label.startswith("path") else db.MODE_TGID
        # 디버깅 코드 -> path 선택한 채로 다른 시나리오 클릭 시에 라디오 버튼과 불일치 발생 
        # st.caption(f"debug: label={mode_label!r} mode={mode!r} "
        #            f"state={st.session_state.get(f'{key_prefix}_mode')!r}")
        # st.caption(f"debug: prefix={key_prefix!r} label={mode_label!r} mode={mode!r} "
        #            f"state={st.session_state.get(f'{key_prefix}_mode')!r}")

    with c3:
        policy = st.selectbox(
            "미해석 노드", ["include", "collapse", "drop"],
            index=["include", "collapse", "drop"].index(DEFAULT_UNRESOLVED_POLICY),
            key=f"{key_prefix}_policy",
            help="MemoryObject 등 저장하지 않는 타입의 참조 처리 방식",
        )

    return mode, db.date_to_nanos(s_d), db.date_to_nanos(e_d, end_exclusive=True), policy


def render_graph_section(key_prefix, scenario_id=None, height=420,
                         show_filters=True, show_detail=True):
    """그래프 섹션 전체. 반환: build_graph 결과(AI 요약 등에 재사용)."""
    if show_filters:
        conf = render_graph_filters(key_prefix, scenario_id)
        if conf is None:
            return None
        mode, start_ns, end_ns, policy = conf
    else:
        lo, hi = db.get_time_range()
        mode, start_ns, end_ns = db.get_current_mode(), lo, (hi or 0) + 1
        policy = DEFAULT_UNRESOLVED_POLICY

    scenarios = (scenario_id,) if scenario_id else None

    # 모드 또는 시나리오 변경 감지
    ctx_state = f"{key_prefix}_last_ctx"
    ctx = (mode, scenario_id)
    if st.session_state.get(ctx_state) != ctx:
        st.session_state[ctx_state] = ctx
        st.session_state.pop(f"{key_prefix}_selected_node", None)

    graph = _load_graph(mode, start_ns, end_ns, scenarios, policy)

    s = graph["stats"]
    st.caption(f"노드 {s['node_count']} · 엣지 {s['edge_count']} · "
               f"이벤트 {s['weight_total']} · 병합기준 {mode}")

    # 조회 조건(시나리오 등)이 바뀌면 Cytoscape 인스턴스를 리마운트해서 레이아웃을 다시 돌림
    sig = f"{scenario_id}_{start_ns}_{end_ns}_{mode}_{policy}"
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