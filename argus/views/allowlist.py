import streamlit as st
from utils import ALLOWLIST

def tab_allowlist_view():
    if "allowlist_data" not in st.session_state:
        st.session_state.allowlist_data = list(ALLOWLIST)

    total = len(st.session_state.allowlist_data)
    hidden_7d = sum(a.get("hidden", a.get("suppressed", 0)) for a in st.session_state.allowlist_data)

    # 1. 상단 통계 카드 (하단 여백을 살짝 더 확보)
    st.markdown(f"""
        <div style="background-color: #0d1117; border: 1.5px solid #1f6feb; border-radius: 10px; padding: 16px 20px; display: flex; align-items: center; margin-bottom: 32px;">
            <div style="font-size: 32px; margin-right: 16px;">🛡️</div>
            <div style="border-left: 2px solid #21262d; height: 36px; margin-right: 16px;"></div>
            <div>
                <div style='color: #ffffff; font-size: 15px; font-weight: 600;'>
                    <span style='color: #58a6ff;'>{total} items</span> are currently marked as safe.
                </div>
                <div style='margin-top: 2px; color: #8b949e; font-size: 12px;'>
                    In the last 7 days, <span style='color: #58a6ff;'>{hidden_7d} alerts</span> were suppressed by these rules.
                </div>
            </div>
        </div>
    """, unsafe_allow_html=True)

    # 테이블 섹션 타이틀 (선택 사항이나 원하시는 경우 추가 가능)
    st.markdown("<h3 style='color: #ffffff; font-size: 18px; margin-bottom: 4px;'>📋 Active Allowlist Rules</h3>", unsafe_allow_html=True)
    st.markdown("<p style='color: #8b949e; font-size: 13px; margin-bottom: 20px;'>Manage exceptions, check suppressed alert counts, and restore rules if necessary.</p>", unsafe_allow_html=True)

    if not st.session_state.allowlist_data:
        st.info("No allowlist items found.")
        return

    # 2. 테이블 헤더 (상단에 약간의 여백 공간 부여)
    st.markdown("<div style='height: 8px;'></div>", unsafe_allow_html=True)
    
    h1, h2, h3, h4, h5 = st.columns([2.5, 2.5, 1.5, 1.5, 1])
    with h1: st.markdown("<span style='color: #8b949e; font-size: 13px; font-weight: 600;'>Item (Process / File Name)</span>", unsafe_allow_html=True)
    with h2: st.markdown("<span style='color: #8b949e; font-size: 13px; font-weight: 600;'>Reason Marked Safe</span>", unsafe_allow_html=True)
    with h3: st.markdown("<span style='color: #8b949e; font-size: 13px; font-weight: 600;'>Date Added ▾</span>", unsafe_allow_html=True)
    with h4: st.markdown("<span style='color: #8b949e; font-size: 13px; font-weight: 600;'>Alerts Suppressed</span>", unsafe_allow_html=True)
    with h5: st.markdown("<span style='color: #8b949e; font-size: 13px; font-weight: 600;'>Actions</span>", unsafe_allow_html=True)

    # 헤더와 첫 번째 행 사이의 간격 및 구분선
    st.markdown("<hr style='margin: 12px 0; border: none; border-top: 1px solid #30363d;'>", unsafe_allow_html=True)

    # 3. 데이터 행 출력
    for index, a in enumerate(st.session_state.allowlist_data):
        suppressed = a.get("hidden", a.get("suppressed", 0))
        is_highlighted = suppressed > 20

        icon = "📄"
        item_name = a.get('item', '')
        if ".exe" in item_name: icon = "🖥️"
        elif ".dll" in item_name: icon = "⚙️"
        elif ".ps1" in item_name: icon = "📜"

        reason = a.get('reason', '')
        date_added = a.get('date', '2026-01-01')

        c1, c2, c3, c4, c5 = st.columns([2.5, 2.5, 1.5, 1.5, 1])
        
        with c1:
            st.markdown(f"<div style='padding-top: 10px; color: #ffffff;'>{icon} &nbsp;<b>{item_name}</b></div>", unsafe_allow_html=True)
        with c2:
            st.markdown(f"<div style='padding-top: 10px; color: #c9d1d9; font-size: 13px;'>{reason}</div>", unsafe_allow_html=True)
        with c3:
            st.markdown(f"<div style='padding-top: 10px; color: #8b949e; font-size: 13px;'>{date_added}</div>", unsafe_allow_html=True)
        with c4:
            color_val = "#f0883e" if is_highlighted else "#c9d1d9"
            font_weight = "700" if is_highlighted else "500"
            st.markdown(f"<div style='padding-top: 10px; color: {color_val}; font-weight: {font_weight}; font-size: 14px;'>{suppressed}</div>", unsafe_allow_html=True)
        with c5:
            btn_type = "primary" if is_highlighted else "secondary"
            if st.button("Restore", key=f"restore_spaced_line_{index}_{item_name}", use_container_width=True, type=btn_type):
                st.session_state.allowlist_data = [item for item in st.session_state.allowlist_data if item.get("item") != item_name]
                st.toast(f"Restored: {item_name}")
                st.rerun()

        # 각 행 사이의 간격과 부드러운 구분선
        st.markdown("<hr style='margin: 12px 0; border: none; border-top: 1px solid #21262d;'>", unsafe_allow_html=True)