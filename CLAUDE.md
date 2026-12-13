# CLAUDE.md

이 저장소는 '줍줍' — 임박·땡처리·가성비 딜을 모아 카테고리별로 보여주는 웹앱이다.
이 문서는 이어서 작업할 때 먼저 읽는 용도다. 코드 구조와 규칙, 손대는 순서를 적어 두었다.

## 0. 절대 규칙

- 개인정보를 넣지 않는다. 실명, 이메일, 전화번호, 주소, 학교·직장, 계정 아이디, 쿠키·토큰, 결제 정보 금지.
  코드·커밋 메시지·JSON·예시 데이터 전부 해당된다. 저장소는 공개다.
- 수집한 사이트의 가격을 지어내지 않는다. `data/deals.json`은 스크립트가 긁어온 값만 담는다.
  손으로 예시 상품을 채워 넣지 말고, 수집이 안 되면 `failures`에 이유를 남긴다.
- 새 사이트를 추가할 때는 그 사이트의 robots.txt와 이용약관을 먼저 본다. 요청은 하루 몇 번, 1페이지 수준으로 유지한다.

## 1. 구조

```
index.html              화면 뼈대. 필터·목록·푸터의 컨테이너만 있다.
style.css               모바일 우선. 720px 이상에서 카드가 2열이 된다.
app.js                  deals.json을 fetch해서 필터·정렬·렌더. 상태는 해시(#c=식재료&f=1)에 남는다.
manifest.json, icons/   PWA. 홈 화면 추가용.
data/deals.json         수집 결과. Actions가 갱신한다. 손으로 고치지 않는다.
scripts/scrape_deals.py 수집기 + 분류기. 이 파일 하나에 소스별 fetch 함수가 다 있다.
scripts/make_icons.py   아이콘 생성(거의 안 건드림).
.github/workflows/update-deals.yml  하루 4회 수집·커밋.
```

## 2. 수집기

`scripts/scrape_deals.py` 실행:

```bash
pip install -r requirements.txt
python3 scripts/scrape_deals.py --dry-run     # 저장 없이 확인
python3 scripts/scrape_deals.py               # data/deals.json 갱신
```

소스별 함수는 **같은 모양의 dict 리스트**를 돌려준다. 새 소스를 붙이려면

1. `fetch_<사이트>()` 함수를 만들고 아래 키를 채운다.

```python
{
  "id": make_id(url),          # 링크 주소 해시. 중복 제거 기준
  "title": "...",             # 상품명(정리된 상태)
  "price": 7990,              # 실제 판매가(원). 모르면 None
  "list_price": 36000,        # 할인 전 가격. 없으면 None
  "discount_pct": 78,         # 할인율(%). 없으면 None
  "shipping": "free",         # free | paid | conditional | unknown
  "shipping_note": "",        # "묶음배송", "4만원 이상 무료" 같은 짧은 설명
  "source": "임박몰",          # 임박몰 | 국내핫딜 | 직구 중 하나
  "source_name": "떠리몰",     # 화면 배지에 그대로 나가는 이름
  "url": "https://...",       # 상품 원본 링크
  "image": "https://...",     # 없으면 None
  "expires_at": "2026-12-17", # 소비기한. 없으면 None
  "posted_at": "2026-11-05T12:14:36+09:00",  # 원본 등록 시각. 없으면 None
  "badge": "기한 임박특가",     # 기획전 이름 같은 짧은 꼬리표. 없으면 None
}
```

2. `main()`의 `plan` 목록에 `("키", "라벨", lambda: fetch_...)`를 추가한다.
3. `app.js`의 `SOURCES` 배열에 필터 항목을 추가한다(출처 배지 색은 `style.css`의 `.badge.src-*`).

주의:

- `id`가 같으면 같은 상품으로 본다. 링크에 세션 파라미터가 붙는 사이트는 파라미터를 떼고 해시한다.
- `html` 모듈의 `unescape`는 lxml이 이미 푼 엔티티를 한 번 더 풀 수 있으니 중복 적용을 조심한다.
- 요청 사이에 `time.sleep`을 넣어 둔 이유가 있다. 지우지 않는다.

### 지금 소스

| 키 | 사이트 | 비고 |
| --- | --- | --- |
| thirty | 떠리몰 | `shop-api.e-ncp.com` 상품 API. 헤더의 `clientId`는 프론트 번들에 박힌 공개 값이다(인증 토큰 아님). 기획전 번호는 `THIRTY_EVENTS`에 있다. |
| clien | 클리앙 알뜰구매 | HTML 파싱. `sold_out`·광고·차단 글은 건너뛰고 가격이 적힌 글만 담는다. robots가 `?` 붙은 주소를 막아서 1페이지만 본다. |
| iherb | 아이허브 한국몰 | 세일 목록 HTML 파싱. 가격은 `data-ga-discount-price`, 정가는 장바구니 버튼의 `data-cart-info` JSON에서 뽑는다. |

