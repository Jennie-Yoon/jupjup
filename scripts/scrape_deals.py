#!/usr/bin/env python3
"""줍줍 수집기.

세 곳에서 특가 상품을 모아 카테고리로 나누고 data/deals.json에 저장한다.

  1) 임박몰  - 떠리몰(thirtymall.com) 기한 임박특가 기획전 + 최근 등록 상품
  2) 국내핫딜 - 클리앙 알뜰구매 게시판
  3) 직구    - 아이허브 한국몰 세일 목록

실행:
    python3 scripts/scrape_deals.py
    python3 scripts/scrape_deals.py --limit 5 --dry-run     # 수집만 하고 저장 안 함
    python3 scripts/scrape_deals.py --source clien          # 한 소스만

정리 규칙:
  - data/deals.json은 누적 파일이다. 이미 있던 상품은 first_seen을 유지하고 last_seen만 갱신한다.
  - LAST_SEEN_DAYS일 넘게 목록에 안 보인 상품은 뺀다(임박 상품은 금방 팔린다).
"""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import random
import re
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests
from lxml import html as lxml_html

KST = timezone(timedelta(hours=9))
ROOT = Path(__file__).resolve().parent.parent
DATA_PATH = ROOT / "data" / "deals.json"

CATEGORIES = [
    "식재료", "간식·음료", "생활·주방", "뷰티·위생", "건강·영양제", "반려동물", "IT·가전", "기타",
]
LAST_SEEN_DAYS = 10

UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)
HEADERS = {
    "User-Agent": UA,
    "Accept-Language": "ko-KR,ko;q=0.9",
}


