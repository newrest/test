# 문제 1 원인 분석 — 상품 목록이 점점 느려진다

코드는 고치지 않았다. 근거는 `docs/request-1.md` · `docs/rules-1.md` · `notes/problems.md` · `harness/CONTRACT-1.md` 「문제 기록」과 직접 읽은 코드다.

## 1. 요청을 따라가기 (주소 → 뷰 → 템플릿 → 모델)

| 단계 | 위치 | 하는 일 |
|---|---|---|
| 주소 | `catalog/urls.py:9` | `products/` → `views.product_list` |
| 뷰 | `catalog/views.py:29` | `Product.objects.filter(is_active=True).order_by("category__display_order", "name")` — 지연 쿼리셋이고 `select_related` · `prefetch_related`가 없다 |
| 뷰 | `catalog/views.py:31-34` | `?category=`가 있으면 `get_object_or_404(Category)` 1번 + 필터 |
| 뷰 | `catalog/views.py:37` · `9-13` | `category_nav()` 1번(종류별 판매 중 상품 수) |
| 템플릿 | `templates/catalog/product_list.html:5` | `products|length`가 쿼리셋을 한 번에 읽어 온다(1번). 이후 `for`는 그 결과를 쓴다 |
| 템플릿 | `product_list.html:20` | `product.category.name` — 행마다 종류를 따로 읽는다(1번) |
| 템플릿 → 모델 | `product_list.html:23` → `catalog/models.py:54` | `ingredient_names`: `self.ingredients.order_by("name")` — 행마다 쿼리(1번) |
| 템플릿 → 모델 | `product_list.html:24` → `models.py:62` | `stock_total`: `self.stocks.filter(store__is_open=True).aggregate(...)` — 행마다 쿼리(1번) |
| 템플릿 → 모델 | `product_list.html:27` → `models.py:68` | `rating_summary`: `self.reviews.filter(...).aggregate(...)` — 한 행에서 **두 번** 불린다(`== '리뷰 없음'` 비교와 값 출력). 프로퍼티라 캐시되지 않아 쿼리 2번 |

- 세션은 서명한 쿠키(`bakery/settings.py:31`)라 `catalog/context_processors.py`는 쿼리를 내지 않는다. 회원가 필터(`templatetags/member.py`)도 쿼리가 없다.

## 2. 1번 질문 — 왜 느린가 (N+1)

상품 한 줄을 그릴 때마다 쿼리가 5번 나간다: 종류 1 + 재료 1 + 재고 1 + 별점 2. 목록 전체에 붙는 고정 쿼리는 상품 목록 1 + `category_nav` 1(+ 종류 선택 시 `get_object_or_404` 1)이다.

코드에서 읽은 대로 계산한 값과 잰 값(`harness/CONTRACT-1.md` 재현 표, `measure-repro.json`):

| 화면 | 계산 | 계산값 | 잰 값 | 맞나 |
|---|---|---|---|---|
| 전체 | 600 × 5 + 2 | 3,002 | 3,002 | 맞음 |
| 식빵·하드빵 | 120 × 5 + 3 | 603 | 603 | 맞음 |
| 케이크 | 20 × 5 + 3 | 103 | 103 | 맞음 |

세 화면 모두 정확히 맞으므로 원인으로 본다. 쿼리 수가 상품 수에 비례하므로 시간도 비례해 늘어난다(27.4ms → 162.0ms → 779.7ms).

## 3. 2번 질문 — 고치는 방법 두 가지

공통 제약: 제약 1(한 화면에 모두, 페이지 나누기 없음) · 제약 2(화면 결과를 저장해 두지 않음)를 지킨다. 아래 두 방법 모두 요청 안에서만 미리 읽어 오는 방식이라 R7(다음 요청에 바로 반영)을 지킨다.

### 방법 A — 뷰에서 미리 읽어 오고(`select_related` · `prefetch_related`), 모델 프로퍼티가 읽어 온 값을 쓰게 한다 (추천)

