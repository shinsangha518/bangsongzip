# 방송집템 (bangsongzip.kr) — 정적 사이트 시안

TV·유튜브에 나온 생활·주방·가전·캠핑템의 **브랜드·모델명·확인 가격·가성비 대체 제품**을 정리하는 사이트입니다.
완성된 HTML을 그대로 올리는 정적 사이트(SSG)라, 네이버·구글·AI 검색이 페이지 소스만 읽어도 모든 표와 문장을 볼 수 있습니다.

## 폴더 구조

```
projects/bangsongzip/
├── build.py              # 사이트 생성기 (이 파일 하나로 전체 페이지 재생성)
├── data/items.json       # 아이템 데이터 (여기만 고치면 됨)
├── assets/style.css      # 디자인 (따뜻한 편집샵 톤, 반응형)
├── assets/og-cover.png   # OG 공유 이미지 (build.py가 자동 생성)
├── items/*.html          # 아이템 상세 페이지 17개 (자동 생성)
├── guides/*.html         # 프로그램·비교 모음 5개 (자동 생성 · /guides/)
├── index.html            # 홈: 상단 검색·카테고리/프로그램 필터·카드(대체템 가격 칩)·요약 표·모음 링크
├── about.html            # 사이트 소개 (AdSense 신뢰 페이지)
├── privacy.html          # 개인정보처리방침 (쿠키·제3자 광고 고지)
├── terms.html            # 이용약관 (정보 한계·제휴 고지·이미지 삭제 요청)
├── contact.html          # 문의 (AdSense 신뢰 페이지)
├── robots.txt            # Yeti·Googlebot·GPTBot·OAI-SearchBot·PerplexityBot·ClaudeBot 허용
├── sitemap.xml
├── rss.xml               # RSS 2.0 (아이템 + 가이드, build.py가 생성)
├── verify.py              # 루트 점검 실행 파일 (tools/verify.py를 그대로 실행)
├── tools/verify.py       # 생성 결과 자체 점검 (구조·JSON-LD·깨진 링크·표·메타 길이·개편 항목)
├── tools/ping_indexnow.py # IndexNow 색인 통보 (sitemap.xml URL 전송)
├── {key}.txt             # IndexNow 키 파일 (32자리 hex, 내용 = 키)
├── tools/screenshot.py   # 미리보기 PNG 생성 (Playwright + Chrome for Testing)
└── preview_*.png         # 미리보기 스크린샷
```

## 배포 (GitHub Pages)

- 저장소: https://github.com/shinsangha518/bangsongzip (공개)
- **운영 주소: https://bangsongzip.kr/** (HTTPS, Enforce HTTPS 켬)
- Pages 설정: `main` 브랜치 `/` (root), Custom domain `bangsongzip.kr`(저장소 루트 `CNAME` 파일), `main`에 푸시하면 1분 안에 자동 반영됩니다.
- `https://shinsangha518.github.io/bangsongzip/` 도 같은 내용을 서빙하는 GitHub 기본 주소입니다(색인 방지는 canonical이 `bangsongzip.kr`을 가리키는 것으로 처리).

```bash
cd projects/bangsongzip
python3 build.py && python3 verify.py
git add -A && git commit -m "아이템 추가" && git push
```

공개 저장소이므로 `domain/`(도메인 주문서 PDF), `preview_*.png`, `.cache/`는 `.gitignore`로 제외되어 있습니다. 커밋 작성자는 `bangsongzip <367860213+shinsangha518@users.noreply.github.com>`로 고정해 개인 메일이 이력에 남지 않습니다.

## 빌드·점검

```bash
cd projects/bangsongzip
python3 build.py          # 전체 페이지 + sitemap/rss/robots/OG 이미지 재생성
python3 verify.py         # 점검 (실패 시 종료 코드 1 · tools/verify.py와 동일)
```

`build.py`는 빌드할 때 `title` 40자·`description` 80자 초과, 표/직답/FAQ 누락, https가 아닌 링크를 경고로 알려 줍니다.

## 프로그램·비교 모음 (`/guides/`)

`python3 build.py`를 실행하면 `guides/` 아래 모음 페이지 5개가 함께 만들어집니다.

