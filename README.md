# 줍줍

임박몰, 핫딜 게시판, 해외직구에 올라온 특가를 한곳에 모아 카테고리별로 보여주는 웹앱입니다.
임박 상품 위주라서 하루에 몇 번씩 자동으로 다시 긁어옵니다.

- 화면: https://jennie-yoon.github.io/jupjup/ (휴대폰에서 열고 홈 화면에 추가하면 앱처럼 뜹니다)
- 데이터: [data/deals.json](data/deals.json)

![줍줍 화면](docs/preview.png)

## 지금 되는 것

- 세 곳에서 실제 상품을 긁어와 `data/deals.json`에 저장
- 제목 키워드로 카테고리 자동 분류 (식재료 / 간식·음료 / 생활·주방 / 뷰티·위생 / 건강·영양제 / 반려동물 / IT·가전 / 기타)
- 카테고리 탭, 출처 필터, 검색, 정렬(최신순·낮은가격순·할인율 높은순), 무료배송만·1만원 이하 빠른 필터
- 상품명에 적힌 용량·수량으로 단가를 계산해 카드에 표시(`100g당 1,020원`, `1포당 672원`, `1정당 463원`처럼)
- 배송비 표시(무료배송 / 배송비 별도 / 조건부 / 확인 필요), 소비기한이 있으면 같이 표시
- GitHub Actions로 하루 4번 자동 갱신 후 자동 커밋
- GitHub Pages로 배포, PWA manifest 포함(홈 화면 추가 가능)

## 폴더

```
index.html                 화면 뼈대
style.css                  스타일
app.js                     목록 불러오기·필터·정렬·렌더링
manifest.json              PWA 설정
icons/                     앱 아이콘
data/deals.json            수집 결과(자동 갱신)
scripts/scrape_deals.py    수집기 + 카테고리 분류
scripts/make_icons.py      아이콘 다시 만들 때만
.github/workflows/update-deals.yml   자동 갱신
CLAUDE.md                  다음에 이어서 작업할 때 읽는 문서
```

## 수집기

```bash
pip install -r requirements.txt
python3 scripts/scrape_deals.py                # 세 곳 모두 긁어서 저장
python3 scripts/scrape_deals.py --dry-run      # 저장 없이 결과만 보기
python3 scripts/scrape_deals.py --source clien # 한 곳만
python3 scripts/scrape_deals.py --limit 10     # 소스별 개수 제한
```

소스별로 실패해도 나머지는 그대로 저장되고, 실패한 소스는 `data/deals.json`의 `failures`에 남습니다.

| 소스 | 사이트 | 가져오는 것 | 방식 |
| --- | --- | --- | --- |
| 임박몰 | 떠리몰 | 기한 임박특가 기획전 + 최근 등록 상품 85개 | NHN커머스 상품 API(프론트에서 쓰는 공개 clientId) |
| 국내핫딜 | 클리앙 알뜰구매 | 게시판 1페이지의 가격 있는 글 | HTML 파싱 |
| 직구 | 아이허브 한국몰 | 세일 목록 25개 | HTML 파싱 |

접속이 막혀서 뺀 곳: 알리익스프레스(봇 차단), 뽐뿌(403), 에펨코리아(430), 알구몬(403), 이유몰(응답 없음).

## 카테고리 분류

`scripts/scrape_deals.py`의 `KEYWORDS` 사전으로 제목을 훑어 점수를 매기고 가장 높은 카테고리를 붙입니다.
키워드가 길수록 점수가 커서 "닭가슴살"이 "닭"보다 세게 잡힙니다. 맞는 게 없으면 기타.

`건강·영양제`는 비타민·유산균·프로바이오틱스·오메가3·콜라겐·홍삼 같은 영양제와, 아이허브·건강기능식 브랜드 상품이
모이도록 잡았습니다. `캡슐`·`소프트젤`처럼 제형 키워드도 넣었는데, 커피 캡슐이 끌려가지 않게 `간식·음료` 쪽에
`캡슐커피`·`네스프레소`·`에스프레소`·`돌체구스토`·`버츄오`를 같이 넣어 두었습니다. 옷·잡화·게임 코드는 그대로 기타로 들어갑니다.

카테고리를 늘리려면 `CATEGORIES`, `CATEGORY_ORDER`, `KEYWORDS`를 같이 고치고,
화면의 `app.js`에 있는 `CATEGORIES` 배열도 같이 고쳐야 합니다.

