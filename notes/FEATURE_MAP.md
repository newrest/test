# 기능 ↔ 코드 ↔ 테스트 매핑

파일을 고쳤을 때 **영향 범위의 테스트만 골라 돌리려고** 기능 · 코드 · 테스트를 잇는 표다. ID 규칙은 CLAUDE.md 「이름 규칙」의 「ID 규칙」, 선별 · 유지 규칙은 「공통 규칙」이다.

- 이 파일은 메인 대화가 적는다. 문제 담당 서브에이전트는 직접 쓰지 않고, 바뀐 파일 · 기능을 보고한다.
- 문제 1 · 2 · 3 모두 테스트 칸까지 채웠다(문제 2 · 3은 3단계 담당 보고를 받아 메인 대화가 적었다). 문제 2 · 3 코드 칸은 방법 A로 고친 **뒤**의 위치 기준이다(고치기 전 위치는 `notes/analysis-N.md`).
- 번호는 영역(DOMAIN)별로 「지킬 기능」 표 다음 「재현 테스트」 표 순서다. 체크리스트에 없던 새 기능(주문 후 장바구니 비움 F-PRICING-008 · 회원 등급 선택 상자 F-PRICING-009 · 「예약 현황」 표 F-PICKUP-010)은 3단계에 다음 번호를 받았다.
- 문제 1 테스트(`test_1_features.py` · `test_1_problem.py`)는 베이스라인(`baseline-1`) 뒤라 고치지 않으므로, 테스트 위 주석에는 ID가 없고 이 표에만 있다. ID를 주석에 붙이는 것은 문제 2 · 3 테스트부터다.
- 「ID 검사」(`catalog/tests/test_2_ids.py` · `reservations/tests/test_3_ids.py`)가 이 표의 「기능 매핑」 절을 읽는다. 열 순서와 「기능 매핑」 제목을 바꾸지 않는다. 테스트 칸이 빈 행은 검사가 건너뛴다.

## 기능 매핑

- 코드: `파일:함수`(템플릿은 파일). 모든 화면이 실행하는 코드는 뒤에 「공용」을 붙인다.
- 테스트: `테스트 ID → 테스트 이름`, 여럿이면 `<br>`로 나눈다. 테스트가 아직 없는 기능은 비워 둔다.
- 검증 기준 번호: `문제 번호 · 번호`(예: `1 · R4` = `harness/CONTRACT-1.md`의 R4).

