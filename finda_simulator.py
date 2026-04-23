import random
import re
import time
from io import BytesIO
from typing import Dict, List, Tuple
from urllib.parse import quote

import pandas as pd
import requests
import streamlit as st
from PIL import Image
import base64 

# -----------------------------
# 이미지 URL → 화면용 변환 함수
# -----------------------------
def image_url_to_base64(url: str) -> str:
    response = requests.get(url, timeout=15)
    response.raise_for_status()
    encoded = base64.b64encode(response.content).decode("utf-8")
    return f"data:image/png;base64,{encoded}"

# ============================================
# 핀다 상담 시뮬레이터
# 실행: streamlit run finda_simulator.py
# ============================================

st.set_page_config(
    page_title="핀다 상담 시뮬레이터",
    page_icon="🕹️",
    layout="wide",
)

# -----------------------------
# 기본 설정
# -----------------------------
MAIN_IMAGE_URL = "https://drive.google.com/uc?export=view&id=1x4I5hEH_ttGTwCPgawiBdBS32nSGtD14"
COMPLAINT_IMAGE_URL = "https://drive.google.com/uc?export=view&id=15k7AyjZEmSfoSn2KHFtNVk30J9kGwT6O"
REALMODE_CUSTOMER_IMAGE_URL = "https://drive.google.com/uc?export=view&id=10bRm-KC8zEW0-BgWLqTC5YGJaHnkXIlH"
COMPLAINT_COUNTDOWN_IMAGE_URL = "https://drive.google.com/uc?export=view&id=1c2FmnESibWfMluckFiP13mStcVFPbSNx"
SPREADSHEET_ID = "1Oj6scKojcln3qE017LKlM2HZ4nEONwxY_ik2LxqY5g4"

SHEET_MAIN = "랜덤모드 및 실전모드"
SHEET_COMPLAINT = "민원시나리오"
SHEET_TEMPLATE = "템플릿마스터"

# 1번 시트 컬럼
COL_QUESTION = "고객문의"
COL_KEYWORD = "키워드"
COL_TYPE = "문의유형"
COL_SUMMARY = "상황요약"
COL_PRIMARY_TEMPLATE = "사용 템플릿"
COL_EXTRA_TEMPLATE = "추가 템플릿"
COL_LEVEL = "난이도"

# 2번 시트 컬럼
COL_SCENARIO_ID = "시나리오ID"
COL_COMPLAINT_TYPE = "민원유형"
COL_COMPLAINT_LEVEL = "난이도"
COL_T1_CUSTOMER = "1턴 고객멘트"
COL_T1_REQUIRED = "1턴 필수템플릿"
COL_T1_OPTIONAL = "1턴 추가템플릿"
COL_T1_GOAL = "1턴 핵심목표"
COL_T2_CUSTOMER = "2턴 고객멘트"
COL_T2_GOAL = "2턴 핵심목표"
COL_T3_CUSTOMER = "3턴 고객멘트"
COL_T3_GOAL = "3턴 핵심목표"
COL_END_GOAL = "종결목표"

# 3번 시트 컬럼
COL_TEMPLATE_NAME = "템플릿명"
COL_TEMPLATE_BODY = "내용"

MODE_FILTERS = {
    "랜덤모드": None,
    "실전모드": {COL_LEVEL: ["중", "상"]},
}

COMPLAINT_RESULT_MESSAGE = {
    "low": "민원고객을 상대하기 어려우시죠? 적절한 공감과 단호함이 어렵겠지만 조금 더 노력해봐요!",
    "mid": "침착하게 잘 응대하셨네요. 다만 공감 표현을 더 해주시면 좋을 것 같아요!",
    "high": "고생하셨습니다! CX 전문가로 인정합니다!!",
}

GOAL_HINTS = {
    "공감": ["죄송", "불편", "답답", "이해", "불편하셨"],
    "설명": ["핀다", "금융사", "심사", "조회", "기준", "확인"],
    "안내": ["문의", "안내", "확인", "진행", "경로", "설정"],
    "진정": ["차분", "도와", "확인해", "불편", "양해"],
    "종결": ["추가 문의", "언제든", "도와드리", "안내드리", "부탁드립니다"],
    "권한": ["권한", "직접", "어렵", "불가", "가능 범위"],
}

GOAL_EXAMPLE_MAP = {
    "공감+설명": "불편하셨을 것 같습니다. 말씀 주신 내용은 충분히 답답하게 느껴지실 수 있어요. 다만 해당 부분은 핀다에서 바로 확정하는 영역이 아니라 금융사 심사 기준에 따라 달라질 수 있는 점 안내드립니다.",
    "권한 설명+해지 경로 안내": "광고나 알림으로 피로하셨을 것 같아요. 현재 제가 바로 중단을 확정드리긴 어렵지만 수신 설정 또는 해지 경로를 통해 조정하실 수 있도록 안내드리겠습니다.",
    "위협성 표현 진정 및 공식 문의 경로 안내": "불편이 크셨던 점은 이해하지만, 정확한 확인과 처리를 위해서는 공식 문의 경로로 접수해주셔야 합니다. 확인 가능한 범위에서 최대한 차분히 도와드릴게요.",
    "반복 인증 실패 공감 및 기본 안내": "여러 번 인증을 시도하셨는데도 진행되지 않아 많이 답답하셨을 것 같습니다. 우선 기본 확인 사항을 먼저 점검해보고, 해당하지 않는다면 추가 확인 절차로 도와드릴게요.",
    "핀다에서 직접 취소 불가한 이유 설명": "불편하셨을 것 같습니다. 다만 핀다는 대출을 직접 취소하거나 철회하는 주체가 아니라 연결 서비스를 제공하고 있어, 실제 취소 처리는 금융사 확인이 필요합니다.",
    "기본": "불편하셨을 것 같습니다. 말씀 주신 내용을 기준으로 확인 가능한 범위를 안내드리고, 필요한 다음 행동도 함께 도와드리겠습니다.",
}