# ---------------------------------------------------------------------------
# 카테고리 분류
# ---------------------------------------------------------------------------
# 키워드 사전. 값이 클수록 강한 신호다.
# 긴 키워드가 이기도록 점수에 길이를 더한다("닭가슴살" > "가슴").
KEYWORDS: dict[str, list[str]] = {
    "식재료": [
        "쌀", "현미", "잡곡", "곡물", "적두", "팥", "콩", "두부", "계란", "달걀", "우유", "두유",
        "치즈", "버터", "크림치즈", "요거트", "요구르트", "생크림", "사골", "육수",
        "삼겹살", "목살", "돼지", "소고기", "한우", "닭가슴살", "닭갈비", "닭다리", "닭", "오리",
        "족발", "곱창", "막창", "대창", "햄", "베이컨", "어묵", "만두", "떡갈비", "불고기", "제육",
        "생선", "연어", "고등어", "참치", "새우", "오징어", "조개", "돌김", "조미김", "김밥", "미역", "다시마", "멸치",
        "해삼", "전복", "굴", "낙지", "문어", "홍합", "대게", "꽃게", "참깨", "아보카도",
        "김치", "반찬", "나물", "무침", "장아찌", "젓갈", "단무지",
        "감귤", "귤", "사과", "바나나", "딸기", "포도", "수박", "참외", "복숭아", "토마토",
        "양파", "마늘", "감자", "고구마", "옥수수", "당근", "오이", "호박", "버섯", "채소", "과일",
        "파스타", "스파게티", "마카로니", "냉면", "국수", "우동", "쫄면", "면사랑", "짜장", "짬뽕", "생면",
        "참기름", "들기름", "식용유", "올리브오일", "카놀라", "소스", "드레싱", "마요네즈", "케찹",
        "된장", "고추장", "간장", "소금", "설탕", "밀가루", "전분", "빵", "식빵", "베이글", "떡",
        "간편식", "즉석", "도시락", "카레", "스프", "죽", "핫도그", "피자", "떡볶이", "튀김",
        "갈비탕", "해장국", "곰탕", "국밥", "감자탕", "찌개", "전골", "순대", "미역국",
        "냉동", "훈제", "슬라이스", "스테이크", "안심", "등심", "차돌", "양지", "사태",
        "올리브오일", "꿀", "honey", "olive oil", "almond", "nuts",
    ],
    "간식·음료": [
        "과자", "스낵", "칩", "초콜릿", "초코", "젤리", "캔디", "사탕", "쿠키", "웨이퍼", "쿠키",
        "아이스크림", "빙과", "케이크", "케익", "도넛", "마카롱", "푸딩", "디저트", "양갱",
        "커피", "원두", "캡슐커피", "네스프레소", "에스프레소", "돌체구스토", "버츄오",
        "콜라", "사이다", "탄산", "주스", "음료", "에이드", "스무디",
        "녹차", "홍차", "보리차", "이온", "에너지드링크", "맥주", "소주", "와인", "하이볼",
        "시리얼", "그래놀라", "견과", "넛츠", "아몬드", "호두", "땅콩", "건과", "건포도",
        "팝콘", "껌", "단백바", "프로틴바", "두바이", "찹쌀떡", "약과", "한과",
        "누룽지", "콘플레이크", "프레이크", "스파클링", "유자", "웨하스", "도라야끼",
        "타르트", "브라우니", "카스텔라", "호떡", "붕어빵", "젤라토", "빙수",
        "coffee", "tea", "snack", "chocolate", "candy", "cookie",
    ],
    "생활·주방": [
        "세제", "세탁", "섬유유연제", "건조기시트", "얼룩", "표백", "워싱소다", "세탁볼", "세탁망",
        "주방", "프라이팬", "냄비", "후라이팬", "식기", "그릇", "컵", "도마", "수세미", "행주",
        "랩", "호일", "유산지", "비닐봉투", "지퍼백", "밀폐", "용기", "텀블러", "보온병", "죽통",
        "주방칼", "식칼", "과도", "가위", "채칼", "슬라이서", "강판", "거름망", "스텐", "실리콘",        "화장지", "휴지", "물티슈", "키친타월", "티슈",
        "수건", "타월", "매트", "정리", "수납", "옷걸이", "행거", "바구니",
        "탈취제", "방향제", "제습", "습기", "곰팡이", "청소", "걸레", "밀대", "빗자루",
        "건전지", "배터리", "전구", "멀티탭", "우산", "장갑", "슬리퍼", "실내화", "귀마개", "귀도리",
        "방충", "모기", "벌레", "쓰레기봉투", "종량제", "다리미", "빨래",
    ],
    "뷰티·위생": [
        "크림", "로션", "토너", "세럼", "앰플", "에센스", "패드", "마스크", "마스크팩", "시트팩", "패드팩",
        "클렌징", "클렌저",
        "폼클렌징", "선크림", "썬크림", "자외선", "립밤", "립스틱", "립글로스", "틴트", "쿠션", "파운데이션", "메이크업", "브러쉬",
        "향수", "헤어", "샴푸", "컨디셔너", "트리트먼트", "헤어에센스", "모발", "탈모",
        "비누", "바디워시", "핸드크림",
        "네일", "속눈썹", "면도", "쉐이빙", "치약", "칫솔", "구강", "가글", "미백", "주름", "여드름",
        "각질", "보습", "수분", "피부", "화장품", "뷰티", "데오", "제모", "왁싱", "생리대", "기저귀",
        "패치", "스팟",
        "serum", "toner", "cleanser", "lotion", "shampoo", "conditioner", "sunscreen", "body wash",
    ],
    "반려동물": [
        "강아지", "고양이", "애견", "애묘", "반려", "사료", "캣타워", "펫", "배변패드", "고양이모래",
        "캣타워", "스크래처", "츄르", "캔사료", "습식캔", "화식", "동결건조", "입마개", "리드줄", "하네스",
        "목줄", "급식기", "급수기", "펫시트", "노즈워크", "개껌", "덴탈껌", "고양이장난감",
    ],
    "건강·영양제": [
        "영양제", "건강기능식품", "기능식품", "건강", "기능성", "면역", "장건강", "혈당", "이뮨",
        "비타민", "멀티비타민", "비타민c", "비타민d", "비타민b", "비타민a", "비타민k",
        "유산균", "프로바이오틱스", "프로바이오틱", "프리바이오틱", "락토바이",
        "마그네슘", "아연", "셀레늄", "철분", "엽산", "칼슘", "비오틴", "루테인", "지아잔틴",
        "밀크씨슬", "콜라겐", "오메가", "dha", "epa", "코엔자임", "coq10", "레스베라트롤",
        "홍삼", "흑삼", "침향환", "흑염소", "구기자", "양태반", "녹용", "콘드로이친", "글루코사민",
        "레몬밤", "배도라지", "여주환", "효소", "애사비", "가르시니아", "다이어트", "체지방",
        "단백질", "쉐이크", "프로틴", "아슈와간다", "테아닌", "타우린", "크레아틴",
        "캡슐", "소프트젤", "베지 캡슐", "타블렛",
        "vitamin", "multivitamin", "probiotic", "prebiotic", "collagen", "omega", "magnesium",
        "lutein", "biotin", "calcium", "selenium", "zinc", "folate", "niacin", "chromium",
        "supplement", "capsule", "softgel", "gummy", "protein powder", "coq10", "dha", "epa",
        "resveratrol", "ashwagandha", "glucosamine", "chondroitin", "milk thistle", "ginseng",
        "creatine", "taurine", "theanine", "electrolyte", "berberine", "turmeric", "curcumin",
        "elderberry", "spirulina", "choline", "inositol",
    ],
    "IT·가전": [
        "노트북", "태블릿", "갤럭시탭", "아이패드", "모니터", "키보드", "마우스", "이어폰", "헤드폰",
        "스피커", "충전기", "케이블", "보조배터리", "멀티충전", "공기청정기", "제습기", "가습기",
        "선풍기", "서큘레이터", "인덕션", "전자레인지", "에어프라이어", "믹서", "블렌더", "토스터",
        "커피머신", "전기포트", "정수기", "청소기", "로봇청소기", "led마스크", "드라이기", "고데기",
        "면도기", "tv", "스마트워치", "웹캠", "ssd", "usb", "프린터", "스캐너", "카메라", "삼각대",
        "무선", "블루투스", "충전기", "리모컨", "셋톱", "공유기", "랜선", "모뎀",
    ],
    "기타": [
        "케어",
        "니트", "맨투맨", "가디건", "원피스", "팬츠", "스커트", "셔츠", "블라우스", "조끼", "패딩",
        "자켓", "코트", "신발", "부츠", "스니커즈", "가방", "클러치", "지갑", "벨트", "양말", "속옷",
        "브라", "팬티", "문구", "완구", "장난감", "캠핑", "등산", "자전거", "골프", "헬스", "요가",
        "반지", "목걸이", "귀걸이", "시계", "선글라스", "안경",
    ],
}

