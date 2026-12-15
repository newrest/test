"""문제 1 회귀 테스트: 상품 목록(과 상세 별점)이 고친 뒤에도 업무 규칙(docs/rules-1.md) 그대로인지 지킨다.

값은 규칙으로 계산한 값이다(지금 화면 값을 베끼지 않는다). 화면에 보이는 글자로만 확인한다.
테스트 이름의 번호(r1 ~ r8)는 harness/CONTRACT-1.md 「지킬 기능」 표의 번호다.
"""

import re

from django.test import TestCase

from catalog.models import Review, Stock
from catalog.tests.factories import make_category, make_product, make_store
from catalog.tests.pages import by_name, names, read_rows


def list_rows(client, url="/products/"):
    response = client.get(url)
    assert response.status_code == 200, f"{url} 응답 코드 {response.status_code}"
    return read_rows(response.content)


def detail_rating(client, product):
    """상품 상세 화면의 리뷰 머리에 보이는 별점 글자."""
    html = client.get(f"/products/{product.slug}/").content.decode("utf-8")
    found = re.search(r'<h2>리뷰 <span class="muted">(.*?)</span></h2>', html, re.S)
    assert found, "상세 화면에서 리뷰 머리를 찾지 못했습니다"
    return " ".join(found.group(1).split())