# -----------------------------
# 스타일
# -----------------------------
CUSTOM_CSS = """
<style>
html, body, [class*="css"]  {
    font-size: 15px;
}
.main-title {
    text-align: center;
    font-size: 2rem;
    font-weight: 800;
    margin-bottom: 0.35rem;
}
.sub-title {
    text-align: center;
    color: #666;
    margin-bottom: 1rem;
    font-size: 0.95rem;
}
.mode-box {
    border: 1px solid #ececec;
    border-radius: 18px;
    padding: 1rem;
    text-align: center;
    background: #fafafa;
    min-height: 150px;
}
.customer-box {
    background: #fff9e8;
    border: 1px solid #f2df9d;
    border-radius: 18px;
    padding: 16px;
    margin-top: 10px;
    box-shadow: 0 2px 8px rgba(0,0,0,0.04);
}
.customer-tag {
    font-size: 0.88rem;
    font-weight: 700;
    color: #8b5e00;
    margin-bottom: 8px;
}
.customer-text {
    font-size: 1.1rem;
    font-weight: 700;
    line-height: 1.5;
}
.info-card {
    border: 1px solid #efefef;
    border-radius: 16px;
    padding: 14px;
    background: #ffffff;
    margin-bottom: 10px;
}
.score-good {color: #0f9d58; font-weight: 800;}
.score-mid {color: #f4b400; font-weight: 800;}
.score-low {color: #db4437; font-weight: 800;}
.block-label {
    font-size: 0.88rem;
    color: #666;
    margin-bottom: 6px;
}
.hero-wrap {
    max-width: 980px;
    margin: 0 auto;
}
.hero-button-wrap {
    display: flex;
    justify-content: center;
    margin-top: 1.25rem;
}
.hero-button-inner {
    width: 50%;
    min-width: 260px;
    max-width: 420px;
}
.hero-caption {
    text-align: center;
    font-size: 0.95rem;
    color: #777;
    margin-top: 12px;
}
.template-grid-title {
    font-size: 1.6rem;
    font-weight: 800;
    margin-bottom: 0.8rem;
}
.template-card {
    border: none;
    border-radius: 12px;
    padding: 10px 12px;
    background: #fff;
    height: 100%;
}
.template-card.selected {
    box-shadow: 0 0 0 2px rgba(33,196,93,0.15);
    background: #f7fff9;
}
.template-header {
    display: flex;
    align-items: center;
    gap: 8px;
    font-size: 0.9rem;
    font-weight: 700;
    margin-bottom: 6px;
}
.template-name {
    font-size: 0.92rem;
    font-weight: 800;
    word-break: break-all;
}
.template-body {
    font-size: 0.82rem;
    color: #555;
    line-height: 1.45;
    margin-top: 8px;
    max-height: 130px;
    overflow-y: auto;
    border-top: 1px solid #f0f0f0;
    padding-top: 8px;
}
.template-content-summary {
    font-size: 0.8rem;
    color: #777;
    margin-top: 6px;
}
.complaint-scene {
    position: relative;
    width: 100%;
    aspect-ratio: 16 / 10;
    background-size: cover;
    background-position: center;
    border-radius: 18px;
    overflow: hidden;
    border: 1px solid #ddd;
}
.complaint-bubble {
    position: absolute;
    left: 9%;
    right: 13%;
    bottom: 8%;
    min-height: 16%;
    padding: 14px 18px;
    font-size: 1rem;
    font-weight: 700;
    line-height: 1.45;
    color: #334155;
    display: flex;
    align-items: center;
}
.complaint-turn-badge {
    display: inline-block;
    padding: 0.25rem 0.6rem;
    border-radius: 999px;
    background: #eef2ff;
    color: #3949ab;
    font-size: 0.82rem;
    font-weight: 700;
    margin-bottom: 10px;
}
.complaint-scene img {
    width: 100%;
    display: block;
}
.customer-scene {
    position: relative;
    width: 100%;
    aspect-ratio: 3 / 2;
    background-size: cover;
    background-position: center;
    background-repeat: no-repeat;
    border-radius: 16px;
    overflow: hidden;
    border: 1px solid #d8d8d8;
    margin-bottom: 12px;
}
.customer-scene-textbox {
    position: absolute;
    left: 1.5%;
    right: 1.5%;
    bottom: 1.5%;
    height: 28%;
    padding: 18px 22px;
    color: #ffffff;
    font-size: 1.05rem;
    font-weight: 700;
    line-height: 1.45;
    display: flex;
    align-items: flex-start;
    justify-content: flex-start;
    text-shadow: 1px 1px 0 rgba(0,0,0,0.45);
    box-sizing: border-box;
    white-space: pre-wrap;
}
.customer-scene-label {
    position: absolute;
    left: 2.5%;
    top: 3%;
    background: rgba(255,255,255,0.88);
    color: #333;
    font-size: 0.82rem;
    font-weight: 700;
    padding: 4px 10px;
    border-radius: 999px;
}
/* 메인 시작 버튼 파란색 */
div[data-testid="stButton"] button[kind="primary"] {
    border-radius: 14px;
    background-color: #2563eb !important;
    border: 1px solid #2563eb !important;
    color: white !important;
    font-weight: 500;
    min-height: 3.2rem;
}
div[data-testid="stButton"] button[kind="primary"]:hover {
    background-color: #1d4ed8 !important;
    border-color: #1d4ed8 !important;
    color: white !important;
}
</style>
"""
st.markdown(CUSTOM_CSS, unsafe_allow_html=True)


# -----------------------------
# 세션 상태
# -----------------------------
DEFAULT_SESSION = {
    "stage": "home",  # home -> mode -> countdown -> simulation/result or complaint/result
    "selected_mode": None,
    "main_df": None,
    "complaint_df": None,
    "template_df": None,
    "template_map": {},
    "current_case": None,
    "current_scenario": None,
    "selected_templates": [],
    "template_signature": "",
    "answer_body": "",
    "current_option_templates": [],
    "current_case_id": "",
    "random_score": None,
    "random_feedback": None,
    "complaint_turn1_option_templates": [],
    "complaint_turn1_template_signature": "",
    "complaint_turn": 1,
    "complaint_turn1_selected": [],
    "complaint_turn1_answer": "",
    "complaint_turn2_answer": "",
    "complaint_turn3_answer": "",
    "complaint_score": None,
    "complaint_feedback": None,
}

for key, value in DEFAULT_SESSION.items():
    if key not in st.session_state:
        st.session_state[key] = value


