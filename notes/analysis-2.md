# 문제 2 원인 분석 — 골드 회원 금액이 화면마다 다르다

코드는 고치지 않았다. 문제 2 담당 서브에이전트(`analyze-cause`)의 분석 메모를 메인 대화가 옮겨 적었다. 코드 줄은 메인이 다시 열어 확인했다(`shop_views.py:17-19,70,92` · `member.py:16-18` · `header_extra.html:11` · `settings.py:69`).

## 1. 자료
`docs/request-2.md` · `docs/rules-2.md`(P1~P4 · 제약 1~4) · `notes/problems.md` 「요청 2」 · `harness/CONTRACT-2.md` 「문제 기록」 재현 표 · `harness/results/2/measure-repro.json` · `notes/keep-2.md`.
사람이 본 것: 호두 깜빠뉴(정가 4,350원) 상세 3,910원, 장바구니 단가 3,920원. 재현 측정: 목록 3,910 · 상세 3,910 · 장바구니 3,920 / 7,840 · 주문 7,820 · 배너 「골드 회원 10% 할인」. 15%로 덮어쓰면 목록 · 상세만 따라간다(2/5).

## 2. 코드 따라가기 (주소 → 뷰 → 템플릿 → 계산)
| 화면 | 주소 | 뷰 | 템플릿 | 회원가 계산 |
|---|---|---|---|---|
| 목록 | `catalog/urls.py:9` | `catalog/views.py:product_list` | `templates/catalog/product_list.html:22` | 필터 `catalog/templatetags/member.py:14-18` — 설정을 읽는다(:16), 10원 버림(:18) |
| 상세 | `catalog/urls.py:10` | `catalog/shop_views.py:14-28` | `templates/catalog/product_detail.html:9` | 뷰 안에서 설정을 읽고(:17) 10원 버림(:19) |
| 장바구니 | `catalog/urls.py:12` | `catalog/shop_views.py:59-75` | `templates/catalog/cart.html:13-20` | 뷰 안, 설정을 읽지 않고 `0.9`(:70), ROUND_HALF_UP |
| 주문 완료 | `catalog/urls.py:15-16` | `catalog/shop_views.py:78-106` | `templates/catalog/order_complete.html:12-19` | 주문 생성 때 계산해 저장(:92), 설정을 읽지 않고 `0.9` |
| 헤더 배너 | 모든 화면 | (없음) | `templates/partials/header_extra.html:11`(`base.html:57`이 포함) | 글자를 직접 적음 |

템플릿(cart · order_complete · product_detail · product_list)은 값을 `won` 필터로 찍을 뿐 계산하지 않는다.

## 3. 원인 후보를 잰 숫자로 거르기
- 후보 1: 장바구니가 `0.9`를 쓰고 10원 단위 **반올림**한다(`shop_views.py:70`). 계산: 4350 × 0.9 = 3915.0(부동소수 오차 약 1e-13 < 간격의 절반 → 정확히 3915.0) → `Decimal(3915.0).quantize(Decimal("1E1"), ROUND_HALF_UP)` = 3,920 → 합계 3,920 × 2 = 7,840. 측정 3,920 / 7,840과 일치. 원인으로 채택.
- 같은 계산에서 상세: 4350 × 90 // 100 = 3915 → 3915 − 3915 % 10 = 3,910. 측정 3,910과 일치.
- 주문: `int(3915.0) // 10 * 10` = 3,910, × 2 = 7,820. 측정 7,820과 일치(주문은 버림이라 규칙값, 하지만 `0.9` 직접 기록이라 설정을 따르지 않는다).
- 목록: 상세와 같은 식(`member.py:17-18`) = 3,910. 측정과 일치.
- 15% 측정(목록 · 상세만 따라감)과도 일치: 설정을 읽는 곳이 `member.py:16` · `shop_views.py:17` 둘뿐이다.
- 기각한 후보: 템플릿의 `won` 필터 · 세션 등급 처리 · 상품 데이터(가격이 다르지 않다). 금액을 계산하지 않고 값만 찍는다.
- 추측: 4350 × 0.9 = 정확히 3915.0은 손계산(오차 크기 비교)으로 확인했고 측정 3,920이 받친다. 실행해 본 것은 아니다.

## 4. 원인
회원가 계산이 네 곳에 복제돼 있고 서로 다르다.
1. 설정(`MEMBER_DISCOUNT_RATES`)을 읽는 곳은 목록 필터(`member.py:16`)와 상세 뷰(`shop_views.py:17`) 둘뿐이다.
2. 장바구니(`shop_views.py:70`)는 `0.9`를 직접 적고 끝자리를 **반올림**(ROUND_HALF_UP)한다. 규칙 P2는 **버림**이다. 그래서 3,915가 3,920이 된다.
3. 주문(`shop_views.py:92`)은 `0.9`를 직접 적는다. 버림이라 지금 값은 맞지만 설정을 따르지 않는다.
4. 배너(`header_extra.html:11`)는 「10%」 글자를 직접 적었다.

제약 2(화면 코드에 숫자 · 끝자리 규칙을 직접 적지 않는다)를 장바구니 · 주문 · 배너가 어기고, 상세 뷰(`shop_views.py:19`)도 끝자리 규칙을 직접 적었다.