# 동점일 때 우선순위(위에서부터)
CATEGORY_ORDER = [
    "반려동물", "IT·가전", "뷰티·위생", "식재료", "간식·음료", "생활·주방", "건강·영양제", "기타",
]


def classify(title: str) -> tuple[str, float]:
    """제목 하나를 카테고리로 분류한다. (카테고리, 점수)"""
    text = title.lower()
    scores: dict[str, float] = {c: 0.0 for c in CATEGORIES}
    for cat, words in KEYWORDS.items():
        for w in words:
            if w in text:
                scores[cat] += 1.0 + len(w) * 0.15
    best = max(CATEGORY_ORDER, key=lambda c: (scores[c], -CATEGORY_ORDER.index(c)))
    if scores[best] == 0:
        return "기타", 0.0
    return best, round(scores[best], 2)


def classify_batch(items: list[dict]) -> None:
    """수집한 상품 목록에 category를 채운다.

    지금은 키워드 규칙만 쓴다. LLM 분류로 바꾸려면 이 함수만 교체하면 된다.
    (OPENAI_API_KEY 같은 값이 있을 때만 도는 별도 함수를 여기서 호출하는 식)
    """
    for item in items:
        cat, score = classify(item["title"])
        item["category"] = cat
        item["category_score"] = score


# ---------------------------------------------------------------------------
# 단위 단가
# ---------------------------------------------------------------------------
# 상품명에 적힌 용량·수량으로 100g·100ml 또는 1개당 가격을 계산한다.
#
# 숫자만 보고 단가를 만들면 모델명(3090), 화면 크기(24인치), 함량(500mg)까지 걸리므로
# 단위가 붙은 숫자만 쓰고, 뜻이 갈리는 표기는 아예 건너뛴다. 단가가 없으면 카드에도 안 나간다.

QTY_UNITS = (
    "소프트젤", "타블렛", "캡슐", "개입", "봉지", "스틱", "박스", "세트",
    "정", "봉", "개", "포", "입", "팩", "컵", "병", "캔", "매",
)
MASS_UNITS = {"kg": 1000, "g": 1}  # g으로 환산
VOLUME_UNITS = {"l": 1000, "ml": 1}  # ml로 환산

# mg·mcg·IU·인치·oz는 넣지 않는다. oz는 같은 상품에 g·ml가 함께 적혀 있어서 뺐다.
QTY_RE = re.compile(
    r"(?<![\d.])(\d{1,5}(?:\.\d+)?)\s*("
    + "|".join(QTY_UNITS + tuple(MASS_UNITS) + tuple(VOLUME_UNITS) + ("p", "ea"))
    + r")(?![A-Za-z])",
    re.IGNORECASE,
)