# -----------------------------
# 기본 유틸
# -----------------------------
def build_sheet_csv_url(sheet_name: str) -> str:
    return f"https://docs.google.com/spreadsheets/d/{SPREADSHEET_ID}/gviz/tq?tqx=out:csv&sheet={quote(sheet_name)}"


def load_image(url_or_path: str):
    if not url_or_path:
        return None
    try:
        if url_or_path.startswith("http://") or url_or_path.startswith("https://"):
            response = requests.get(url_or_path, timeout=10)
            response.raise_for_status()
            return Image.open(BytesIO(response.content))
        return Image.open(url_or_path)
    except Exception:
        return None


def safe_fillna(df: pd.DataFrame) -> pd.DataFrame:
    return df.fillna("")


def normalize_template_cell(value: str) -> List[str]:
    text = str(value or "").strip()
    if not text:
        return []
    parts = re.split(r"[\n,]+", text)
    return [p.strip() for p in parts if p.strip()]


def join_template_contents(template_names: List[str], template_map: Dict[str, str]) -> str:
    bodies = []
    for name in template_names:
        body = template_map.get(name, "")
        if body.strip():
            bodies.append(body.strip())
    return "\n\n".join(bodies)


def pick_distractors(case_row: pd.Series, main_df: pd.DataFrame, correct_templates: List[str], total_options: int = 4) -> List[str]:
    pool = []
    same_type_df = main_df[main_df[COL_TYPE] == case_row.get(COL_TYPE, "")]
    for _, row in same_type_df.iterrows():
        for t in normalize_template_cell(row.get(COL_PRIMARY_TEMPLATE, "")) + normalize_template_cell(row.get(COL_EXTRA_TEMPLATE, "")):
            if t not in correct_templates and t not in pool:
                pool.append(t)

    if len(pool) < (total_options - len(correct_templates)):
        for _, row in main_df.iterrows():
            for t in normalize_template_cell(row.get(COL_PRIMARY_TEMPLATE, "")) + normalize_template_cell(row.get(COL_EXTRA_TEMPLATE, "")):
                if t not in correct_templates and t not in pool:
                    pool.append(t)

    random.shuffle(pool)
    selected = correct_templates[:]
    need = max(0, total_options - len(selected))
    selected += pool[:need]
    selected = list(dict.fromkeys(selected))
    random.shuffle(selected)
    return selected[:total_options]


def sync_selected_templates_to_answer():
    current_selected = st.session_state.selected_templates
    signature = "||".join(sorted(current_selected))
    generated = join_template_contents(current_selected, st.session_state.template_map)

    if signature == st.session_state.template_signature:
        return

    old_selected = st.session_state.template_signature.split("||") if st.session_state.template_signature else []
    old_generated = join_template_contents(old_selected, st.session_state.template_map)
    current_body = st.session_state.answer_body or ""

    if not current_body.strip():
        st.session_state.answer_body = generated
    elif old_generated and current_body.startswith(old_generated):
        suffix = current_body[len(old_generated):].lstrip("\n")
        st.session_state.answer_body = generated + ("\n\n" + suffix if suffix else "")
    elif current_body == old_generated:
        st.session_state.answer_body = generated
    else:
        st.session_state.answer_body = generated + ("\n\n" + current_body if current_body.strip() else "")

    st.session_state.template_signature = signature


def sync_complaint_turn1_answer(selected: List[str]):
    signature = "||".join(sorted(selected))
    generated = join_template_contents(selected, st.session_state.template_map)

    old_signature = st.session_state.complaint_turn1_template_signature
    old_selected = old_signature.split("||") if old_signature else []
    old_generated = join_template_contents(old_selected, st.session_state.template_map)

    current_body = st.session_state.complaint_turn1_answer or ""

    if signature == old_signature:
        return

    if not current_body.strip():
        st.session_state.complaint_turn1_answer = generated
    elif old_generated and current_body.startswith(old_generated):
        suffix = current_body[len(old_generated):].lstrip("\n")
        st.session_state.complaint_turn1_answer = generated + ("\n\n" + suffix if suffix else "")
    elif current_body == old_generated:
        st.session_state.complaint_turn1_answer = generated
    else:
        st.session_state.complaint_turn1_answer = generated + ("\n\n" + current_body if current_body.strip() else "")

    st.session_state.complaint_turn1_template_signature = signature
    st.session_state.complaint_turn1_text = st.session_state.complaint_turn1_answer


def on_template_change():
    selected = []
    for tpl in st.session_state.current_option_templates:
        if st.session_state.get(f"normal_tpl_{tpl}", False):
            selected.append(tpl)
    st.session_state.selected_templates = selected
    sync_selected_templates_to_answer()


def score_template_selection(selected: List[str], required: List[str], optional: List[str]) -> Tuple[int, List[str]]:
    selected_set = set(selected)
    required_set = set(required)
    optional_set = set(optional)
    valid_set = required_set.union(optional_set)

    score = 100
    feedback = []

    if not required_set.issubset(selected_set):
        score -= 50
        feedback.append("필수 템플릿이 빠졌어요.")

    if required_set.issubset(selected_set) and optional_set and not optional_set.issubset(selected_set):
        score -= 10
        feedback.append("추가 템플릿까지 함께 사용하면 더 좋아요.")

    unrelated = [s for s in selected_set if s not in valid_set]
    if unrelated:
        score -= 40 * len(unrelated)
        feedback.append("연관 없는 템플릿이 선택되었어요.")

    return max(0, score), feedback


def evaluate_goal_text(answer: str, goal_text: str) -> Tuple[int, List[str]]:
    answer = str(answer or "").strip()
    goal_text = str(goal_text or "").strip()
    if not answer:
        return 0, ["답변이 비어 있어요."]

    goal_parts = [g.strip() for g in re.split(r"[+,/]|및", goal_text) if g.strip()]
    score = 0
    feedback = []

    for part in goal_parts:
        matched = False
        for goal_key, hints in GOAL_HINTS.items():
            if goal_key in part:
                if any(h in answer for h in hints):
                    score += 20
                    matched = True
                else:
                    feedback.append(f"{part} 요소가 조금 부족해요.")
                break
        if not matched and part not in [f.split(" 요소가 조금 부족해요.")[0] for f in feedback]:
            if len(answer) >= 20:
                score += 10

    # 공감 가산
    if any(token in answer for token in ["죄송", "불편", "이해", "답답", "양해"]):
        score += 15
    else:
        feedback.append("공감 표현이 부족해요.")

    # 태도 감점
    if any(bad in answer for bad in ["몰라요", "안돼요", "그냥", "알아서", "못해요"]):
        score -= 20
        feedback.append("다소 차갑게 느껴질 수 있는 표현이 있어요.")

    # 길이 가산
    if len(answer) >= 30:
        score += 10

    return max(0, min(100, score)), feedback


