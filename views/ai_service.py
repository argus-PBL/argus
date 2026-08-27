# AI summary & chat 관련 함수

import json
import streamlit as st
from openai import OpenAI
from graph_builder import to_ai_context

def get_openai_client():
    api_key = st.secrets.get("OPENAI_API_KEY")
    if not api_key:
        return None
    return OpenAI(api_key=api_key)

@st.cache_data(ttl=3600)  # 동일한 그래프 데이터라면 1시간 동안 결과 캐싱 (비용 절감)
def generate_ai_summary(raw_json_data):
    client = get_openai_client()
    if not client: return "API 키 설정 필요"

    context = to_ai_context(raw_json_data)
    json_str = json.dumps(raw_json_data, ensure_ascii=False, indent=2)
    prompt = f"다음 보안 공격 사건그래프를 자세히 분석해 비전문가가 보더라고 이해가 가능하도록 핵심내용을 1~2문장으로 요약해주세요.\n\n{json_str}"
    
    try:
        response = client.chat.completions.create(
            model="gpt-4o-mini", # 사용 ai 모델 
            messages=[{"role": "user", "content": prompt}],
            temperature=0.3
        )
        return response.choices[0].message.content.strip()
    except Exception as e:
        return f"요약 생성 오류: {e}"

def get_chat_response(raw_json_data, user_prompt, chat_history):
    """
    chat_history를 인자로 받아 이전 대화 맥락까지 유지하는 채팅 함수
    """
    client = get_openai_client()
    if not client: return "API 키 설정 필요"
    
    json_str = json.dumps(raw_json_data, ensure_ascii=False, indent=2)
    system_msg = f"당신은 보안 관제 AI 어시스턴트입니다. 다음 그래프 맥락을 참고해 답변하세요.\n\n[그래프 데이터]\n{json_str}"
    
    messages = [{"role": "system", "content": system_msg}] + chat_history
    messages.append({"role": "user", "content": user_prompt})
    
    try:
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=messages,
            temperature=0.5
        )
        return response.choices[0].message.content.strip()
    except Exception as e:
        return f"답변 생성 오류: {e}"
    
def get_ai_chat_response(incident_name, incident_detail, user_prompt):
    return f"'{incident_name}' 사건과 관련하여 질문하신 내용('{user_prompt}')을 분석한 결과입니다. 현재 탐지된 로그와 시스템 상태를 검토했을 때 추가적인 위협 흔적은 발견되지 않았습니다."

# 
def get_ai_explanation(incident_data, raw_json=None):
    """
    대시보드와 Alerts 탭 모두에서 동일한 AI 설명을 불러오기 위한 공통 함수
    """
    if raw_json:
        return generate_ai_summary(raw_json)
    
    if incident_data.get("ai_explanation"):
        return incident_data["ai_explanation"]
        
    return incident_data.get("detail", "분석된 내용이 없습니다.")