# "(1개월분)", "(16인분)", "(3~4인분)" 처럼 기간·인분 표기는 수량이 아니다.
DURATION_RE = re.compile(r"\(\s*[\d~\-]+\s*(?:개월|일분|일|시간|주|인분|회분)[^)]*\)")
# "(3개이상 구매가능)"은 최소 구매 수량이지 상품 구성이 아니다.
MIN_ORDER_RE = re.compile(
    r"\(\s*\d+\s*(?:개|봉|팩|박스|정|세트)\s*이상[^)]*\)"
    r"|\d+\s*(?:개|봉|팩|박스|정)\s*이상\s*구매가능"
)
# "(총20개)"처럼 전체 수량을 직접 적어 준 경우.
EXPLICIT_TOTAL_RE = re.compile(
    r"총\s*(\d{1,4})\s*(" + "|".join(QTY_UNITS + ("p", "ea")) + r")",
    re.IGNORECASE,
)
# "30포/60포", "x1봉/3봉", "6개 / 2팩"처럼 고르는 상품은 하나로 정할 수 없다.
SLASH_OPTION_RE = re.compile(
    r"\d[\d,]*\s*(?:" + "|".join(QTY_UNITS) + r")\s*/\s*\d[\d,]*\s*(?:"
    + "|".join(QTY_UNITS) + r")",
    re.IGNORECASE,
)
# "50g ~ 500g" 같은 범위 표기.
RANGE_RE = re.compile(r"\d[\d,]*\s*(?:g|kg|ml|l)\s*[~\-]\s*\d[\d,]*\s*(?:g|kg|ml|l)", re.IGNORECASE)
# "100샷/300샷", "노란옥수수 2종 / 1카톤"처럼 같은 꼬리표가 /로 갈리는 표기.
SAME_TAIL_OPTION_RE = re.compile(r"\d[\d,]*\s*([가-힣]{1,3}|[A-Za-z]{1,2})\s*/\s*\d[\d,]*\s*\1")

# 단가를 붙일 때 쓰는 이름. 카드에는 이 이름 그대로 나간다.
COUNT_LABEL = {
    "소프트젤": "캡슐", "타블렛": "정", "캡슐": "캡슐", "정": "정",
    "개입": "개", "입": "개", "개": "개", "매": "개", "스틱": "개", "p": "개", "ea": "개",
    "봉지": "봉", "봉": "봉", "포": "포", "팩": "팩", "컵": "컵", "병": "병", "캔": "캔",
    "박스": "박스", "세트": "세트",
}


def _drop_inner_breakdown(work: str) -> str:
    """괄호 안에 용량과 수량이 같이 있으면 그 괄호는 한 개 구성의 설명이다.

    예: "800g(400gx2팩)", "600G(200g*3개입)", "30p 1박스 (12g x 30ea)"
    이런 괄호를 빼야 800g을 2팩으로 또 곱하거나, 30p와 30ea를 두 번 세지 않는다.
    """
    out = []
    last = 0
    for m in re.finditer(r"\([^)]*\)", work):
        inner = m.group(0)
        units = {q.group(2).lower() for q in QTY_RE.finditer(inner)}
        has_mass = any(u in MASS_UNITS or u in VOLUME_UNITS for u in units)
        has_count = any(u not in MASS_UNITS and u not in VOLUME_UNITS for u in units)
        if has_mass and has_count:
            out.append(work[last : m.start()])
            last = m.end()
    out.append(work[last:])
    return "".join(out)