def get_goal_example(goal_text: str) -> str:
    goal_text = str(goal_text or "").strip()
    if goal_text in GOAL_EXAMPLE_MAP:
        return GOAL_EXAMPLE_MAP[goal_text]

    if "공감" in goal_text and "설명" in goal_text:
        return GOAL_EXAMPLE_MAP["공감+설명"]
    if "권한" in goal_text and "안내" in goal_text:
        return GOAL_EXAMPLE_MAP["권한 설명+해지 경로 안내"]
    if "위협" in goal_text or "공식 문의" in goal_text:
        return GOAL_EXAMPLE_MAP["위협성 표현 진정 및 공식 문의 경로 안내"]
    if "인증" in goal_text:
        return GOAL_EXAMPLE_MAP["반복 인증 실패 공감 및 기본 안내"]
    if "직접 취소 불가" in goal_text or "취소" in goal_text:
        return GOAL_EXAMPLE_MAP["핀다에서 직접 취소 불가한 이유 설명"]
    return GOAL_EXAMPLE_MAP["기본"]


def complaint_result_message(score: int) -> str:
    if score < 70:
        return COMPLAINT_RESULT_MESSAGE["low"]
    if score < 90:
        return COMPLAINT_RESULT_MESSAGE["mid"]
    return COMPLAINT_RESULT_MESSAGE["high"]

def render_complaint_scene(customer_text: str, turn_number: int):
    safe_text = str(customer_text or "").replace("\n", "<br>")
    image_src = image_url_to_base64(COMPLAINT_IMAGE_URL)

    html = f'''
    <div class="complaint-turn-badge">민원모드 · {turn_number}턴</div>
    <div class="complaint-scene">
        <img src="{image_src}" />
        <div class="complaint-bubble">{safe_text}</div>
    </div>
    '''
    st.markdown(html, unsafe_allow_html=True)


# -----------------------------
# 데이터 로드
# -----------------------------
@st.cache_data(show_spinner=False)
def load_csv_sheet(sheet_name: str) -> pd.DataFrame:
    url = build_sheet_csv_url(sheet_name)
    df = pd.read_csv(url)
    df.columns = [str(c).strip() for c in df.columns]
    return safe_fillna(df)


def ensure_data_loaded() -> bool:
    try:
        if st.session_state.main_df is None:
            st.session_state.main_df = load_csv_sheet(SHEET_MAIN)
        if st.session_state.complaint_df is None:
            st.session_state.complaint_df = load_csv_sheet(SHEET_COMPLAINT)
        if st.session_state.template_df is None:
            st.session_state.template_df = load_csv_sheet(SHEET_TEMPLATE)
            template_map = {}
            for _, row in st.session_state.template_df.iterrows():
                name = str(row.get(COL_TEMPLATE_NAME, "")).strip()
                body = str(row.get(COL_TEMPLATE_BODY, "")).strip()
                if name:
                    template_map[name] = body
            st.session_state.template_map = template_map
        return True
    except Exception as e:
        st.error(f"구글시트 데이터를 불러오지 못했습니다.\n\n{e}")
        st.info(
            "1) 시트를 전체 공개(보기 가능)로 설정했는지\n"
            "2) 시트 이름이 코드와 같은지\n"
            "3) 템플릿명 컬럼과 내용 컬럼이 정확한지 확인해주세요."
        )
        return False


# -----------------------------
# 상태 초기화
# -----------------------------
def reset_common_result_state():
    st.session_state.random_score = None
    st.session_state.random_feedback = None
    st.session_state.complaint_score = None
    st.session_state.complaint_feedback = None


def reset_random_mode_state():
    st.session_state.current_case = None
    st.session_state.current_option_templates = []
    st.session_state.selected_templates = []
    st.session_state.template_signature = ""
    st.session_state.answer_body = ""
    st.session_state.random_score = None
    st.session_state.random_feedback = None
    st.session_state.current_case_id = ""


def reset_complaint_state():
    st.session_state.current_scenario = None
    st.session_state.complaint_turn = 1
    st.session_state.complaint_turn1_selected = []
    st.session_state.complaint_turn1_answer = ""
    st.session_state.complaint_turn1_option_templates = []
    st.session_state.complaint_turn1_template_signature = ""
    st.session_state.complaint_turn2_answer = ""
    st.session_state.complaint_turn3_answer = ""
    st.session_state.complaint_score = None
    st.session_state.complaint_feedback = None


# -----------------------------
# 문제 선택
# -----------------------------
def apply_mode_filter(df: pd.DataFrame, mode: str) -> pd.DataFrame:
    rule = MODE_FILTERS.get(mode)
    if rule is None:
        return df.copy()

    filtered = df.copy()

    if COL_LEVEL in rule:
        filtered = filtered[filtered[COL_LEVEL].isin(rule[COL_LEVEL])]

    return filtered if not filtered.empty else df.copy()


def pick_random_case(mode: str) -> pd.Series:
    df = apply_mode_filter(st.session_state.main_df, mode)
    return df.sample(1).iloc[0]


def set_current_case_with_options(mode: str):
    case = pick_random_case(mode)
    st.session_state.current_case = case

    # 문제 식별용
    case_id = str(case.get(COL_QUESTION, "")).strip()
    st.session_state.current_case_id = case_id

    required = normalize_template_cell(case.get(COL_PRIMARY_TEMPLATE, ""))
    optional = normalize_template_cell(case.get(COL_EXTRA_TEMPLATE, ""))
    correct_templates = list(dict.fromkeys(required + optional))

    st.session_state.current_option_templates = pick_distractors(
        case,
        st.session_state.main_df,
        correct_templates,
        total_options=4,
    )


def pick_random_scenario() -> pd.Series:
    return st.session_state.complaint_df.sample(1).iloc[0]