| 파일 | 내용 |
| --- | --- |
| `guides/index.html` | 모음 허브 — 프로그램별 정리와 가격 비교로 들어가는 목차 |
| `guides/nahonsan.html` | 나 혼자 산다 출연진 주방·가전·캠핑·생활템 |
| `guides/jeonchamsi.html` | 전지적 참견 시점 화제 주방·가전·캠핑템 |
| `guides/choihwajung-youtube.html` | 최화정 유튜브 추천 생활·주방템 |
| `guides/value-alternatives.html` | 고가템 vs 대체템 가격 비교표 |

프로그램 페이지는 `data/items.json`의 `program` 값으로 아이템을 자동으로 모으고, 비교표의 대체템·가격은 `build.py`의 `VALUE_PAIRS`에 적어 둡니다. 아이템을 추가하면 표·가격 순위·사이트맵이 함께 갱신됩니다. 모든 모음 페이지는 `CollectionPage`+`ItemList`+`BreadcrumbList`+`FAQPage` 구조화 데이터를 넣고, `tools/verify.py`가 제목 40자·요약 80자·표·깨진 링크를 검사합니다.

## IndexNow (색인 통보)

```bash
python3 tools/ping_indexnow.py --dry-run   # 전송 없이 확인
python3 tools/ping_indexnow.py             # sitemap.xml 전체 URL 전송
```

키는 저장소 루트의 `{32자리 hex}.txt` 파일이고 내용은 키 문자열 그대로입니다(`https://bangsongzip.kr/{key}.txt`로 200이 떠야 함). 키 파일은 커밋해서 공개합니다. IndexNow는 네이버·빙·얀덱스 등 참여 검색엔진에만 반영되고 구글은 참여하지 않습니다.

## 아이템 추가 방법

`data/items.json`의 `items` 배열에 객체 하나를 추가하고 `python3 build.py`를 실행하면
상세 페이지·홈 카드·요약 표·sitemap·RSS가 한 번에 갱신됩니다.

꼭 채우는 필드:

| 필드 | 설명 |
| --- | --- |
| `slug` | URL(`/items/{slug}.html`)이 되므로 영문 소문자·하이픈 |
| `h1` | 질문형 제목 (예: "나 혼자 산다 김신영 롤팬, 브랜드와 가격은?") |
| `title` / `description` | 검색 결과에 나가는 제목(40자 이내)·요약(80자 이내) |
| `lede` | h1 바로 아래 **한 문장 직답** |
| `sections` | `h2`(질문형) + `answer`(한 문장 직답) + `paras`/`bullets`/`table` |
| `links` | 첫 번째 링크가 대표 CTA. `kind`: `product`(상품 페이지) / `search`(검색 결과) / `retail`(다른 판매처) |
| `hero_cta` | (선택) 가격 박스 대표 CTA를 문구·링크로 덮어쓴다. 품절·비제휴 상품을 살 수 있는 대안으로 보낼 때 사용 — `label`·`url`·`note` |
| `alternative` | 비교표의 대체템(`name`·`url`·`note`). 가격은 비교표의 `가격` 행에서 읽어 버튼 문구에 쓴다 |
| `price_note` | 가격 확인 날짜와 정가·할인가를 반드시 함께 |
| `evidence` | 근거 자료 링크 (방송 정리 글, 판매처, 제조사) |
| `faq` | 질문/답 2개 이상 (FAQPage 구조화 데이터로도 출력) |

## 페이지에 이미 들어 있는 것

- 모든 페이지: 고유 `title`·`meta description`·`rel=canonical`·OG 태그·`og:image`
- 구조화 데이터: 홈 `WebSite`+`ItemList`, 아이템 `Article`+`BreadcrumbList`+`FAQPage`, 모음 `CollectionPage`+`ItemList`+`BreadcrumbList`+`FAQPage`
  - `Product`/`Offer`는 쓰지 않는다(직접 파는 쇼핑몰이 아니라 정보·비교 페이지라 서치콘솔 제품 스니펫·판매자 목록 경고를 만들고, 없는 리뷰·평점·배송·반품 정책을 요구받는다).