def unit_price_of(title: str, price: int | None) -> dict | None:
    """상품명과 판매가로 단위 단가를 계산한다. 확실하지 않으면 None."""
    if not price or price <= 0:
        return None

    work = re.sub(r"(?<=\d),(?=\d{3}(?!\d))", "", title)  # 1,030 -> 1030
    # "60캡슐x2박스"처럼 수량 뒤에 곱셈 기호가 붙어 있으면 띄어 놓는다.
    work = re.sub(r"(?<=[가-힣\d])\s*[x×*]\s*(?=\d)", " x ", work)
    work = DURATION_RE.sub(" ", work)
    work = MIN_ORDER_RE.sub(" ", work)
    if SLASH_OPTION_RE.search(work) or RANGE_RE.search(work) or SAME_TAIL_OPTION_RE.search(work):
        return None
    # 서로 다른 상품을 +로 묶은 세트는 어느 상품의 단가인지 말할 수 없다.
    raw_units = [m.group(2).lower() for m in QTY_RE.finditer(work)]
    if "+" in work and sum(1 for u in raw_units if u in MASS_UNITS or u in VOLUME_UNITS) >= 2:
        return None
    work = _drop_inner_breakdown(work)

    tokens = [(float(m.group(1)), m.group(2).lower()) for m in QTY_RE.finditer(work)]
    counts = [(v, u) for v, u in tokens if u not in MASS_UNITS and u not in VOLUME_UNITS]
    masses = [(v, u) for v, u in tokens if u in MASS_UNITS or u in VOLUME_UNITS]
    explicit = EXPLICIT_TOTAL_RE.search(work)

    # "1+1" 행사는 수량이 두 배라는 뜻만 알고 기준을 정할 수 없다. 총수량을 적어 준 경우만 믿는다.
    if "1+1" in work and not explicit:
        return None
    # "3종 선물세트"처럼 몇 개가 들어 있는지 종류로만 적힌 구성도 건너뛴다.
    if "선물세트" in work and re.search(r"\d+\s*종", work) and not counts:
        return None

    # 1) 수량이 여럿이면 한 개당 가격. ("30정", "500ml x 24개", "60정 x 4박스")
    if explicit:
        total_count, count_unit = int(explicit.group(1)), explicit.group(2).lower()
    elif counts:
        total_count, count_unit = 1, counts[0][1]
        for value, _unit in counts:
            total_count *= int(value)
    else:
        total_count, count_unit = 1, None

    if count_unit and 2 <= total_count <= 1000:
        label = COUNT_LABEL.get(count_unit, "개")
        value = round(price / total_count)
        if value >= 1:
            return {
                "unit_price": value,
                "unit_basis": f"1{label}",
                "unit_price_text": f"1{label}당 {value:,}원",
            }

    # 2) 수량 표기가 없으면 100g·100ml당 가격.
    if not masses:
        return None
    kinds = {u in VOLUME_UNITS for _v, u in masses}
    if len(kinds) > 1:
        return None  # g과 ml가 섞인 세트는 한 단위로 못 묶는다

    def grams(value: float, unit: str) -> float:
        return value * (MASS_UNITS.get(unit) or VOLUME_UNITS.get(unit) or 0)

    # "800g(400gx2팩)"처럼 괄호로 나뉜 구성은 큰 쪽을 전체 용량으로 본다.
    amount = max(grams(v, u) for v, u in masses)
    if amount <= 0:
        return None
    is_volume = masses[0][1] in VOLUME_UNITS
    label = "100ml" if is_volume else "100g"
    value = round(price / amount * 100)
    if value < 1:
        return None
    return {
        "unit_price": value,
        "unit_basis": label,
        "unit_price_text": f"{label}당 {value:,}원",
    }


def add_unit_prices(deals: list[dict]) -> None:
    """목록 전체에 unit_price_text를 채운다. 계산이 안 되면 None으로 둔다."""
    for item in deals:
        info = unit_price_of(item.get("title") or "", item.get("price"))
        item["unit_price"] = info["unit_price"] if info else None
        item["unit_basis"] = info["unit_basis"] if info else None
        item["unit_price_text"] = info["unit_price_text"] if info else None


# ---------------------------------------------------------------------------
# 공통 도구
# ---------------------------------------------------------------------------
def get(url: str, *, headers: dict | None = None, timeout: int = 25) -> requests.Response:
    h = dict(HEADERS)
    if headers:
        h.update(headers)
    res = requests.get(url, headers=h, timeout=timeout)
    res.raise_for_status()
    return res


def to_won(value) -> int | None:
    try:
        n = int(round(float(value)))
    except (TypeError, ValueError):
        return None
    return n if n > 0 else None


def make_id(url: str) -> str:
    return hashlib.sha1(url.encode("utf-8")).hexdigest()[:12]