# -----------------------------
# 채점
# -----------------------------
def evaluate_random_or_real(case: pd.Series) -> Tuple[int, List[str], str, List[str], List[str]]:
    required = normalize_template_cell(case.get(COL_PRIMARY_TEMPLATE, ""))
    optional = normalize_template_cell(case.get(COL_EXTRA_TEMPLATE, ""))
    correct_templates = list(dict.fromkeys(required + optional))

    selected = st.session_state.selected_templates[:]
    selected_set = set(selected)
    correct_set = set(correct_templates)

    answer = (st.session_state.answer_body or "").strip()
    generated_from_templates = join_template_contents(selected, st.session_state.template_map).strip()

    # 템플릿 자동 삽입 외에 상담원이 직접 보완 입력했는지 확인
    extra_written = False
    if answer:
        if generated_from_templates:
            extra_part = answer.replace(generated_from_templates, "", 1).strip()
            extra_written = bool(extra_part)
        else:
            extra_written = True

    matched_count = len(selected_set & correct_set)
    wrong_count = len(selected_set - correct_set)
    total_correct = len(correct_templates)

    # 피드백 중심 점수
    if matched_count == total_correct and wrong_count == 0:
        score = 100
        feedback = ["너무 잘하시는데요!"]
    elif matched_count >= 1:
        score = 70
        feedback = ["추가적인 안내가 필요할 수 있으니 꼼꼼히 확인해주세요!"]
    else:
        score = 40
        feedback = ["다른 문제를 풀며 감을 익혀볼까요?"]

    if extra_written:
        feedback.append("템플릿만 활용하지 않고, 내용을 보완해주신 덕분에 고객이 더 잘 이해할 것 같네요!")

    model_answer = join_template_contents(correct_templates, st.session_state.template_map)
    return score, feedback, model_answer, required, optional


def evaluate_complaint_scenario(scenario: pd.Series) -> Tuple[int, List[str], Dict[str, str], Dict[str, List[str]]]:
    feedback = []

    # 1턴: 템플릿 선택 + 초안
    turn1_required = normalize_template_cell(scenario.get(COL_T1_REQUIRED, ""))
    turn1_optional = normalize_template_cell(scenario.get(COL_T1_OPTIONAL, ""))
    turn1_score, turn1_feedback = score_template_selection(
        st.session_state.complaint_turn1_selected,
        turn1_required,
        turn1_optional,
    )
    feedback.extend([f"1턴: {msg}" for msg in turn1_feedback])

    if any(token in st.session_state.complaint_turn1_answer for token in ["안녕하세요", "죄송", "불편", "도와드리"]):
        turn1_score += 10
    else:
        feedback.append("1턴: 템플릿 외에 인사나 공감 표현을 조금 더 넣어보세요.")

    # 2턴
    turn2_score, turn2_feedback = evaluate_goal_text(
        st.session_state.complaint_turn2_answer,
        scenario.get(COL_T2_GOAL, ""),
    )
    feedback.extend([f"2턴: {msg}" for msg in turn2_feedback])

    # 3턴
    turn3_score, turn3_feedback = evaluate_goal_text(
        st.session_state.complaint_turn3_answer,
        scenario.get(COL_T3_GOAL, ""),
    )
    feedback.extend([f"3턴: {msg}" for msg in turn3_feedback])

    total_score = int((turn1_score * 0.35) + (turn2_score * 0.30) + (turn3_score * 0.35))
    total_score = max(0, min(100, total_score))

    model_answers = {
        "turn1": join_template_contents(turn1_required + turn1_optional, st.session_state.template_map),
        "turn2": get_goal_example(scenario.get(COL_T2_GOAL, "")),
        "turn3": get_goal_example(scenario.get(COL_T3_GOAL, "")),
    }
    model_templates = {
        "required": turn1_required,
        "optional": turn1_optional,
    }
    return total_score, feedback, model_answers, model_templates


# -----------------------------
# 렌더링
# -----------------------------
def render_home():
    st.markdown('<div class="main-title">📍 핀다 상담 시뮬레이터</div>', unsafe_allow_html=True)
    st.markdown('<div class="sub-title">유쾌하게 시작해서, 실전처럼 답변하는 상담 트레이닝</div>', unsafe_allow_html=True)

    image = load_image(MAIN_IMAGE_URL)
    st.markdown('<div class="hero-wrap">', unsafe_allow_html=True)

    if image is not None:
        # 👉 이미지 가운데 정렬 + 크기 축소
        left, center, right = st.columns([1, 2, 1])
        with center:
            st.image(image, width=800)
        # 👉 버튼 영역
        st.markdown('<div class="hero-button-wrap">', unsafe_allow_html=True)
        st.markdown('<div class="hero-button-inner">', unsafe_allow_html=True)

        left, center, right = st.columns([3,1,3])
        with center:
            if st.button("상담 시작하기 🚀", key="home_start_button", type="primary"):
                st.session_state.stage = "mode"
                st.rerun()

        st.markdown('</div></div>', unsafe_allow_html=True)

        st.markdown('<div class="hero-caption">오늘의 상담 미션, 가볍게 시작해볼까요?</div>', unsafe_allow_html=True)

    else:
        st.warning("메인 이미지를 불러오지 못했습니다.")

    st.markdown('</div>', unsafe_allow_html=True)


def render_mode_select():
    st.markdown('<div class="main-title">🎮 모드를 선택해주세요</div>', unsafe_allow_html=True)
    st.markdown('<div class="sub-title">원하는 훈련 모드를 골라보세요</div>', unsafe_allow_html=True)

    col1, col2, col3 = st.columns(3)

    with col1:
        st.markdown('<div class="mode-box"><h3>🎲 랜덤모드</h3><p>문의를 랜덤으로 연습해요</p></div>', unsafe_allow_html=True)
        if st.button("랜덤모드 시작", key="mode_random", use_container_width=True):
            reset_random_mode_state()
            reset_complaint_state()
            st.session_state.selected_mode = "랜덤모드"
            st.session_state.stage = "countdown"
            st.rerun()

    with col2:
        st.markdown('<div class="mode-box"><h3>🔥 실전모드</h3><p>중·상 난이도 중심으로 훈련해요</p></div>', unsafe_allow_html=True)
        if st.button("실전모드 시작", key="mode_real", use_container_width=True):
            reset_random_mode_state()
            reset_complaint_state()
            st.session_state.selected_mode = "실전모드"
            st.session_state.stage = "countdown"
            st.rerun()

    with col3:
        st.markdown('<div class="mode-box"><h3>😈 민원모드</h3><p>난이도 높은 민원 대응을 연습해요</p></div>', unsafe_allow_html=True)
        if st.button("민원모드 시작", key="mode_complaint", use_container_width=True):
            reset_random_mode_state()
            reset_complaint_state()
            st.session_state.selected_mode = "민원모드"
            st.session_state.stage = "countdown"
            st.rerun()

    st.divider()
    if st.button("← 메인으로 돌아가기"):
        st.session_state.stage = "home"
        st.rerun()