## 5. 15%로 바꾸려면 몇 곳인가
- 설정 1곳: `bakery/settings.py:69`(운영팀이 바꾼다 — 제약 3, 개발에서 바꾸지 않는다).
- 설정을 따라가는 곳(2): 목록 `member.py:16` · 상세 `shop_views.py:17`.
- 따로 고쳐야 하는 곳(3): 장바구니 `shop_views.py:70` · 주문 `shop_views.py:92` · 배너 `header_extra.html:11`.
- 끝자리 처리(10원 미만 버림) 사본 4개: `member.py:18` · `shop_views.py:19` · `:70`(반올림이라 규칙과 다름) · `:92`. 숫자만 `0.85`로 바꿔도 장바구니 끝자리는 틀리므로 숫자만 바꾸는 수정은 불충분하다.
- 하네스 현황(`harness/problems/p2_member_price.py`의 G2 잣대): 설정 참조 2곳(`shop_views.py:17`, `member.py:16`), 하드코딩 3곳(`shop_views.py:70` · `:92`, `header_extra.html:11`). 고친 뒤 목표는 참조 1곳 · 하드코딩 0곳.

## 6. 고칠 방법 비교
| | 방법 A (추천) | 방법 B |
|---|---|---|
| 내용 | `member.py`의 `member_price`를 유일한 계산 자리로 삼는다. 상세 · 장바구니 · 주문이 그 함수를 부르고, 같은 파일에 할인율 필터를 더해 배너가 읽는다 | 새 `catalog/pricing.py`에 계산 · 할인율을 옮기고 필터 · 뷰 · 컨텍스트 프로세서 · 배너가 모두 거기를 부른다 |
| 바꾸는 파일 | 3개 (`shop_views.py` · `member.py` · `header_extra.html`) | 새 파일 1 + 수정 4 (`shop_views.py` · `member.py` · `context_processors.py`(공용) · `header_extra.html`) |
| 화면 값 위험 | 장바구니만 3,920 → 3,910(규칙값). 나머지는 그대로 | A와 같음 |
| 제약 1~4 | 지킨다. 설정은 한 곳, 뷰 · 템플릿에 숫자 · 버림 규칙 없음, 표시 형식 그대로 | 지킨다 |
| 단점 | 뷰가 템플릿 필터 모듈을 import한다(구조가 약간 어색하다) | 파일이 늘고, 공용 `context_processors.py`를 건드려 영향이 모든 화면에 퍼진다 |

추천: A. 화면에 보이는 값은 같고 바꾸는 파일이 적다. 주의: 일반 등급(P1)은 정가 그대로여야 하므로 일반 경로는 10원 버림을 거치지 않게 둔다(할인 0%여도 정가 2,995 같은 값이 깎일 수 있다). 현재 기본 경로(`shop_views.py:72`)는 정가를 그대로 쓴다.

## 7. 범위
- 수정 파일: `catalog/shop_views.py` · `catalog/templatetags/member.py` · `templates/partials/header_extra.html`
- 건드리지 않을 파일과 이유:
  - `bakery/settings.py` — 할인율 값은 운영팀이 바꾼다(제약 3).
  - `templates/catalog/product_list.html` · `product_detail.html` · `cart.html` · `order_complete.html` — 값을 `won`으로 찍을 뿐 계산하지 않는다(`cart.html:13-20`, `order_complete.html:12-19`, `product_detail.html:9`, `product_list.html:22`).
  - `catalog/context_processors.py` — 모든 화면이 실행하는 공용 코드, 등급 · 라벨만 넘긴다. 방법 A는 필요 없다.
  - `catalog/models.py` · `catalog/urls.py` · `catalog/views.py` · `templates/base.html` — 금액 계산과 무관하다.
  - 테스트 · `harness/` · seed · `bakery/diagnostics.py` — 폴더 규칙.
- 함께 영향받는 화면: 목록의 골드 회원가 칸(`member_price` 필터를 같이 쓴다), 상세 회원가, 장바구니 단가 · 줄 금액 · 합계, 주문 완료 금액, 모든 화면의 헤더 배너(`base.html:57`이 `header_extra.html`을 포함).
- 영향 요약: 파일 3개를 바꾸면 장바구니의 골드 단가 · 줄 금액 · 합계와 주문 금액, 모든 화면의 헤더 배너 문구, 그리고 이 계산을 함께 쓰는 목록 · 상세의 골드 회원가가 영향을 받는다.

## 8. 지킬 기능 후보
- P1 일반 등급에는 모든 화면에서 정가가 보인다 — 장바구니 · 주문이 `tier == "gold"` 분기를 고치므로 일반 분기가 깨지기 쉽다.
- P2 골드 회원가는 정가에서 할인율만큼 깎고 10원 미만을 버린 값이다 — 정가 4,350(끝자리 5가 걸리는 경계) · 5,000(버릴 끝자리가 없음) · 2,990(2,691 → 2,690).
- P3 줄 금액은 단가 × 수량이고, 합계는 줄 금액을 더한 값이다.
- P4 헤더 배너의 할인율은 실제로 적용하는 할인율과 같다.
- 지킬 기능 체크리스트(`notes/keep-2.md`)에 없는 기능(사람이 정한다): 주문 후 장바구니가 비워지는 것(`shop_views.py:100`), 회원 등급 선택 상자(`header_extra.html:2-10` → `shop_views.py:set_tier`).