class ProductListFeatureTests(TestCase):
    # 판매 중인 상품만 목록에 보인다
    def test_r1_only_active_products_are_listed(self):
        cake = make_category("케이크", "cake", 1)
        for i in range(5):
            make_product(f"판매 상품 {i}", cake)
        make_product("판매 중지 상품", cake, is_active=False)
        shown = names(list_rows(self.client))
        self.assertEqual(len(shown), 5, f"판매 중 5개 + 중지 1개 → {len(shown)}줄(정답 5줄)")
        self.assertNotIn("판매 중지 상품", shown)

    # 판매 중인 상품만 목록에 보인다
    def test_r1_all_inactive_shows_empty_list(self):
        cake = make_category("케이크", "cake", 1)
        make_product("판매 중지 상품", cake, is_active=False)
        self.assertEqual(list_rows(self.client), [])

    # 종류 순서대로, 같은 종류 안에서는 상품명 가나다순으로 나열한다
    def test_r2_category_order_then_name_order(self):
        # 일부러 종류 순서 · 이름순과 다르게 등록한다(식빵 종류를 먼저, 「호두 롤」을 「녹차 롤」보다 먼저).
        bread = make_category("식빵", "bread", 2)
        cake = make_category("케이크", "cake", 1)
        make_product("우유 식빵", bread)
        make_product("호두 롤", cake)
        make_product("녹차 롤", cake)
        self.assertEqual(names(list_rows(self.client)), ["녹차 롤", "호두 롤", "우유 식빵"])

    # 주요 재료는 가나다순 3개까지 보이고, 더 있으면 「외 N개」로 줄인다
    def test_r3_ingredients_three_shown_rest_collapsed(self):
        cake = make_category("케이크", "cake", 1)
        # 재료는 가나다순과 다른 순서로 넣는다.
        make_product("재료 3개", cake, ingredients=["호두", "버터", "밀가루"])
        make_product("재료 4개", cake, ingredients=["호두", "버터", "밀가루", "설탕"])
        make_product("재료 5개", cake, ingredients=["호두", "버터", "밀가루", "설탕", "달걀"])
        rows = by_name(list_rows(self.client))
        self.assertEqual(rows["재료 3개"]["ingredients"], "밀가루, 버터, 호두")
        self.assertEqual(rows["재료 4개"]["ingredients"], "밀가루, 버터, 설탕 외 1개")
        self.assertEqual(rows["재료 5개"]["ingredients"], "달걀, 밀가루, 버터 외 2개")

    # 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다
    def test_r4_zero_is_soldout_and_one_is_shown(self):
        cake = make_category("케이크", "cake", 1)
        open_store = make_store("본점")
        make_product("재고 0개", cake, stocks=[(open_store, 0)])
        make_product("재고 1개", cake, stocks=[(open_store, 1)])
        make_product("재고 행 없음", cake)
        rows = by_name(list_rows(self.client))
        self.assertEqual(rows["재고 0개"]["stock"], "품절")
        self.assertEqual(rows["재고 1개"]["stock"], "1개")
        self.assertEqual(rows["재고 행 없음"]["stock"], "품절")

    # 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다
    def test_r4_only_open_stores_are_summed(self):
        cake = make_category("케이크", "cake", 1)
        main, gangnam = make_store("본점"), make_store("강남점")
        suwon = make_store("수원점", is_open=False)
        make_product("영업 3+4 휴업 10", cake, stocks=[(main, 3), (gangnam, 4), (suwon, 10)])
        make_product("휴업에만 5", cake, stocks=[(suwon, 5)])
        rows = by_name(list_rows(self.client))
        self.assertEqual(rows["영업 3+4 휴업 10"]["stock"], "7개")
        self.assertEqual(rows["휴업에만 5"]["stock"], "품절")

    # 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다
    def test_r5_rating_excludes_hidden_and_rounds_half_up(self):
        cake = make_category("케이크", "cake", 1)
        make_product("보이는 4,4,5,4 + 숨김 1", cake, reviews=[4, 4, 5, 4, (1, True)])  # 평균 4.25 → 4.3
        make_product("리뷰 0개", cake)
        make_product("리뷰 1개 5점", cake, reviews=[5])
        make_product("숨김 리뷰만", cake, reviews=[(2, True)])
        make_product("평균 4.125", cake, reviews=[5, 5, 4, 4, 4, 4, 4, 3])  # 33 ÷ 8 = 4.125 → 4.1
        rows = by_name(list_rows(self.client))
        self.assertEqual(rows["보이는 4,4,5,4 + 숨김 1"]["rating"], "4.3 (4)")
        self.assertEqual(rows["리뷰 0개"]["rating"], "리뷰 없음")
        self.assertEqual(rows["리뷰 1개 5점"]["rating"], "5.0 (1)")
        self.assertEqual(rows["숨김 리뷰만"]["rating"], "리뷰 없음")
        self.assertEqual(rows["평균 4.125"]["rating"], "4.1 (8)")

    # 상품명을 누르면 그 상품의 상세 화면으로 간다
    def test_r6_name_links_to_detail(self):
        cake = make_category("케이크", "cake", 1)
        product = make_product("링크 상품", cake, slug="cake-001")
        row = by_name(list_rows(self.client))["링크 상품"]
        self.assertEqual(row["href"], "/products/cake-001/")
        detail = self.client.get(row["href"])
        self.assertEqual(detail.status_code, 200)
        self.assertIn(product.name, detail.content.decode("utf-8"))

    # 재고 · 리뷰를 바꾸면 다음 요청에 바로 보인다
    def test_r7_changes_show_on_next_request(self):
        cake = make_category("케이크", "cake", 1)
        main, gangnam = make_store("본점"), make_store("강남점")
        product = make_product("바뀌는 상품", cake, stocks=[(main, 3), (gangnam, 4)], reviews=[4])
        row = by_name(list_rows(self.client))["바뀌는 상품"]
        self.assertEqual((row["stock"], row["rating"]), ("7개", "4.0 (1)"))
        Stock.objects.filter(store=main, product=product).update(quantity=8)  # 본점 3 → 8
        Review.objects.create(product=product, rating=5)  # 4, 5 → 평균 4.5
        row = by_name(list_rows(self.client))["바뀌는 상품"]
        self.assertEqual(row["stock"], "12개", "본점 재고 3 → 8로 바꾼 뒤 새로 고침(정답 12개 = 8 + 4)")
        self.assertEqual(row["rating"], "4.5 (2)")

    # 상품 상세의 별점도 목록과 같게 보인다
    def test_r8_detail_rating_matches_list(self):
        cake = make_category("케이크", "cake", 1)
        cases = {
            "상세 4,4,5,4 + 숨김 1": ([4, 4, 5, 4, (1, True)], "4.3 (4)"),
            "상세 리뷰 0개": ([], "리뷰 없음"),
            "상세 리뷰 1개 5점": ([5], "5.0 (1)"),
        }
        products = {name: make_product(name, cake, reviews=reviews) for name, (reviews, _) in cases.items()}
        rows = by_name(list_rows(self.client))
        for name, (_, expected) in cases.items():
            with self.subTest(product=name):
                self.assertEqual(detail_rating(self.client, products[name]), expected)
                self.assertEqual(rows[name]["rating"], expected)