| 기능 ID | 기능 | 코드(파일:함수) | 테스트(ID → 이름) | 검증 기준 번호 |
|---|---|---|---|---|
| F-CATALOG-001 | 판매 중인 상품만 목록에 보인다 | catalog/views.py:product_list · templates/catalog/product_list.html | T-CATALOG-001-FUNC-001 → test_r1_only_active_products_are_listed<br>T-CATALOG-001-FUNC-002 → test_r1_all_inactive_shows_empty_list | 1 · R1 |
| F-CATALOG-002 | 종류 순서대로, 같은 종류 안에서는 상품명 가나다순으로 나열한다 | catalog/views.py:product_list · templates/catalog/product_list.html | T-CATALOG-002-FUNC-001 → test_r2_category_order_then_name_order | 1 · R2 |
| F-CATALOG-003 | 주요 재료는 가나다순 3개까지 보이고, 더 있으면 「외 N개」로 줄인다 | catalog/models.py:Product.ingredient_names · catalog/views.py:product_list · templates/catalog/product_list.html | T-CATALOG-003-FUNC-001 → test_r3_ingredients_three_shown_rest_collapsed | 1 · R3 |
| F-CATALOG-004 | 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다 | catalog/models.py:Product.stock_total · catalog/views.py:product_list · templates/catalog/product_list.html | T-CATALOG-004-FUNC-001 → test_r4_zero_is_soldout_and_one_is_shown<br>T-CATALOG-004-FUNC-002 → test_r4_only_open_stores_are_summed | 1 · R4 |
| F-CATALOG-005 | 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다 | catalog/models.py:Product.rating_summary · catalog/views.py:product_list · templates/catalog/product_list.html | T-CATALOG-005-FUNC-001 → test_r5_rating_excludes_hidden_and_rounds_half_up | 1 · R5 |
| F-CATALOG-006 | 상품명을 누르면 그 상품의 상세 화면으로 간다 | templates/catalog/product_list.html · catalog/urls.py · catalog/shop_views.py:product_detail | T-CATALOG-006-FUNC-001 → test_r6_name_links_to_detail | 1 · R6 |
| F-CATALOG-007 | 재고 · 리뷰를 바꾸면 다음 요청에 바로 보인다 | catalog/views.py:product_list · catalog/models.py:Product.stock_total · catalog/models.py:Product.rating_summary | T-CATALOG-007-FUNC-001 → test_r7_changes_show_on_next_request | 1 · R7 |
| F-CATALOG-008 | 상품 상세의 별점도 목록과 같게 보인다 | catalog/models.py:Product.rating_summary · templates/catalog/product_detail.html · catalog/shop_views.py:product_detail | T-CATALOG-008-FUNC-001 → test_r8_detail_rating_matches_list | 1 · R8 |
| F-CATALOG-009 | 목록을 여는 쿼리 수가 상품 수와 무관하다 | catalog/views.py:product_list · catalog/models.py:Product.ingredient_names · catalog/models.py:Product.stock_total · catalog/models.py:Product.rating_summary | T-CATALOG-009-REG-001 → test_g1_query_count_does_not_grow_with_products | 1 · G1 |
| F-PRICING-001 | 일반 등급에는 모든 화면에서 정가가 보인다 | catalog/templatetags/member.py:member_price · catalog/shop_views.py:product_detail · catalog/shop_views.py:cart_view · catalog/shop_views.py:order_create | T-PRICING-001-FUNC-001 → test_p1_basic_tier_sees_list_price_everywhere | 2 · P1 |
| F-PRICING-002 | 골드 회원가는 정가에서 할인율만큼 깎고 10원 미만을 버린 값이다 | catalog/templatetags/member.py:member_price · catalog/shop_views.py:product_detail · catalog/shop_views.py:cart_view · catalog/shop_views.py:order_create · templates/catalog/product_list.html | T-PRICING-002-FUNC-001 → test_p2_gold_price_drops_under_ten_won | 2 · P2 |
| F-PRICING-003 | 줄 금액은 단가 × 수량이고, 합계는 줄 금액을 더한 값이다 | catalog/shop_views.py:cart_view · catalog/shop_views.py:order_create · templates/catalog/cart.html · templates/catalog/order_complete.html | T-PRICING-003-FUNC-001 → test_p3_line_amount_and_total | 2 · P3 |
| F-PRICING-004 | 헤더 배너의 할인율은 실제로 적용하는 할인율과 같다 | templates/partials/header_extra.html 공용 · catalog/templatetags/member.py (고친 뒤 할인율 필터) | T-PRICING-004-FUNC-001 → test_p4_banner_matches_applied_rate | 2 · P4 |
| F-PRICING-005 | 장바구니 단가도 상세 화면의 회원가와 같다 | catalog/shop_views.py:product_detail · catalog/shop_views.py:cart_view · catalog/shop_views.py:order_create · catalog/templatetags/member.py:member_price · templates/catalog/cart.html · templates/catalog/product_detail.html · templates/catalog/order_complete.html | T-PRICING-005-REG-001 → test_c1_cart_unit_matches_detail_price | 2 · C1 |
| F-PRICING-006 | 할인율 설정만 바꾸면 다섯 화면(목록 · 상세 · 장바구니 · 주문 · 배너)이 모두 따라간다 | catalog/templatetags/member.py:member_price · catalog/shop_views.py:product_detail · catalog/shop_views.py:cart_view · catalog/shop_views.py:order_create · templates/partials/header_extra.html 공용 · templates/catalog/product_list.html | T-PRICING-006-REG-001 → test_g1_all_five_screens_follow_the_setting | 2 · G1 |
| F-PRICING-007 | 할인율은 설정 한 곳에서만 읽고, 화면 코드에 숫자를 적지 않는다 | catalog/templatetags/member.py:member_price · catalog/shop_views.py:product_detail · catalog/shop_views.py:cart_view · catalog/shop_views.py:order_create · templates/partials/header_extra.html 공용 | T-PRICING-007-REG-001 → test_g2_rate_is_read_in_one_place_without_literals | 2 · G2 |
| F-PRICING-008 | 주문하면 장바구니가 비워지고 주문 1건이 저장된다 | catalog/shop_views.py:order_create · templates/catalog/cart.html | T-PRICING-008-FUNC-001 → test_p5_cart_is_emptied_after_order | 2 · P5 |
| F-PRICING-009 | 회원 등급 선택 상자에서 고른 등급이 유지되고 화면에 반영된다 | catalog/shop_views.py:set_tier · templates/partials/header_extra.html 공용 · catalog/context_processors.py:member 공용 | T-PRICING-009-FUNC-001 → test_p6_tier_select_keeps_chosen_tier | 2 · P6 |
| F-PICKUP-001 | 규칙을 모두 지킨 예약은 받고, 예약 1건과 매장 알림 1건을 저장한다 | reservations/views.py:reservation_new · reservations/models.py:Reservation · reservations/models.py:Notification · templates/reservations/done.html | T-PICKUP-001-FUNC-001 → test_ok_valid_reservation_is_saved_with_notification | 3 · OK |
| F-PICKUP-002 | 픽업 시각은 영업시간 안, 마감 30분 전까지만 받는다 | reservations/views.py:reservation_new · reservations/models.py:PickupSetting | T-PICKUP-002-FUNC-001 → test_rp2_pickup_time_within_opening_hours_until_30_minutes_before_close | 3 · RP2 |
| F-PICKUP-003 | 픽업은 지금부터 2시간 뒤부터 받는다 | reservations/views.py:reservation_new | T-PICKUP-003-FUNC-001 → test_rp3_pickup_from_two_hours_after_now | 3 · RP3 |
| F-PICKUP-004 | 픽업 날짜는 오늘부터 7일 이내만 받는다 | reservations/views.py:reservation_new | T-PICKUP-004-FUNC-001 → test_rp4_pickup_date_within_seven_days | 3 · RP4 |
| F-PICKUP-005 | 한 번에 1~10개만 받는다 | reservations/views.py:reservation_new | T-PICKUP-005-FUNC-001 → test_rp5_quantity_one_to_ten | 3 · RP5 |
| F-PICKUP-006 | 같은 시각에 몰린 예약이 하루 한도를 넘으면 남은 수량을 안내하고 거절한다 | reservations/views.py:reservation_new · reservations/models.py:DailyCapacity | T-PICKUP-006-FUNC-001 → test_rp6_over_daily_limit_is_refused_with_remaining_quantity | 3 · RP6 |
| F-PICKUP-007 | 여러 규칙을 함께 어기면 우선순위가 가장 높은 안내 하나만 보인다 | reservations/views.py:reservation_new | T-PICKUP-007-FUNC-001 → test_prio_only_highest_priority_message_is_shown | 3 · PRIO |
| F-PICKUP-008 | 휴무 요일에는 거절하고, 휴무가 아닌 요일에는 받는다 | reservations/views.py:reservation_new · reservations/models.py:PickupSetting | T-PICKUP-008-REG-001 → test_c1_closed_day_is_refused_and_open_day_is_accepted<br>T-PICKUP-008-REG-002 → test_c1_closed_day_comes_after_date_range_and_before_business_hours | 3 · C1 |
| F-PICKUP-009 | 하루 한도는 시각이 달라도 그날 합계로 센다 | reservations/views.py:reservation_new · reservations/models.py:DailyCapacity | T-PICKUP-009-REG-001 → test_c2_daily_limit_counts_other_times_of_same_day<br>T-PICKUP-009-REG-002 → test_c2_only_same_seoul_date_is_counted | 3 · C2 |
| F-PICKUP-010 | 접수 뒤 「예약 현황」 표는 날짜별 예약 합계와 한도 초과를 보여 준다 | reservations/status.py:daily_status · templates/reservations/_status.html · reservations/views.py:reservation_new | T-PICKUP-010-FUNC-001 → test_st_status_table_shows_daily_totals_and_over_limit | 3 · ST |