LLM으로 분류를 바꾸려면 `classify_batch()` 하나만 갈아끼우면 됩니다. 수집 단계는 제목·가격·링크만 넘기고
분류 결과는 `category` 필드로 받는 구조라 나머지 코드는 손대지 않아도 됩니다.

## 데이터

`data/deals.json`

| 필드 | 설명 |
| --- | --- |
| `version` | 스키마 버전(지금은 1) |
| `updated_at` | 마지막 수집 시각 (KST, ISO) |
| `count` | 전체 상품 수 |
| `stats.by_source` / `stats.by_category` | 소스·카테고리별 개수 |
| `failures` | 이번에 실패한 소스와 이유(없으면 빈 배열) |
| `deals[]` | 상품 목록 |

`deals[]` 한 건:

```json
{
  "id": "a1b2c3d4e5f6",
  "title": "[이마트24상품] GEEK 라임향 사이다 페트 500ml x 24개 (1박스)",
  "price": 7990,
  "list_price": 36000,
  "discount_pct": 78,
  "shipping": "free",
  "shipping_note": "",
  "source": "임박몰",
  "source_name": "떠리몰",
  "category": "간식·음료",
  "url": "https://thirtymall.com/detail?id=137672454",
  "image": "https://thirtymall.cdn-nhncommerce.com/...webp",
  "expires_at": "2026-12-17",
  "posted_at": "2026-11-05T12:14:36+09:00",
  "badge": "기한 임박특가",
  "unit_price": 333,
  "unit_basis": "1개",
  "unit_price_text": "1개당 333원",
  "first_seen": "2026-12-13T17:40:00+09:00",
  "last_seen": "2026-12-13T17:40:00+09:00"
}
```

- `id`: 링크 주소의 해시. 같은 상품을 다시 긁어도 중복이 안 쌓입니다.
- `price`: 실제 판매가(원). 즉시할인을 뺀 값입니다.
- `shipping`: `free` | `paid` | `conditional` | `unknown`
- `posted_at`: 원본에 올라온 시각. 없으면 `null`.
- `unit_price` / `unit_basis` / `unit_price_text`: 상품명에서 읽은 수량·용량으로 계산한 단가. 기준은 `100g`·`100ml`·`1정`·`1포` 같은 문자열이고, 화면에는 `unit_price_text`를 그대로 씁니다. 수량 표기가 없거나 애매하면(고르는 상품, `1+1`, 여러 상품 묶음, `mg` 같은 함량) 계산하지 않고 `null`로 둡니다.
- `first_seen` / `last_seen`: 우리가 처음 본 시각과 마지막으로 본 시각. 10일 넘게 안 보이면 목록에서 빠집니다.

## 화면

`index.html`은 `data/deals.json`을 그대로 읽어서 그립니다. 서버 없이 정적 파일만으로 돌아갑니다.

로컬에서 보려면:

```bash
python3 -m http.server 8000
# http://localhost:8000
```

필터 상태는 주소 뒤 `#`에 남습니다(`#c=식재료&f=1`, `#o=discount`). 그 주소를 그대로 공유하면 같은 화면이 열립니다.

## 자동 갱신

`.github/workflows/update-deals.yml`이 하루 네 번 돕니다. 시작할 때 최대 25분을 랜덤으로 기다린 뒤
수집하고, `data/deals.json`이 바뀌었을 때만 커밋합니다. 저장소 → Actions 탭에서 `Run workflow`로 직접 돌릴 수도 있습니다.

이 워크플로 파일은 저장소 앱 권한 때문에 처음에 웹에서 직접 만들어야 했습니다. 같은 내용이
[docs/update-deals.yml](docs/update-deals.yml)에 있으니, 아직 `.github/workflows/`에 없다면 그 파일을 복사해 넣으면 됩니다.

## 배포

GitHub Pages(브랜치 `main`, 루트)로 올라갑니다. 정적 파일이라 빌드 과정은 없습니다.

## 알아둘 것

- 가격·배송비·재고는 각 사이트 기준이고 금방 바뀝니다. 화면에도 그렇게 적어 두었습니다.
- 수집은 하루 몇 번, 목록 1페이지만 봅니다. 사이트에 부담을 주지 않으려는 것이니 간격을 좁히지 마세요.
- 각 사이트 약관과 robots.txt를 확인하고 쓰는 개인용 프로젝트입니다. 재배포나 상업적 이용 전에는 직접 확인이 필요합니다.