막힌 곳(다시 시도하지 말 것): 알리익스프레스(봇 차단 페이지), 뽐뿌(403), 에펨코리아(430), 알구몬(403), 이유몰(응답 없음), 지마켓·쿠팡·네이버쇼핑(403~405).

## 3. 분류기

- `KEYWORDS`(카테고리별 키워드) → `classify()`가 점수 합산 → `classify_batch()`가 `category`를 채운다.
- 카테고리는 `식재료 / 간식·음료 / 생활·주방 / 뷰티·위생 / 건강·영양제 / 반려동물 / IT·가전 / 기타` 여덟 개다.
  카테고리를 늘리면 `CATEGORIES`·`CATEGORY_ORDER`·`KEYWORDS`와 `app.js`의 `CATEGORIES`를 같이 고친다(문서·README도).
- `건강·영양제`는 영양제·건강기능식 키워드(비타민, 유산균, 프로바이오틱스, 오메가3, 콜라겐, 홍삼, 콘드로이친 등)와
  제형 키워드(`캡슐`·`소프트젤`·`타블렛`)로 잡는다. `캡슐`은 커피 캡슐을 끌어오기 쉬워서 `간식·음료`에
  `캡슐커피`·`네스프레소`·`에스프레소`·`돌체구스토`·`버츄오`를 함께 두었다. 이 두 묶음은 같이 손본다.
- 점수는 `1 + 키워드 길이 * 0.15`. 짧은 키워드가 긴 키워드를 이기지 않게 하려는 장치다.
- 한 글자 키워드는 오탐이 잘 난다. `바`, `차`, `배`, `캔`, `독`, `박스`를 넣었다가 뺀 이력이 있으니 다시 넣지 말 것.
  (예: `바`를 넣으면 "프로바이오틱"이 간식으로, `배`를 넣으면 "무료배송"이 식재료로 간다.)
- LLM 분류로 바꿀 때는 `classify_batch()`만 교체한다. 실패하면 키워드 분류로 떨어지게 두고,
  배치 크기와 타임아웃을 정해 둔다. API 키는 절대 저장소에 넣지 않고 Actions secret으로 받는다.

## 4. 화면

- 카드 하나 = `cardHtml()`. 배지·가격·배송·링크 순서를 유지한다.
- 카테고리 탭은 `app.js`의 `CATEGORIES` 순서를 따른다. 휴대폰에서 탭 줄이 가로로 넘쳐 뒤쪽이 가려지므로
  `건강·영양제`는 `전체` 바로 뒤에 두었다. 순서를 바꿀 때는 좁은 화면(375~430px)에서 새 탭이 보이는지 확인한다.
- 배송 표시는 `shipBadge()` 하나만 고치면 카드 전체에 반영된다.
- 필터 상태는 `state` 객체에 모으고 `writeHash()`로 주소에 남긴다. 새 필터를 넣으면 `applyFromHash()`도 같이 고친다.
- 목록은 30개씩 잘라 그리고 "더 보기"로 늘린다. 한 번에 다 그리지 말 것(휴대폰에서 버벅인다).
- 카피 톤: 담백한 한국어. "~를 만나보세요", "스마트 큐레이션", "최고의", "혁신" 같은 말 쓰지 않는다.
  상품명은 원본 그대로 두고, 안내 문구만 짧게 쓴다.

## 5. 확인할 것

수집기를 고쳤으면:

```bash
python3 scripts/scrape_deals.py --dry-run          # 소스별 개수와 실패 확인
python3 scripts/scrape_deals.py                    # 저장
python3 -c "import json;d=json.load(open('data/deals.json'));print(d['count'],d['stats'],d['failures'])"
```

화면을 고쳤으면 로컬 서버로 열어서 확인한다.

```bash
python3 -m http.server 8000   # http://localhost:8000
```

- 카드가 2열로 깨지지 않는지(560px 근처)
- 필터 조합(카테고리 + 출처 + 무료배송만 + 검색)에서 결과 개수와 "더 보기"가 맞는지
- 이미지 없는 상품이 빈칸으로 뜨지 않는지

## 6. 배포

- `main` 브랜치 루트가 그대로 Pages에 올라간다. 빌드 없음.
- 자동 갱신 워크플로 원본은 `docs/update-deals.yml`에도 있다. `.github/workflows/`에 파일이 없으면 그 내용을 거기에 넣으면 된다(저장소 앱 권한 때문에 처음 한 번은 웹에서 만들어야 했다).
- 수집 결과는 Actions가 커밋한다. 사람이 `data/deals.json`을 커밋하지 않는다.
- Actions는 하루 4회, 시작 시 최대 25분 랜덤 지연. 시각을 정각으로 바꾸지 말 것.