def render_countdown():
    if not ensure_data_loaded():
        return

    st.markdown('<div class="main-title">⏳ 상담 연결 중...</div>', unsafe_allow_html=True)
    st.markdown(f'<div class="sub-title">선택한 모드: <b>{st.session_state.selected_mode}</b></div>', unsafe_allow_html=True)

    countdown_placeholder = st.empty()
    image_placeholder = st.empty()
    message_placeholder = st.empty()

    # 🔥 민원모드일 때만 야생의 민원고객 이미지 표시
    if st.session_state.selected_mode == "민원모드":
        countdown_image = load_image(COMPLAINT_COUNTDOWN_IMAGE_URL)
        if countdown_image is not None:
            left, center, right = image_placeholder.columns([1, 1.2, 1])
            with center:
                st.image(countdown_image, use_container_width=True)

    for i in [3, 2, 1]:
        countdown_placeholder.markdown(
            f"<h1 style='text-align:center; font-size:4rem;'>{i}</h1>",
            unsafe_allow_html=True,
        )
        time.sleep(1)

    countdown_placeholder.markdown(
        "<h1 style='text-align:center; font-size:3rem;'>💬 상담 시작!</h1>",
        unsafe_allow_html=True,
    )
    message_placeholder.success("고객이 핀다를 찾아왔습니다")
    time.sleep(1)

    if st.session_state.selected_mode == "민원모드":
        st.session_state.current_scenario = pick_random_scenario()
        st.session_state.stage = "complaint"
    else:
        set_current_case_with_options(st.session_state.selected_mode)
        st.session_state.stage = "simulation"

    st.rerun()


def render_template_grid(option_templates: List[str], selected_templates: List[str]):
    st.markdown('<div class="template-grid-title">📌 템플릿 선택</div>', unsafe_allow_html=True)
    col1, col2 = st.columns(2)

    for idx, tpl in enumerate(option_templates):
        body = st.session_state.template_map.get(tpl, "")
        checked = tpl in selected_templates
        target_col = col1 if idx % 2 == 0 else col2

        with target_col:
            selected_class = " selected" if checked else ""
            st.markdown(f'<div class="template-card{selected_class}">', unsafe_allow_html=True)
            st.checkbox(
                tpl,
                key=f"normal_tpl_{tpl}",
                value=checked,
                on_change=on_template_change,
            )
            st.markdown(f'<div class="template-name">{tpl}</div>', unsafe_allow_html=True)
            st.markdown('<div class="template-content-summary">내용을 펼쳐서 확인할 수 있어요.</div>', unsafe_allow_html=True)
            with st.expander("내용 보기"):
                st.markdown(f'<div class="template-body">{body.replace(chr(10), "<br>")}</div>', unsafe_allow_html=True)
            st.markdown('</div>', unsafe_allow_html=True)

def render_template_options(option_templates: List[str], key_prefix: str) -> List[str]:
    selected = []

    col1, col2 = st.columns(2)

    for idx, tpl in enumerate(option_templates):
        body = st.session_state.template_map.get(tpl, "")
        target_col = col1 if idx % 2 == 0 else col2

        with target_col:
            checked = st.checkbox(tpl, key=f"{key_prefix}_{tpl}")

            st.markdown(f'<div class="template-name">{tpl}</div>', unsafe_allow_html=True)
            st.markdown('<div class="template-content-summary">내용은 펼쳐서 확인할 수 있어요.</div>', unsafe_allow_html=True)

            with st.expander("내용 보기"):
                st.markdown(
                    f'<div class="template-body">{body.replace(chr(10), "<br>")}</div>',
                    unsafe_allow_html=True,
                )

            if checked:
                selected.append(tpl)

    return selected


def render_random_or_real_mode():
    case = st.session_state.current_case
    if case is None:
        st.session_state.stage = "mode"
        st.rerun()
        return

    required = normalize_template_cell(case.get(COL_PRIMARY_TEMPLATE, ""))
    optional = normalize_template_cell(case.get(COL_EXTRA_TEMPLATE, ""))
    correct_templates = list(dict.fromkeys(required + optional))

    # 세션에 저장된 선택지 우선 사용
    option_templates = st.session_state.current_option_templates

    # 없을 때만 생성
    if not option_templates:
        option_templates = pick_distractors(
            case,
            st.session_state.main_df,
            correct_templates,
            total_options=4,
        )
        st.session_state.current_option_templates = option_templates

    # -----------------------------
    # UI
    # -----------------------------
    st.markdown('<div class="main-title">💬 상담 진행 중</div>', unsafe_allow_html=True)
    st.markdown(
        f'<div class="sub-title">모드: <b>{st.session_state.selected_mode}</b> | 난이도: <b>{case.get(COL_LEVEL, "-")}</b></div>',
        unsafe_allow_html=True,
    )

    left, right = st.columns([1.0, 1.15], gap="large")

    with left:
        customer_question = case.get(COL_QUESTION, "")
        image_src = image_url_to_base64(REALMODE_CUSTOMER_IMAGE_URL)

        st.markdown(f"""
        <div class="customer-scene">
            <img src="{image_src}" />
            <div class="customer-scene-label">
                👤 고객이 핀다를 찾아왔다...!
            </div>
            <div class="customer-scene-textbox">
                {customer_question}
            </div>
        </div>
        """, unsafe_allow_html=True)

        with st.expander("문제 힌트 보기"):
            st.write(f"문의유형: {case.get(COL_TYPE, '')}")
            st.write(f"상황요약: {case.get(COL_SUMMARY, '')}")
            st.write(f"키워드: {case.get(COL_KEYWORD, '')}")

    with right:
        render_template_grid(option_templates, st.session_state.selected_templates)

        st.markdown('<div class="block-label">✍️ 상담원 입력창</div>', unsafe_allow_html=True)
        st.text_area(
            "상담원 입력창",
            key="answer_body",
            height=220,
            placeholder="선택한 템플릿 내용이 자동으로 채워지고, 직접 내용도 수정 할 수 있어요.",
            label_visibility="collapsed",
        )

        c1, c2 = st.columns(2)
        with c1:
            if st.button("답변하기", use_container_width=True, type="primary"):
                score, feedback, model_answer, req, opt = evaluate_random_or_real(case)
                st.session_state.random_score = score
                st.session_state.random_feedback = {
                    "feedback": feedback,
                    "model_answer": model_answer,
                    "required": req,
                    "optional": opt,
                    "selected": st.session_state.selected_templates[:],
                }
                st.session_state.stage = "result"
                st.rerun()

        with c2:
            if st.button("다른 문제 풀기", use_container_width=True):
                reset_random_mode_state()
                set_current_case_with_options(st.session_state.selected_mode)
                st.rerun()

    st.divider()
    if st.button("← 모드 선택으로 돌아가기"):
        st.session_state.stage = "mode"
        reset_random_mode_state()
        st.rerun()