- `catalog/views.py`: `select_related("category")` + `prefetch_related("ingredients", Prefetch("stocks", queryset=Stock.objects.select_related("store")), "reviews")`.
- `catalog/models.py`: `ingredient_names` · `stock_total` · `rating_summary`가 `.order_by()` · `.filter()` · `.aggregate()`(항상 DB를 다시 친다) 대신 `.all()`을 순회해 파이썬에서 정렬 · 걸러내기 · 합산한다. `.all()`은 미리 읽어 온 값이 있으면 그것을 쓰고, 없으면 지금처럼 쿼리 1번을 낸다.
- 템플릿은 그대로다. 같은 행에서 `rating_summary`가 두 번 불려도 이제 메모리에서 계산하므로 쿼리가 없다.
- 예상 쿼리: 상품(+종류 join) 1 + 재료 1 + 재고(+매장 join) 1 + 리뷰 1 + `category_nav` 1 = 5개(종류 선택 시 6개). 상품 수와 무관 → 재현 테스트 G1(8개 이하, 증가 0)을 만족한다. 추측: 계산이지 측정이 아니다 — 고친 뒤 `check.py 1 --label after`로 확인해야 한다.
- 바꾸는 파일 2개: `catalog/views.py` · `catalog/models.py`.
- 화면 값: 계산식은 그대로 옮긴다(재료 이름순 · 영업 매장 재고만 합 · 숨김 리뷰 제외 · `Decimal` + `ROUND_HALF_UP`). 이름순은 DB(SQLite 기본 정렬)와 파이썬 문자열 정렬이 모두 코드 포인트 순서라 같다(추측: 한글 완성형 글자 기준, 실제 데이터로 확인 필요).
- 주의: 리뷰 · 재고가 매우 많으면 행을 파이썬으로 읽어 오는 양이 늘지만, 지금은 쿼리 3,000번 대신 4번이라 이득이 훨씬 크다.

### 방법 B — 뷰에서 계산해서 가져온다(`annotate` + 서브쿼리) 

- `catalog/views.py`: 재고 합 · 리뷰 합 · 리뷰 수를 `annotate`(재고와 리뷰를 한 번에 join하면 행이 곱해지므로 `Subquery`로 따로 계산해야 한다)로 붙이고 재료는 `prefetch_related`.
- 프로퍼티 이름과 어노테이션 이름이 겹치면 오류가 나므로 다른 이름을 써야 하고, 그러면 `templates/catalog/product_list.html`이 새 이름을 읽도록 바뀐다. 재료는 여전히 모델 프로퍼티를 바꿔야 한다.
- 반올림 · 「리뷰 없음」 표시 등 R5 로직을 뷰 또는 템플릿 쪽에 다시 쓰게 되어 상세 화면 계산(`rating_summary`)과 두 벌이 된다.
- 바꾸는 파일 3개: `catalog/views.py` · `catalog/models.py` · `templates/catalog/product_list.html`.

### 비교

| | 방법 A | 방법 B |
|---|---|---|
| 바꾸는 파일 | 2개 | 3개 |
| 화면 값 위험 | 계산식을 파이썬으로 옮김 → R3 · R4 · R5 테스트로 지킨다 | 계산을 SQL로 새로 씀 + 템플릿 변경 → 같은 테스트로 지키되 변경 범위가 큼 |
| R5 계산 | 한 곳(`rating_summary`) | 목록용 · 상세용 두 벌 |
| 템플릿 변경 | 없음 | 있음 |

**추천: 방법 A.** 화면에 보이는 값과 템플릿을 그대로 두고 바꾸는 파일이 더 적다.

## 4. 3번 질문 — 영향 범위

