"""문제 1 재현 테스트: 상품 목록을 여는 쿼리 수가 상품 수에 따라 늘어나는 문제.

고치기 전에는 실패하는 것이 맞고, 고친 뒤 통과해야 한다. 테스트 이름의 번호(g1)는 harness/CONTRACT-1.md 「재현 테스트」 표의 번호다.
"""

from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext

from catalog.tests.factories import make_products

MAX_QUERIES = 8


class ProductListQueryCountTest(TestCase):
    def _count_queries(self):
        with CaptureQueriesContext(connection) as captured:
            response = self.client.get("/products/")
        self.assertEqual(response.status_code, 200)
        return len(captured)

    # 목록을 여는 쿼리 수가 상품 수와 무관하다
    def test_g1_query_count_does_not_grow_with_products(self):
        made = make_products(5)
        category = made[0].category
        few = self._count_queries()
        make_products(20, category=category)
        many = self._count_queries()
        self.assertEqual(
            many - few,
            0,
            f"상품 5개 → 쿼리 {few}개, 상품 25개 → 쿼리 {many}개({many - few}개 증가, 정답 0개 증가)",
        )
        self.assertLessEqual(many, MAX_QUERIES, f"상품 25개 → 쿼리 {many}개(정답 {MAX_QUERIES}개 이하)")