def render_complaint_mode():
    scenario = st.session_state.current_scenario
    if scenario is None:
        st.session_state.stage = "mode"
        st.rerun()
        return

    st.markdown('<div class="main-title">😈 민원 대응 시뮬레이션</div>', unsafe_allow_html=True)
    st.markdown(
        f'<div class="sub-title">민원유형: <b>{scenario.get(COL_COMPLAINT_TYPE, "-")}</b> | 난이도: <b>{scenario.get(COL_COMPLAINT_LEVEL, "-")}</b></div>',
        unsafe_allow_html=True,
    )

    turn = st.session_state.complaint_turn

    if turn == 1:
        left, right = st.columns([1.0, 1.0], gap="large")

        with left:
            render_complaint_scene(scenario.get(COL_T1_CUSTOMER, ""), 1)

        with right:
            required = normalize_template_cell(scenario.get(COL_T1_REQUIRED, ""))
            optional = normalize_template_cell(scenario.get(COL_T1_OPTIONAL, ""))
            correct_templates = list(dict.fromkeys(required + optional))
            dummy_case = pd.Series({COL_TYPE: scenario.get(COL_COMPLAINT_TYPE, "")})

            option_templates = st.session_state.complaint_turn1_option_templates
            if not option_templates:
                option_templates = pick_distractors(
                    dummy_case,
                    st.session_state.main_df,
                    correct_templates,
                    total_options=4,
                )
                st.session_state.complaint_turn1_option_templates = option_templates

            st.markdown("### 📌 1턴 템플릿 선택")
            selected = render_template_options(option_templates, "complaint_t1")
            st.session_state.complaint_turn1_selected = selected

            sync_complaint_turn1_answer(selected)

            st.session_state.complaint_turn1_answer = st.text_area(
                "1턴 답변",
                height=260,
                key="complaint_turn1_text",
                placeholder="선택한 템플릿 내용이 자동으로 들어오고, 추가 공감이나 내용을 수정할 수 있어요.",
            )
            st.session_state.complaint_turn1_answer = st.session_state.complaint_turn1_text

            if st.button("2턴으로 진행", type="primary", use_container_width=True):
                st.session_state.complaint_turn1_answer = st.session_state.complaint_turn1_text
                st.session_state.complaint_turn = 2
                st.rerun()

    elif turn == 2:
        left, right = st.columns([1.0, 1.0], gap="large")

        with left:
            render_complaint_scene(scenario.get(COL_T2_CUSTOMER, ""), 2)

        with right:
            st.caption(f"2턴 핵심목표: {scenario.get(COL_T2_GOAL, '')}")

            st.session_state.complaint_turn2_answer = st.text_area(
                "2턴 답변",
                value=st.session_state.complaint_turn2_answer,
                key="complaint_turn2_text",
                height=260,
                placeholder="직접 입력해보세요. 공감과 설명이 중요해요.",
            )

            c1, c2 = st.columns(2)
            with c1:
                if st.button("← 1턴으로", use_container_width=True):
                    st.session_state.complaint_turn = 1
                    st.rerun()
            with c2:
                if st.button("3턴으로 진행", use_container_width=True, type="primary"):
                    st.session_state.complaint_turn2_answer = st.session_state.complaint_turn2_text
                    st.session_state.complaint_turn = 3
                    st.rerun()

    elif turn == 3:
        left, right = st.columns([1.0, 1.0], gap="large")

        with left:
            render_complaint_scene(scenario.get(COL_T3_CUSTOMER, ""), 3)

        with right:
            st.caption(f"3턴 핵심목표: {scenario.get(COL_T3_GOAL, '')}")
            st.caption(f"종결목표: {scenario.get(COL_END_GOAL, '')}")

            st.session_state.complaint_turn3_answer = st.text_area(
                "3턴 답변",
                value=st.session_state.complaint_turn3_answer,
                key="complaint_turn3_text",
                height=260,
                placeholder="직접 입력해보세요. 진정과 종결 유도가 중요해요.",
            )

            c1, c2 = st.columns(2)
            with c1:
                if st.button("← 2턴으로", use_container_width=True):
                    st.session_state.complaint_turn = 2
                    st.rerun()
            with c2:
                if st.button("최종 제출", use_container_width=True, type="primary"):
                    st.session_state.complaint_turn3_answer = st.session_state.complaint_turn3_text
                    score, feedback, model_answers, model_templates = evaluate_complaint_scenario(scenario)
                    st.session_state.complaint_score = score
                    st.session_state.complaint_feedback = {
                        "feedback": feedback,
                        "model_answers": model_answers,
                        "model_templates": model_templates,
                        "selected_turn1": st.session_state.complaint_turn1_selected[:],
                    }
                    st.session_state.stage = "result"
                    st.rerun()

    st.divider()
    if st.button("← 모드 선택으로 돌아가기"):
        st.session_state.stage = "mode"
        reset_complaint_state()
        st.rerun()