| 바꿀 코드 | 영향을 받는 화면 · 기능 | 근거(쓰는 곳) |
|---|---|---|
| `catalog/views.py:product_list` | 상품 목록의 판매 중 상품만 보이기(R1), 종류 순서 → 상품명 가나다순 나열(R2), 종류 필터 | `urls.py:9`, `views.py:29-34` |
| `catalog/views.py:product_list` | 상품명을 누르면 상세로 가기(R6)는 같은 템플릿 줄이라 값이 안 바뀌는지 확인 대상 | `product_list.html:19` |
| `catalog/models.py:Product.ingredient_names` | 상품 목록의 주요 재료(R3) | `product_list.html:23` |
| `catalog/models.py:Product.stock_total` | 상품 목록의 재고 · 품절(R4) | `product_list.html:24` |
| `catalog/models.py:Product.rating_summary` | 상품 목록의 평균 별점 · 「리뷰 없음」 표시(R5) | `product_list.html:27`(2회) |
| `catalog/models.py:Product.rating_summary` | **상품 상세 리뷰 머리의 별점** — 목록과 같은 프로퍼티를 쓴다(미리 읽어 오지 않아도 지금처럼 동작해야 한다) | `templates/catalog/product_detail.html:21` |
| 요청 안에서 미리 읽어 오기 전반 | 재고 · 리뷰를 바꾼 뒤 다음 요청에 바로 보이기(R7) | 제약 2, `rules-1.md` R7 |

- 함께 영향받는 화면: 상품 목록(전체 · 종류별)과 상품 상세의 별점 줄. 홈(`views.home`)은 `category_nav()`만 쓰고 이 수정에서 바꾸지 않아 영향이 없다. 픽업 예약 화면(`reservations/views.py:21`)은 `Product`를 직접 읽지만 이 세 프로퍼티를 쓰지 않는다(`rating_summary` · `stock_total` · `ingredient_names` 검색 결과가 목록 · 상세 템플릿뿐).
- 같은 화면의 회원가 칸(`member_price`)은 다른 요청(요청 2)이라 건드리지 않는다.

## 4-1. 수정 파일을 정한 근거 — 쓰는 곳 검색 결과

| 검색어 | 나온 곳 | 뜻 |
|---|---|---|
| `ingredient_names` · `stock_total` · `rating_summary` | 정의 `catalog/models.py:52,60,66` / 사용 `product_list.html:23,24,27` · `product_detail.html:21` (그 밖에 없음) | 프로퍼티를 쓰는 화면은 목록과 상세뿐이다 |
| `product_list.html` · `views.product_list` | `catalog/views.py:40`(렌더) · `catalog/urls.py:9`(주소) | 목록 템플릿은 이 뷰 하나만 그린다. 뷰의 쿼리셋(`views.py:29`)이 미리 읽어 오기를 넣을 자리다 |
| `.stocks` · `.reviews` · `.ingredients` | `models.py:54,62,68`(프로퍼티) · `shop_views.py:24-26`(상세 뷰의 자체 쿼리) · `seeding.py:72,99,141` · `factories.py:48`(데이터 만들기) | 프로퍼티 밖에서 이 관계를 읽는 곳은 상세 뷰뿐이고 세 프로퍼티를 거치지 않는다 |
| `Product` (reservations · bakery · templates) | `reservations/views.py:21,32` · `reservations/models.py` 등 | 예약 화면은 `Product`의 이름 · 가격 선택에만 쓰고 세 프로퍼티는 부르지 않는다 |

- `views.py`를 고치는 이유: 쿼리셋이 만들어지는 곳이 여기뿐이다.
- `models.py`를 고치는 이유: 세 프로퍼티가 `.order_by()` · `.filter().aggregate()`로 매번 DB를 새로 치므로 미리 읽어 온 값을 무시한다. 뷰만 고치면 쿼리 수가 그대로다.
- 템플릿을 고치지 않는 이유: 프로퍼티 이름이 그대로라 바꿀 곳이 없다(방법 B는 이 이름이 달라져 템플릿까지 바뀐다).

## 5. 정리

- 수정 파일: `catalog/views.py` · `catalog/models.py`
- 건드리지 않을 파일: `templates/catalog/product_list.html` · `templates/catalog/product_detail.html` · `catalog/shop_views.py` · `catalog/templatetags/` · `catalog/seeding.py` · `bakery/` · `reservations/` 전체 · `harness/` · `docs/` · 테스트 도구
- 지킬 기능 후보: R1 · R2 · R3 · R4 · R5 · R6 · R7 + **상품 상세의 별점**(새 기능 — `notes/keep-1.md`에 아직 없다)
- `notes/keep-1.md`에는 예시 한 줄뿐이다. 위 기능(특히 상품 상세 별점)이 그 체크리스트에 있어야 테스트로 지킬 수 있다.
