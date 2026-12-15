"""문제 2 재현 테스트: 골드 회원 금액이 화면마다 다르다.

고치기 전에는 실패하는 것이 맞고, 고친 뒤 통과해야 한다. 테스트 이름의 번호(c1 · g1 · g2)는 harness/CONTRACT-2.md 「재현 테스트」 표의 번호다.
"""

from django.test import TestCase, override_settings

from catalog.tests.factories import make_category, make_product
from catalog.tests.pricing_flow import screen_prices
from harness.problems.p2_member_price import describe_follow, follow_report, source_report


class MemberPriceProblemTests(TestCase):
    # 기능: 장바구니 단가도 상세 화면의 회원가와 같다 (C1) · F-PRICING-005 · T-PRICING-005-REG-001
    def test_c1_cart_unit_matches_detail_price(self):
        # 골드 · 호두 깜빠뉴 정가 4,350원 2개: 규칙 4,350 × 90 ÷ 100 = 3,915 → 10원 미만 버림 → 3,910원, 2개 7,820원
        product = make_product("호두 깜빠뉴", make_category(), price=4350)  # Given
        seen = screen_prices(self.client, product.slug, quantity=2, tier="gold")  # When
        self.assertEqual("3,910원", seen["detail"])  # Then
        self.assertEqual(seen["detail"], seen["cart_unit"], f"상세 회원가 {seen['detail']} · 장바구니 단가 {seen['cart_unit']}")
        self.assertEqual("7,820원", seen["cart_total"], f"장바구니 합계 {seen['cart_total']} · 주문 금액 {seen['order_total']}")
        self.assertEqual(seen["order_total"], seen["cart_total"])

    # 기능: 할인율 설정만 바꾸면 다섯 화면이 모두 따라간다 (G1) · F-PRICING-006 · T-PRICING-006-REG-001
    def test_g1_all_five_screens_follow_the_setting(self):
        product = make_product("호두 깜빠뉴", make_category(), price=4350)  # Given
        with override_settings(MEMBER_DISCOUNT_RATES={"basic": 0, "gold": 15}):  # When
            report = follow_report(screen_prices(self.client, product.slug, quantity=2, tier="gold"))
        following = sum(ok for ok, _ in report.values())
        self.assertEqual(len(report), following, describe_follow(report))  # Then

    # 기능: 할인율은 설정 한 곳에서만 읽고, 화면 코드에 숫자를 적지 않는다 (G2) · F-PRICING-007 · T-PRICING-007-REG-001
    def test_g2_rate_is_read_in_one_place_without_literals(self):
        found = source_report()  # When
        self.assertEqual(1, len(found["setting_reads"]), f"설정 참조 {found['setting_reads']}(정답 1곳)")  # Then
        self.assertEqual([], found["literals"], f"하드코딩 {found['literals']}(정답 0곳)")