def render_random_result():
    score = st.session_state.random_score or 0
    data = st.session_state.random_feedback or {}
    feedback = data.get("feedback", [])
    model_answer = data.get("model_answer", "")
    required = data.get("required", [])
    optional = data.get("optional", [])
    selected = data.get("selected", [])
    case = st.session_state.current_case

    if score >= 90:
        score_class = "score-good"
        title = "🔥 상담 장인"
    elif score >= 70:
        score_class = "score-mid"
        title = "👍 꽤 괜찮아요"
    else:
        score_class = "score-low"
        title = "😅 조금 더 다듬어봐요"

    st.markdown('<div class="main-title">📋 상담 결과</div>', unsafe_allow_html=True)
    st.markdown(f"<h2 style='text-align:center;' class='{score_class}'>{title} | {score}점</h2>", unsafe_allow_html=True)

    c1, c2 = st.columns(2)
    with c1:
        st.markdown('<div class="info-card">', unsafe_allow_html=True)
        st.markdown("**👤 고객 질문**")
        st.write(case.get(COL_QUESTION, ""))
        st.markdown("**✔ 내가 선택한 템플릿**")
        if selected:
            for tpl in selected:
                st.markdown(f"- {tpl}")
        else:
            st.markdown("- 선택 없음")

        st.markdown("**✍️ 최종 답변**")
        st.write(st.session_state.answer_body)
        st.markdown('</div>', unsafe_allow_html=True)

    with c2:
        st.markdown('<div class="info-card">', unsafe_allow_html=True)
        st.markdown("**📝 피드백**")
        for item in feedback:
            st.write(f"- {item}")
        st.markdown("**📍 정답 템플릿**")

        st.markdown("**필수**")
        if required:
            for tpl in required:
                st.markdown(f"- {tpl}")
        else:
            st.markdown("- 없음")

        st.markdown("**추가**")
        if optional:
            for tpl in optional:
                st.markdown(f"- {tpl}")
        else:
            st.markdown("- 없음")

        st.markdown('</div>', unsafe_allow_html=True)

    with st.expander("모범답변 보기"):
        st.write(model_answer)

    a, b, c = st.columns(3)
    with a:
        if st.button("같은 모드로 다음 문제", use_container_width=True):
            reset_random_mode_state()
            st.session_state.current_case = pick_random_case(st.session_state.selected_mode)
            st.session_state.stage = "simulation"
            st.rerun()
    with b:
        if st.button("모드 다시 선택", use_container_width=True):
            st.session_state.stage = "mode"
            reset_random_mode_state()
            st.rerun()
    with c:
        if st.button("메인으로", use_container_width=True):
            st.session_state.stage = "home"
            reset_random_mode_state()
            st.rerun()


def render_complaint_result():
    score = st.session_state.complaint_score or 0
    data = st.session_state.complaint_feedback or {}
    feedback = data.get("feedback", [])
    model_answers = data.get("model_answers", {})
    model_templates = data.get("model_templates", {})
    scenario = st.session_state.current_scenario

    st.markdown('<div class="main-title">📋 민원 대응 결과</div>', unsafe_allow_html=True)
    st.markdown(
        f"<h2 style='text-align:center;'>{complaint_result_message(score)}</h2>",
        unsafe_allow_html=True,
    )
    st.caption(f"내부 평가 점수: {score}점")

    left, right = st.columns(2)
    with left:
        st.markdown('<div class="info-card">', unsafe_allow_html=True)
        st.markdown("**1턴 내가 선택한 템플릿**")
        selected_turn1 = data.get("selected_turn1", [])
        if selected_turn1:
            for tpl in selected_turn1:
                st.markdown(f"- {tpl}")
        else:
            st.markdown("- 선택 없음")
 
        st.markdown("**1턴 내 답변**")
        st.write(st.session_state.complaint_turn1_answer)
        st.markdown("**2턴 내 답변**")
        st.write(st.session_state.complaint_turn2_answer)
        st.markdown("**3턴 내 답변**")
        st.write(st.session_state.complaint_turn3_answer)
        st.markdown('</div>', unsafe_allow_html=True)

    with right:
        st.markdown('<div class="info-card">', unsafe_allow_html=True)
        st.markdown("**📝 종합 피드백**")
        for item in feedback:
            st.write(f"- {item}")
        st.markdown("**🎯 종결목표**")
        st.write(scenario.get(COL_END_GOAL, ""))
        st.markdown('</div>', unsafe_allow_html=True)

    with st.expander("1턴 최초 고객 민원 모범답변"):
        st.markdown("**정답 템플릿**")

        required = model_templates.get("required", [])
        optional = model_templates.get("optional", [])

        st.markdown("📌필수")
        if required:
            for tpl in required:
                st.markdown(f"- {tpl}")
        else:
            st.markdown("- 없음")
        st.markdown("📎보완")
        if optional:
            for tpl in optional:
                st.markdown(f"- {tpl}")
        else:
            st.markdown("- 없음")
        st.markdown("**모범답변**")
        st.write(model_answers.get("turn1", ""))

    with st.expander("2턴 모범 대응 예시"):
        st.write(model_answers.get("turn2", ""))

    with st.expander("3턴 모범 대응 예시"):
        st.write(model_answers.get("turn3", ""))

    a, b, c = st.columns(3)
    with a:
        if st.button("같은 모드로 다음 시나리오", use_container_width=True):
            reset_complaint_state()
            st.session_state.current_scenario = pick_random_scenario()
            st.session_state.stage = "complaint"
            st.rerun()
    with b:
        if st.button("모드 다시 선택", use_container_width=True):
            st.session_state.stage = "mode"
            reset_complaint_state()
            st.rerun()
    with c:
        if st.button("메인으로", use_container_width=True):
            st.session_state.stage = "home"
            reset_complaint_state()
            st.rerun()


def render_result():
    if st.session_state.selected_mode == "민원모드":
        render_complaint_result()
    else:
        render_random_result()


# -----------------------------
# 실행
# -----------------------------
if st.session_state.stage == "home":
    render_home()
elif st.session_state.stage == "mode":
    render_mode_select()
elif st.session_state.stage == "countdown":
    render_countdown()
elif st.session_state.stage == "simulation":
    render_random_or_real_mode()
elif st.session_state.stage == "complaint":
    render_complaint_mode()
elif st.session_state.stage == "result":
    render_result()