- 아이템 페이지: 첫 구매 CTA **위**의 제휴 고지(쿠팡 파트너스), 목차, 질문형 h2 + 직답, 실제 `<table>`, 출처 목록, 관련 아이템, 비교표 아래 2버튼 CTA(`원본 가격 보기 (109,800원)` / `약 5만 원 아끼는 대안 보기 (58,650원)`)
- 모든 페이지 목자: 사이트 소개 · 개인정보처리방침 · 이용약관 · 문의하기 (AdSense 심사용 필수 4종)
- 홈: 검색창·카테고리/프로그램 칩(JS는 필터만 담당, 카드 전체는 HTML에 존재), 전체 요약 표, 검색 결과 0건일 때 추천 3개가 들어간 빈 상태 안내
- 아이템 상세: 대표 이미지 `fetchpriority="high"`(모바일 LCP), 모바일(≤720px) 하단 구매 바(`실시간 가격 확인` · `대안 보기` · × 닫기)
- GA4 클릭 이벤트: `click_original_product` · `click_alternative_product`(assets/cta.js), `click_share`(assets/share.js)
- 광고 자리: 없음. AdSense 승인 전까지 빈 광고 박스를 두지 않는다

## 발행 전에 해야 할 일 (사람 손이 필요한 부분)

1. **도메인·호스팅**: `bangsongzip.kr` 연결 후 `projects/bangsongzip/` 전체를 웹 루트에 업로드(또는 Netlify·Cloudflare Pages에 폴더째 배포). `https` 필수. GitHub Pages로 먼저 공개해 둔 상태이며, 도메인을 붙일 때는 저장소 Settings → Pages → Custom domain에 `bangsongzip.kr`을 넣고 가비아 DNS에 CNAME(`shinsangha518.github.io`)을 추가하면 됩니다.
2. **AdSense**: 사이트 심사 신청 → 승인 후 `build.py`의 아이템 페이지 템플릿(본문 위·관련 아이템 위)에 광고 단위 코드를 넣고, `head_block()`에 애드센스 스크립트와 `ads.txt` 추가. (현재는 광고 코드도, 빈 광고 박스도 없음 — 심사 전 상태)
3. **쿠팡 파트너스**: 가입 후 링크를 실제 제휴 링크(`link.coupang.com/a/...`)로 교체. 현재 `kind: product` 항목은 쿠팡 상품 페이지, `kind: search` 항목은 쿠팡 검색 결과 주소를 그대로 넣어 두었습니다. 간편 링크를 받으면 `data/affiliate-links.json`의 빈 값에 채우고 `python3 tools/apply_affiliate_links.py data/affiliate-links.json` → `python3 build.py` → `python3 tools/check_affiliate_links.py` 순으로 실행하면 `links`가 한 번에 교체·검증됩니다.
4. **문의 메일**: `data/items.json`의 `contact_email`을 실제 수신 주소로 변경 (현재 `contact@bangsongzip.kr`은 도메인 연결 전 임시값).
5. **가격 재확인**: 모든 가격은 2026-12-11 확인 기준입니다. 발행 시점에 다시 확인하고 `price_note` 날짜를 갱신하세요.
6. **네이버 서치어드바이저·구글 서치콘솔**: 사이트 등록 후 `sitemap.xml`·`rss.xml` 제출. 네이버는 RSS 제출도 함께.

## 정보 정확성 원칙 (지킨 것)

- 방송에 나온 제품은 **방송 회차 + 방송 직후 정리 글 + 판매처 모델명**을 대조해 특정했습니다.
- 확인되지 않은 값은 표에 "확인 필요"로 적었습니다. 예: 알텐바흐 저압 냄비의 식기세척기 사용 여부.
- 상품 페이지 주소가 확인된 5개 아이템은 실제 쿠팡 상품 URL을, 나머지(캅카·트루쿡)는 쿠팡 **검색** 주소를 넣었습니다. 검색 주소는 같은 검색어로 실제 결과가 나오는 주소이며, 상품 페이지 ID를 확인하면 `links`에서 교체하면 됩니다.
- 다이소 선글라스·놋향 전골판은 2026-12-11 확인 시점 품절이라 `availability: SoldOut`으로 두고, 가격 박스에는 `품절` 배지를 남기면서 대표 CTA는 지금 구매 가능한 쿠팡 대안(`hero_cta`)으로 보냂니다.

## 미리보기 다시 만들기

```bash
LD_LIBRARY_PATH=/workspace/.cache/cft/libs/usr/lib/x86_64-linux-gnu \
python3 tools/screenshot.py
```

