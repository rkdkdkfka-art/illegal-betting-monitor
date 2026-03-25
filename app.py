import streamlit as st
import google.generativeai as genai
import json
import os

# 2026년 불법스포츠도박 민간 모니터링단 지원용 - 개발자 이가람

# 1. 페이지 설정
st.set_page_config(
    page_title="실시간 AI 모니터링 대시보드",
    page_icon="🚨",
    layout="wide"
)

# 2. Gemini API 설정
try:
    API_KEY = st.secrets["GEMINI_API_KEY"]
    genai.configure(api_key=API_KEY)
except Exception as e:
    st.error(f"⚠️ API 키 설정 오류: {str(e)}")
    st.info("💡 '.streamlit/secrets.toml' 파일에 GEMINI_API_KEY = 'YOUR_KEY'가 있는지 확인하세요.")
    st.stop()

# 3. 모델 설정 (자동 탐색)
@st.cache_resource
def get_model():
    """사용 가능한 모델 중 가장 적합한 Flash 모델을 찾아 반환합니다."""
    try:
        available_models = [m.name for m in genai.list_models() if 'generateContent' in m.supported_generation_methods]
        # 1순위: 1.5-flash, 2순위: flash-latest, 3순위: flash가 들어간 아무 모델
        target_models = ['models/gemini-1.5-flash', 'models/gemini-1.5-flash-latest', 'models/gemini-pro']
        
        selected_model = None
        for tm in target_models:
            if tm in available_models:
                selected_model = tm
                break
        
        if not selected_model:
            # flash가 포함된 모델 중 첫 번째 선택
            flash_models = [m for m in available_models if 'flash' in m.lower()]
            selected_model = flash_models[0] if flash_models else available_models[0]
            
        return genai.GenerativeModel(selected_model), selected_model
    except Exception as e:
        st.error(f"모델 목록을 불러오는 중 오류 발생: {str(e)}")
        return None, None

model, model_name = get_model()
if model_name:
    st.sidebar.success(f"연결된 모델: {model_name}")
else:
    st.error("사용 가능한 Gemini 모델을 찾을 수 없습니다. API 키 권한을 확인하세요.")
    st.stop()

def analyze_with_gemini(input_text):
    """
    Gemini 1.5 Flash 모델을 사용하여 입력된 텍스트/URL의 불법스포츠도박 여부를 분석합니다.
    """
    prompt = f"""
    당신은 불법스포츠도박 사이트 및 홍보물을 모니터링하는 AI 시스템입니다.
    아래 주어진 입력 내용(텍스트 또는 URL)을 분석하고, 해당 내용이 불법스포츠도박과 관련되어 있는지 평가하세요.
    
    입력 내용:
    {input_text}
    
    반드시 아래의 JSON 형식으로만 응답을 반환하세요. 응답 코드 블록(```json) 외에 어떠한 설명도 추가하지 마세요.
    {{
        "위험_등급": "안전/주의/위험/매우위험 중 1개 선택",
        "불법_확률": 0~100 사이의 숫자 (%),
        "탐지_키워드": ["키워드1", "키워드2", "키워드3"],
        "근거_요약": "왜 이런 평가를 내렸는지 2~3줄로 요약된 내용"
    }}
    """
    try:
        response = model.generate_content(prompt)
        text_response = response.text.strip()
        
        # Markdown JSON 블록 제거 처리
        if text_response.startswith("```json"):
            text_response = text_response.replace("```json", "").replace("```", "").strip()
        elif text_response.startswith("```"):
            text_response = text_response.replace("```", "").strip()
            
        return json.loads(text_response)
    except Exception as e:
        return {"error": str(e)}

# 4. 대시보드 UI 구현
st.title("🚨 실시간 AI 불법스포츠도박 모니터링 대시보드")
st.markdown("---")

col1, col2 = st.columns([1, 1], gap="large")

with col1:
    st.subheader("모니터링 대상 입력")
    st.write("의심되는 사이트 주소(URL) 또는 홍보물 텍스트를 입력해주세요.")
    
    input_type = st.radio("입력 방식", ("텍스트", "URL"), horizontal=True)
    
    if input_type == "텍스트":
        user_input = st.text_area("텍스트 입력창", height=200, placeholder="불법 홍보 문자, 게시글 내용 등을 입력하세요.")
    else:
        user_input = st.text_input("URL 입력창", placeholder="예: https://suspicious-site.com")
        
    analyze_button = st.button("AI 분석 시작 🚀", type="primary", use_container_width=True)

with col2:
    st.subheader("분석 결과")
    
    if analyze_button:
        if not user_input.strip():
            st.warning("분석할 내용을 입력해주세요.")
        else:
            with st.spinner('Gemini 1.5 Flash가 실시간으로 분석 중입니다...'):
                result = analyze_with_gemini(user_input)
                
            if "error" in result:
                st.error(f"분석 중 오류가 발생했습니다.\n에러 내용: {result['error']}")
            else:
                # 결과 파싱
                risk_level = result.get("위험_등급", "알 수 없음")
                prob = result.get("불법_확률", 0)
                keywords = result.get("탐지_키워드", [])
                summary = result.get("근거_요약", "결과 요약 없음")
                
                # 색상/UI 동적 적용
                if risk_level in ["위험", "매우위험"]:
                    st.error(f"### ⚠️ 위험 등급: {risk_level}")
                elif risk_level == "주의":
                    st.warning(f"### 🟡 위험 등급: {risk_level}")
                else:
                    st.success(f"### ✅ 위험 등급: {risk_level}")
                
                # 측정 지표
                metric_col1, metric_col2 = st.columns(2)
                metric_col1.metric(label="불법 확률", value=f"{prob}%")
                
                st.markdown("#### 🔑 탐지 키워드")
                if keywords:
                    st.write(", ".join([f"`{kw}`" for kw in keywords]))
                else:
                    st.write("탐지된 핵심 키워드가 없습니다.")
                    
                st.markdown("#### 📝 근거 요약")
                st.info(summary)
    else:
        st.info("좌측 폼에 데이터를 입력하고 분석을 시작해주세요.")

# 하단 푸터
st.markdown("---")
st.markdown("<div style='text-align: center; color: gray;'>2026년 불법스포츠도박 민간 모니터링단 지원용 - 개발자 이가람</div>", unsafe_allow_html=True)
