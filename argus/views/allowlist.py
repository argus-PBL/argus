import streamlit as st
from utils import ALLOWLIST

def tab_allowlist_view():
    if "allowlist_data" not in st.session_state:
        st.session_state.allowlist_data = list(ALLOWLIST)

    total = len(st.session_state.allowlist_data)
    hidden_7d = sum(a.get("hidden", a.get("suppressed", 0)) for a in st.session_state.allowlist_data)

    # 1. 상단 통계 카드 (두 번째 이미지와 동일하게 푸른빛 테두리 및 세로 구분선 적용)
    st.markdown(f"""
        <div style="background-color: #0d1117; border: 1.5px solid #1f6feb; border-radius: 12px; padding: 20px 24px; margin-bottom: 20px; display: flex; align-items: center;">
            <div style="font-size: 38px; display: flex; align-items: center; justify-content: center; padding-right: 20px;">
                🛡️
            </div>
            <div style="border-left: 2px solid #21262d; height: 42px; margin-right: 24px;"></div>
            <div>
                <div style='color: #ffffff; font-size: 16px; font-weight: 600;'>
                    <span style='color: #58a6ff;'>{total} items</span> are currently marked as safe.
                </div>
                <div style='margin-top: 4px; color: #8b949e; font-size: 13px;'>
                    In the last 7 days, <span style='color: #58a6ff;'>{hidden_7d} alerts</span> were suppressed by these rules.
                </div>
            </div>
        </div>
    """, unsafe_allow_html=True)

    # 2. 테이블 헤더
    h1, h2, h3, h4, h5 = st.columns([2.5, 2.5, 1.5, 1.5, 1])
    h1.markdown("<span style='color: #8b949e; font-size: 13px;'>Item (Process / File Name)</span>", unsafe_allow_html=True)
    h2.markdown("<span style='color: #8b949e; font-size: 13px;'>Reason Marked Safe</span>", unsafe_allow_html=True)
    h3.markdown("<span style='color: #8b949e; font-size: 13px;'>Date Added ▾</span>", unsafe_allow_html=True)
    h4.markdown("<span style='color: #8b949e; font-size: 13px;'>Alerts Suppressed So Far</span>", unsafe_allow_html=True)
    h5.markdown("<span style='color: #8b949e; font-size: 13px;'>Actions</span>", unsafe_allow_html=True)
    
    st.markdown("<div style='height: 8px;'></div>", unsafe_allow_html=True)

    if not st.session_state.allowlist_data:
        st.info("No allowlist items found.")
        return

    # 3. 테이블 행 출력
    for index, a in enumerate(st.session_state.allowlist_data):
        suppressed = a.get("hidden", a.get("suppressed", 0))
        is_highlighted = suppressed > 20

        icon = "📄"
        if ".exe" in a.get('item', ''): icon = "🖥️"
        elif ".dll" in a.get('item', ''): icon = "⚙️"
        elif ".ps1" in a.get('item', ''): icon = "📜"

        item_name = a.get('item', '')
        reason = a.get('reason', '')
        date_added = a.get('date', '2026-01-01')

        st.markdown(f"""
            <div style="background-color: #0d1117; border: 1px solid #21262d; border-radius: 8px; padding: 6px 12px; margin-bottom: 8px;">
        """, unsafe_allow_html=True)

        c1, c2, c3, c4, c5 = st.columns([2.5, 2.5, 1.5, 1.5, 1])
        
        c1.markdown(f"<div style='padding-top: 6px;'>{icon} &nbsp;<b>{item_name}</b></div>", unsafe_allow_html=True)
        c2.markdown(f"<div style='padding-top: 8px; color: #c9d1d9; font-size: 13px;'>{reason}</div>", unsafe_allow_html=True)
        c3.markdown(f"<div style='padding-top: 8px; color: #8b949e; font-size: 13px;'>{date_added}</div>", unsafe_allow_html=True)
        
        if is_highlighted:
            c4.markdown(f"<div style='padding-top: 8px; color: #f0883e; font-weight: 700; font-size: 15px;'>{suppressed}</div>", unsafe_allow_html=True)
        else:
            c4.markdown(f"<div style='padding-top: 8px; color: #c9d1d9; font-weight: 500; font-size: 14px;'>{suppressed}</div>", unsafe_allow_html=True)
        
        with c5:
            btn_type = "primary" if is_highlighted else "secondary"
            if st.button("Restore", key=f"restore_clean_btn_{index}_{item_name}", use_container_width=True, type=btn_type):
                st.session_state.allowlist_data = [item for item in st.session_state.allowlist_data if item.get("item") != item_name]
                st.toast(f"Restored: {item_name}")
                st.rerun()

        st.markdown("</div>", unsafe_allow_html=True)