## 공용 코드 — 모든 화면이 실행한다

아래 파일이 바뀌면 어느 기능이 영향을 받는지 알 수 없으므로 테스트를 **전부** 돌린다(CLAUDE.md 「공통 규칙」의 선별 규칙).

| 코드 | 왜 공용인가 |
|---|---|
| templates/base.html | 모든 화면의 뼈대(머리글 · 메뉴 · 본문 자리) |
| templates/partials/header_extra.html · templates/partials/nav_extra.html | `base.html`이 모든 화면의 머리글 · 메뉴에 넣는다 |
| catalog/context_processors.py:member | 모든 화면에 회원 등급 · 장바구니 수를 넘긴다(`bakery/settings.py`의 context_processors) |
| bakery/settings.py · bakery/urls.py | 설정 · 주소 연결 |
| bakery/diagnostics.py | 모든 요청이 거치는 미들웨어 |
| catalog/migrations/ · reservations/migrations/ | 모든 테스트의 데이터베이스 구조 |

## 매핑에 아직 없는 것

- 문제 2 · 3의 모든 기능에 테스트가 있다. 표에 없는 파일이 바뀌면 전부 돌린다.
- `catalog/models.py` · `catalog/shop_views.py`는 파일 하나가 여러 기능에 걸쳐 있다. 바뀐 함수가 아니라 파일 이름으로 이 표를 검색해 그 파일을 쓰는 기능의 테스트를 모두 돌리고, 함수가 아직 표에 없는 곳이면 전부 돌린다.
