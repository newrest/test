"""문제 2 회귀 테스트: 회원가가 고친 뒤에도 업무 규칙(docs/rules-2.md) 그대로인지 지킨다.

값은 규칙으로 계산한 값이다(지금 화면 값을 베끼지 않는다). 화면에 보이는 글자와 저장된 수로만 확인한다.
테스트 이름의 번호(p1 ~ p6)는 harness/CONTRACT-2.md 「지킬 기능」 표의 번호다.
장바구니 단가 3,920원(정가 4,350원)은 알려진 버그라서 C1(test_2_problem.py)이 맡는다. 여기서는 그 정가의 장바구니 단가를 정답으로 쓰지 않는다.
"""

import re

from django.test import TestCase

from catalog.models import Order
from catalog.tests.factories import make_category, make_product
from catalog.tests.pricing_flow import _rows, _text, screen_prices, set_tier


def open_page(client, url):
    response = client.get(url)
    assert response.status_code == 200, f"{url} 응답 코드 {response.status_code}"
    return response.content.decode("utf-8")


class MemberPriceFeatureTests(TestCase):
    # 기능: 일반 등급에는 모든 화면에서 정가가 보인다 (P1) · F-PRICING-001 · T-PRICING-001-FUNC-001
    def test_p1_basic_tier_sees_list_price_everywhere(self):
        # 정답 데이터셋 한 줄 = 한 행: (등급, 정가, 수량, 확인할 화면 → 정답)
        rows = [
            ("basic", 4350, 1, {k: "4,350원" for k in ("list", "detail", "cart_unit", "cart_line", "cart_total", "order_unit", "order_total")}),
            # 골드 4,350원: 장바구니 단가는 알려진 버그(C1)라서 목록 · 상세 · 주문 단가만 본다
            ("gold", 4350, 1, {"list": "3,910원", "detail": "3,910원", "order_unit": "3,910원"}),
            (
                "basic", 2995, 3,
                {"list": "2,995원", "detail": "2,995원", "cart_unit": "2,995원", "cart_line": "8,985원", "cart_total": "8,985원",
                 "order_unit": "2,995원", "order_total": "8,985원", "banner": ""},
            ),
        ]
        for tier, price, quantity, want in rows:
            with self.subTest(tier=tier, price=price, quantity=quantity):
                product = make_product("호두 깜빠뉴", make_category(), price=price)  # Given
                seen = screen_prices(self.client, product.slug, quantity=quantity, tier=tier)  # When
                for screen, text in want.items():  # Then
                    self.assertEqual(text, seen[screen], f"{tier} · 정가 {price:,}원 · {screen}")

    # 기능: 골드 회원가는 정가에서 할인율만큼 깎고 10원 미만을 버린 값이다 (P2) · F-PRICING-002 · T-PRICING-002-FUNC-001
    def test_p2_gold_price_drops_under_ten_won(self):
        # 정답 데이터셋: 4,350원(버릴 끝자리 5) → 3,910원 · 5,000원(버릴 끝자리 없음) → 4,500원 · 2,990원 → 2,690원(규칙 예시)
        # 4,350원은 장바구니 단가가 알려진 버그(C1)라서 목록 · 상세 · 주문 단가만 본다
        for price, want, screens in [
            (4350, "3,910원", ("list", "detail", "order_unit")),
            (5000, "4,500원", ("list", "detail", "cart_unit", "order_unit")),
            (2990, "2,690원", ("list", "detail", "cart_unit", "order_unit")),
        ]:
            with self.subTest(price=price):
                product = make_product("깜빠뉴", make_category(), price=price)  # Given
                seen = screen_prices(self.client, product.slug, quantity=1, tier="gold")  # When
                for screen in screens:  # Then
                    self.assertEqual(want, seen[screen], f"정가 {price:,}원 · {screen}")

    # 기능: 줄 금액은 단가 × 수량이고, 합계는 줄 금액을 더한 값이다 (P3) · F-PRICING-003 · T-PRICING-003-FUNC-001
    def test_p3_line_amount_and_total(self):
        # 정답 데이터셋: 회원가 3,910원 × 2 → 7,820원 · 3,910원 × 2 + 4,500원 × 1 → 12,320원
        # 회원가 3,910원 상품은 정가 4,346원(4,346 × 90 ÷ 100 = 3,911.4 → 3,910원). 정가 4,350원은 장바구니 단가가 알려진 버그(C1)라 쓰지 않는다
        rows = [
            ([(4346, 2)], ["7,820원"], "7,820원"),
            ([(4346, 2), (5000, 1)], ["7,820원", "4,500원"], "12,320원"),
        ]
        for items, lines, total in rows:
            with self.subTest(items=items):
                category = make_category()  # Given
                slugs = [make_product(f"빵{i}", category, price=price).slug for i, (price, _) in enumerate(items)]
                set_tier(self.client, "gold")
                self.client.post("/cart/clear/")
                for slug, (_, quantity) in zip(slugs, items):
                    self.client.post(f"/cart/add/{slug}/", {"quantity": quantity})
                cart = open_page(self.client, "/cart/")  # When
                order = self.client.post("/order/", follow=True).content.decode("utf-8")
                self.assertEqual(lines, [r["line_total"] for r in _rows(cart, "data-line")])  # Then
                self.assertEqual(total, _text(cart, "cart-total"))
                self.assertEqual(lines, [r["line_total"] for r in _rows(order, "data-line")])
                self.assertEqual(total, _text(order, "order-total"))

    # 기능: 헤더 배너의 할인율은 실제로 적용하는 할인율과 같다 (P4) · F-PRICING-004 · T-PRICING-004-FUNC-001
    def test_p4_banner_matches_applied_rate(self):
        make_product("깜빠뉴", make_category(), price=4350)  # Given
        # 정답 데이터셋: 할인율 10%인 골드 등급 → 「골드 회원 10% 할인」 (일반 등급은 배너 없음)
        for tier, want in [("gold", "골드 회원 10% 할인"), ("basic", "")]:
            with self.subTest(tier=tier):
                set_tier(self.client, tier)  # When
                for url in ("/", "/products/", "/cart/"):
                    self.assertEqual(want, _text(open_page(self.client, url), "member-banner"), f"{tier} · {url}")  # Then

    # 기능: 주문하면 장바구니가 비워지고 주문 1건이 저장된다 (P5) · F-PRICING-008 · T-PRICING-008-FUNC-001
    def test_p5_cart_is_emptied_after_order(self):
        # 정답 데이터셋: 일반 · 골드 각각 상품 2개를 담아 주문 → 주문 1건 저장 · 장바구니 「장바구니가 비어 있습니다.」
        for tier in ("basic", "gold"):
            with self.subTest(tier=tier):
                product = make_product("깜빠뉴", make_category(), price=4350)  # Given
                set_tier(self.client, tier)
                self.client.post("/cart/clear/")
                self.client.post(f"/cart/add/{product.slug}/", {"quantity": 2})
                before = Order.objects.count()
                self.client.post("/order/")  # When
                self.assertEqual(before + 1, Order.objects.count())  # Then
                self.assertIn("장바구니가 비어 있습니다.", _text(open_page(self.client, "/cart/"), "cart-empty"))

    # 기능: 회원 등급 선택 상자에서 고른 등급이 유지되고 화면에 반영된다 (P6) · F-PRICING-009 · T-PRICING-009-FUNC-001
    def test_p6_tier_select_keeps_chosen_tier(self):
        # 정답 데이터셋: 선택지는 일반 · 골드 둘 · 골드 적용 → 「골드」 선택됨 + 배너 · 일반 적용 → 「일반」 선택됨 + 배너 없음
        make_product("깜빠뉴", make_category(), price=4350)  # Given
        for tier, label, banner in [("gold", "골드", "골드 회원 10% 할인"), ("basic", "일반", "")]:
            with self.subTest(tier=tier):
                set_tier(self.client, tier)  # When
                html = open_page(self.client, "/products/")
                options = re.findall(r'<option value="(\w+)"\s*(selected)?\s*>(.*?)</option>', html, flags=re.S)
                self.assertEqual([("basic", "일반"), ("gold", "골드")], [(v, t.strip()) for v, _, t in options])  # Then
                self.assertEqual([tier], [v for v, chosen, _ in options if chosen])
                self.assertEqual(banner, _text(html, "member-banner"))
                self.assertIn(f"({label} 회원)", open_page(self.client, "/cart/"))
