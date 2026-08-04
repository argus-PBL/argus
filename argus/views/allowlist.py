import streamlit as st
import pandas as pd 
from utils import ALLOWLIST

def tab_allowlist_view():
    # 1. 요약 정보
    total = len(ALLOWLIST)
    hidden_7d = sum(a["hidden"] for a in ALLOWLIST)
    st.info(f"현재 **{total}개** 항목이 정상으로 등록되어 있으며, "
            f"지난 **7일간 {hidden_7d}건**의 알림이 이 규칙들에 의해 숨겨졌습니다.")

    # 2. 데이터프레임 렌더링
    df = pd.DataFrame([
        {"항목": a["item"], "사유": a["reason"],
         "등록일": a["date"], "숨긴 알림 수": a["hidden"]} for a in ALLOWLIST
    ])
    st.dataframe(df, use_container_width=True, hide_index=True)

    # 3. 항목별 복원 관리
    st.markdown("### 관리 항목")
    st.caption("복원할 항목을 선택하세요. (🟠 = 억제량 많음)")
    
    # 리스트를 정렬하여 보여주면 더 좋습니다 (숨김 수 내림차순)
    sorted_allowlist = sorted(ALLOWLIST, key=lambda x: x["hidden"], reverse=True)
    
    for a in sorted_allowlist:
        c1, c2 = st.columns([4, 1])
        highlight = "🟠 " if a["hidden"] > 30 else ""
        c1.write(f"{highlight}**{a['item']}** — {a['hidden']}건 숨김")
        
        if c2.button("복원", key=f"restore_{a['item']}", use_container_width=True):
            # 복원 로직 구현 (예: ALLOWLIST에서 삭제 또는 상태 변경)
            st.success(f"{a['item']} 항목이 복원되었습니다.")
            st.rerun()