def clean_title(text: str) -> str:
    text = html.unescape(text or "")
    text = re.sub(r"\((?:업체별도\s*)?(?:떠리)?무료배송\)", "", text)
    text = re.sub(r"\(업체별도\s*무료배송\)", "", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


# ---------------------------------------------------------------------------
# 1) 임박몰: 떠리몰
# ---------------------------------------------------------------------------
THIRTY_BASE = "https://shop-api.e-ncp.com"
THIRTY_HEADERS = {
    # 떠리몰 프론트엔드가 쓰는 공개 클라이언트 값. 인증 토큰이 아니다.
    "clientId": "UoI6WXPCVmuu7u/mv6tH2g==",
    "version": "1.0",
    "platform": "PC",
    "Referer": "https://thirtymall.com/",
}
THIRTY_EVENTS = [
    (39668, "기한 임박특가"),
    (39663, "연말 득템 특가"),
]


def _thirty_shipping(product: dict) -> tuple[str, str]:
    kind = (product.get("deliveryConditionType") or "").upper()
    summary = ((product.get("deliveryConditionInfo") or {}).get("summary") or "").strip()
    stickers = " ".join(product.get("stickerLabels") or [])
    if "묶음배송" in stickers:
        return "paid", "묶음배송"
    if kind == "FREE" or summary == "무료배송":
        return "free", ""
    if kind in ("CONDITIONAL", "CONDITION"):
        return "conditional", summary or "조건부 무료배송"
    if kind in ("PAID", "CHARGE", "NOT_FREE"):
        return "paid", summary or "배송비 별도"
    return "unknown", summary


def _thirty_item(p: dict, event_label: str | None = None) -> dict | None:
    name = clean_title(p.get("productName") or "")
    if not name:
        return None
    sale = to_won(p.get("salePrice"))
    discount = to_won(p.get("immediateDiscountAmt")) or 0
    price = (sale - discount) if sale else None
    if price is not None and price <= 0:
        price = sale
    shipping, note = _thirty_shipping(p)
    images = p.get("imageUrls") or (p.get("listImageUrls") or [])
    image = None
    if images:
        image = images[0]
        if image.startswith("//"):
            image = "https:" + image
    expires = (p.get("expirationYmdt") or "")[:10] or None
    pct = None
    if sale and discount and sale > 0:
        pct = round(discount / sale * 100)
    url = f"https://thirtymall.com/detail?id={p.get('productNo')}"
    return {
        "id": make_id(url),
        "title": name,
        "price": price,
        "list_price": sale,
        "discount_pct": pct,
        "shipping": shipping,
        "shipping_note": note,
        "source": "임박몰",
        "source_name": "떠리몰",
        "url": url,
        "image": image,
        "expires_at": expires,
        "posted_at": (p.get("registerYmdt") or "")[:19].replace(" ", "T") + "+09:00"
        if p.get("registerYmdt")
        else None,
        "badge": event_label,
    }


def fetch_thirtymall(limit: int = 70) -> list[dict]:
    items: dict[str, dict] = {}

    for event_no, label in THIRTY_EVENTS:
        try:
            res = get(
                f"{THIRTY_BASE}/display/events/{event_no}?hasProductDetail=true&order=ADMIN_SETTING",
                headers=THIRTY_HEADERS,
            )
            data = res.json()
        except Exception as exc:  # noqa: BLE001
            log(f"떠리몰 기획전 {event_no} 실패: {exc}")
            continue
        for section in data.get("section") or []:
            for p in section.get("products") or []:
                item = _thirty_item(p, label)
                if item and item["id"] not in items:
                    items[item["id"]] = item
        time.sleep(random.uniform(0.4, 1.0))

    try:
        res = get(
            f"{THIRTY_BASE}/products/search?order.by=RECENT_PRODUCT&order.direction=DESC"
            f"&pageNumber=1&pageSize={min(max(limit, 20), 100)}",
            headers=THIRTY_HEADERS,
        )
        for p in res.json().get("items") or []:
            if len(items) >= limit:
                break
            item = _thirty_item(p)
            if item and item["id"] not in items:
                items[item["id"]] = item
    except Exception as exc:  # noqa: BLE001
        log(f"떠리몰 신상품 목록 실패: {exc}")

    return list(items.values())[:limit]


# ---------------------------------------------------------------------------
# 2) 국내핫딜: 클리앙 알뜰구매
# ---------------------------------------------------------------------------
CLIEN_URL = "https://www.clien.net/service/board/jirum"

PRICE_RE = re.compile(r"(\d{1,3}(?:,\d{3})+|\d+)\s*원")


def _clien_price_shipping(title: str) -> tuple[int | None, str, str]:
    """제목 끝의 '(12,900원/무료)' 같은 표기에서 가격과 배송비를 뽑는다."""
    price = None
    shipping = "unknown"
    note = ""

    m = re.search(r"(\d{1,3}(?:,\d{3})+|\d+)\s*원\s*[/,]?\s*([^)\]]*)", title)
    if m:
        price = int(m.group(1).replace(",", ""))
        tail = m.group(2)
        if "무료" in tail:
            shipping, note = "free", ""
        elif "배송비" in tail or "배송" in tail:
            shipping, note = "paid", tail.strip(" .")
        if "무료" in title and shipping == "unknown":
            shipping = "free"
    elif "무료배송" in title or "/무료" in title:
        shipping = "free"

    if "배송비" in title and shipping == "unknown":
        shipping = "paid"

    return price, shipping, note


def fetch_clien(limit: int = 40) -> list[dict]:
    res = get(CLIEN_URL)
    res.encoding = "utf-8"
    doc = lxml_html.fromstring(res.text)
    out: list[dict] = []
    for node in doc.xpath("//div[contains(@class,'symph_row')]"):
        classes = node.get("class") or ""
        # sold_out: 이미 팔린 글, hongbo/blocked: 광고·차단 글
        if any(word in classes for word in ("sold_out", "hongbo", "blocked")):
            continue
        subject = node.xpath(".//span[contains(@class,'list_subject')]")
        links = node.xpath(".//span[contains(@class,'list_subject')]/a[1]")
        if not subject or not links:
            continue
        link = links[0]
        title = subject[0].get("title") or link.text_content()
        title = re.sub(r"\s+", " ", html.unescape(title)).strip()
        href = link.get("href") or ""
        if not title or not href:
            continue
        price, shipping, note = _clien_price_shipping(title)
        if any(k in title for k in ("[스팀]", "[닌텐도", "e숍", "[에픽", "플레이스토어", "구글플레이")):
            shipping, note = "none", "디지털 코드"
        if price is None:
            continue  # 가격이 안 적힌 정보 글은 목록에서 뺀다
        # 제목 끝의 "7,650원 무료배송"은 가격 칸과 겹치므로 떼어 낸다.
        tail = re.search(
            r"\s*(?:\d{1,3}(?:,\d{3})+|\d+)\s*원\s*(?:[/,]?\s*(?:무료배송|무료|배송비[^)\]]*))?\s*$",
            title,
        )
        if tail:
            title = title[: tail.start()].strip(" -/·")
        url = href if href.startswith("http") else "https://www.clien.net" + href
        stamp = node.xpath(".//span[@class='timestamp']/text()")
        posted = None
        if stamp:
            raw = stamp[0].strip()
            if re.match(r"\d{4}-\d{2}-\d{2}", raw):
                posted = raw[:10] + "T" + (raw[11:19] or "00:00:00") + "+09:00"
        thumb = node.xpath(".//a[contains(@class,'list_thumbnail')]/img/@src")
        image = thumb[0] if thumb and thumb[0].startswith("http") else None
        out.append(
            {
                "id": make_id(url),
                "title": title,
                "price": price,
                "list_price": None,
                "discount_pct": None,
                "shipping": shipping,
                "shipping_note": note,
                "source": "국내핫딜",
                "source_name": "클리앙 알뜰구매",
                "url": url,
                "image": image,
                "expires_at": None,
                "posted_at": posted,
                "badge": None,
            }
        )
        if len(out) >= limit:
            break
    return out


# ---------------------------------------------------------------------------
# 3) 직구: 아이허브 한국몰 세일
# ---------------------------------------------------------------------------
IHERB_URL = "https://kr.iherb.com/deals"


def fetch_iherb(limit: int = 45) -> list[dict]:
    res = get(IHERB_URL, timeout=40)
    res.encoding = "utf-8"
    doc = lxml_html.fromstring(res.text)
    out: list[dict] = []
    seen: set[str] = set()
    for cell in doc.xpath("//div[contains(@class,'product-cell-container')]"):
        a = cell.xpath(".//a[contains(@class,'product-link')]")
        if not a:
            continue
        a = a[0]
        href = a.get("href") or ""
        if not href.startswith("http"):
            continue
        name_node = cell.xpath(".//div[contains(@class,'product-title')]")
        name = ""
        if name_node:
            name = name_node[0].get("content") or name_node[0].text_content()
        name = re.sub(r"\s+", " ", html.unescape(name)).strip()
        if not name:
            continue
        price = to_won(a.get("data-ga-discount-price"))
        if not price:
            continue
        if href in seen:
            continue
        seen.add(href)
        img = cell.xpath(".//span[contains(@class,'product-image')]//img/@src")
        image = img[0] if img else None
        if image and image.startswith("//"):
            image = "https:" + image

        list_price = None
        pct = None
        cart_node = cell.xpath(".//*[@data-cart-info]/@data-cart-info")
        cart = cart_node[0] if cart_node else a.get("data-cart-info")
        if cart:
            try:
                info = json.loads(html.unescape(cart))["lineItems"][0]
                list_price = to_won(str(info.get("listPrice", "")).replace("₩", "").replace(",", ""))
                pct = int(info.get("discountPercentage") or 0) or None
            except (ValueError, KeyError, IndexError):
                pass

        out.append(
            {
                "id": make_id(href),
                "title": name,
                "price": price,
                "list_price": list_price,
                "discount_pct": pct,
                "shipping": "conditional",
                "shipping_note": "4만원 이상 무료",
                "source": "직구",
                "source_name": "아이허브",
                "url": href,
                "image": image,
                "expires_at": None,
                "posted_at": None,
                "badge": None,
            }
        )
        if len(out) >= limit:
            break
    return out


# ---------------------------------------------------------------------------
# 저장
# ---------------------------------------------------------------------------
def log(msg: str) -> None:
    print(msg, file=sys.stderr)


def load_existing(path: Path) -> list[dict]:
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return []
    return data.get("deals") or []


def merge(existing: list[dict], fresh: list[dict]) -> list[dict]:
    now = datetime.now(KST).isoformat(timespec="seconds")
    by_id = {item["id"]: item for item in existing}
    for item in fresh:
        old = by_id.get(item["id"])
        if old:
            item["first_seen"] = old.get("first_seen") or now
        else:
            item["first_seen"] = now
        item["last_seen"] = now
        by_id[item["id"]] = item

    cutoff = datetime.now(KST) - timedelta(days=LAST_SEEN_DAYS)
    kept = []
    for item in by_id.values():
        try:
            last = datetime.fromisoformat(item.get("last_seen", ""))
        except ValueError:
            last = datetime.now(KST)
        if last >= cutoff:
            kept.append(item)

    kept.sort(key=lambda d: (d.get("posted_at") or d.get("first_seen") or ""), reverse=True)
    return kept


def summarize(deals: list[dict]) -> dict:
    counts: dict[str, int] = {}
    for d in deals:
        counts[d["source"]] = counts.get(d["source"], 0) + 1
    cats: dict[str, int] = {}
    for d in deals:
        cats[d["category"]] = cats.get(d["category"], 0) + 1
    prices = [d["price"] for d in deals if d.get("price")]
    return {
        "by_source": counts,
        "by_category": cats,
        "price_min": min(prices) if prices else None,
        "price_median": sorted(prices)[len(prices) // 2] if prices else None,
        "unit_priced": sum(1 for d in deals if d.get("unit_price_text")),
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="줍줍 수집기")
    ap.add_argument("--out", default=str(DATA_PATH))
    ap.add_argument("--source", choices=["all", "thirty", "clien", "iherb"], default="all")
    ap.add_argument("--limit", type=int, default=0, help="소스별 최대 수집 개수(0=기본값)")
    ap.add_argument("--dry-run", action="store_true", help="파일을 쓰지 않고 결과만 출력")
    args = ap.parse_args()

    plan = [
        ("thirty", "임박몰", lambda: fetch_thirtymall(args.limit or 85)),
        ("clien", "국내핫딜", lambda: fetch_clien(args.limit or 40)),
        ("iherb", "직구", lambda: fetch_iherb(args.limit or 25)),
    ]

    fresh: list[dict] = []
    failures: list[str] = []
    for key, label, fn in plan:
        if args.source not in ("all", key):
            continue
        try:
            got = fn()
            log(f"[{label}] {len(got)}개")
            fresh.extend(got)
        except Exception as exc:  # noqa: BLE001
            failures.append(f"{label}: {exc}")
            log(f"[{label}] 실패: {exc}")
        time.sleep(random.uniform(0.5, 1.5))

    classify_batch(fresh)

    out_path = Path(args.out)
    merged = merge(load_existing(out_path), fresh)
    add_unit_prices(merged)
    stats = summarize(merged)

    if args.dry_run:
        for item in fresh[:5]:
            log(
                json.dumps(
                    {k: item[k] for k in ("title", "price", "category", "unit_price_text")},
                    ensure_ascii=False,
                )
            )
        log(json.dumps(stats, ensure_ascii=False))
        log(f"합계 {len(fresh)}개 수집(저장 안 함)")
        return 0

    payload = {
        "version": 1,
        "updated_at": datetime.now(KST).isoformat(timespec="seconds"),
        "count": len(merged),
        "stats": stats,
        "failures": failures,
        "deals": merged,
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    log(f"저장: {out_path} · {len(merged)}개 · {json.dumps(stats['by_source'], ensure_ascii=False)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