Playwright의 기본 브라우저 다운로드가 막혀 있어, Chrome for Testing(`chrome-headless-shell`)을 직접 내려받아
`CHROME_PATH`(기본값 `/workspace/.cache/cft/...`)로 실행하도록 해 두었습니다. 브라우저가 없는 환경에서는
사이트 루트에서 `python3 -m http.server`로 띄워 확인하면 됩니다. 홈 링크가 `/`(루트 기준)라서 `index.html`을
파일로 직접 열면 홈 링크가 동작하지 않습니다.

## 2026-12 개편 메모 (전환 구조·데이터·SEO)

- **상세 상단**: 제목·리드 아래에 `원본 vs 대체 · 3줄 요약`(`.vs-summary`)과 분리된 CTA 버튼(`.vs-actions`)을 둡니다. 3번째 줄 문장은 `items.json`의 `alt_note`입니다.
- **버튼 카피**: 원상품은 `쿠팡 현재가 확인 · 109,800원`, 대체템은 `약 5만 원 아끼는 대체템 보기`처럼 가격·절약액을 붙입니다. 절약액은 `alternative` 비교표의 `가격` 행에서 읽은 값으로만 계산하고, 대체템이 더 비싸면 절약 문구를 만들지 않습니다.
- **목차**: 상세 목차는 `<details class="toc">`로 기본 접힘입니다.
- **본문 끝 CTA**: `.end-cta`로 같은 두 버튼을 한 번 더 노출합니다.
- **모바일(≤768px)**: 스크롤하면 하단에 `[원상품 | 대체템]` 고정 바(`.sticky-cta`)가 나타납니다. `env(safe-area-inset-bottom)`와 `body.has-sticky` padding을 함께 씁니다.
- **홈**: 검색창을 히어로 상단(`.hero-search`)으로 옮기고, 카드에는 `대체템 58,650원 · 약 5만 1,000원 절약` 칩(`.card-alt`)을 붙입니다.
- **GA4**: CTA 클릭은 `click_original_product` / `click_alternative_product` 두 이벤트로 나뉘고, `placement`(hero·comparison·end·sticky)와 `item_slug`를 함께 보냅니다(`assets/cta.js`). GA4 속성에 등록된 이벤트 이름과 일치시켰습니다(2026-12-27).
- **RSS**: `rss.xml`은 최근 추가 아이템(역순) + 모음 5개를 담습니다. 네이버 서치어드바이저에 `https://bangsongzip.kr/rss.xml`로 제출하면 됩니다.
- **대체템 없는 아이템**(코베아 엑스온, 다이소 캣아이, 라비킷 캡슐표백제): 3줄 요약에 `확인된 대체템 없음`으로 적고, 원상품 버튼 하나만 둡니다. 라비킷은 세탁세제를 대체템으로 묶지 않았습니다(용도 불일치).
- **발송 전 점검**: `python3 build.py && python3 verify.py`. Playwright 검수 스크립트는 별도 QA 산출물로만 쓰고 저장소에는 넣지 않습니다.

## 2026-12-13 보완 (서치콘솔 구조화 데이터·GA4 홈 경로)

- **구조화 데이터**: 아이템 페이지의 `Product`+`Offer`를 없애고 `Article` 중심으로 정리했습니다(서치콘솔 제품 스니펫 `review`·`aggregateRating`, 판매자 목록 `category`·`shippingDetails`·`hasMerchantReturnPolicy`·`validFrom` 경고 6건 원천 제거). 리뷰·평점·배송·반품 정책은 사실이 아니므로 넣지 않았습니다. `tools/verify.py`가 `Product`/`Offer`가 다시 들어오면 실패시킵니다.
- **홈 링크 `/` 통일**: 헤더·메뉴·브레드크럼·backlink의 `index.html`/`../index.html`을 모두 `/`로 바꿨습니다(본문 내 `index.html` 링크 0건). 배포가 도메인 루트(GitHub Pages + `CNAME`)라 `/`가 곧 홈입니다.
- **GA4 경로 정규화**: `GA4_SNIPPET`이 `/index.html`(하위 폴더 포함)을 `/`(또는 `/guides/`)로 바꿔 `page_path`·`page_location`을 넘기고, gtag 실행 전에 `history.replaceState`로 주소 경로도 정리합니다(config의 `page_location`만으로는 GA4 기본 `page_view`의 문서 주소가 바뀌지 않아 함께 넣었습니다).
