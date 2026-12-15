"""문제 3 회귀 테스트: 픽업 예약 화면(/reservations/new/)이 고친 뒤에도 업무 규칙(docs/rules-3.md) 그대로인지 지킨다.

값은 규칙으로 계산한 값이다(지금 화면 값을 베끼지 않는다). 화면 결과 문구와 저장된 수로만 확인한다.
지금 시각은 2026-12-01(화) 14:00으로 고정한다. 픽업 날짜는 화~토요일이다(월 · 일은 재현 테스트 C1이 맡는다).
테스트 이름의 번호(ok · rp2 ~ rp6 · prio · st)는 harness/CONTRACT-3.md 「지킬 기능」 표의 번호다.
"""

import re

from django.test import TestCase

from catalog.tests.factories import make_category, make_product
from reservations.models import DailyCapacity, Reservation
from reservations.tests.flow import at, frozen_now, make_pickup_store, reserve, saved_counts

NOW = "2026-12-01 14:00"  # 화요일
SLUG = "walnut-campagne"
MSG_TIME = "픽업 시각은 08:00~19:30 사이여야 합니다."
MSG_LEAD = "픽업은 지금부터 2시간 뒤부터 예약할 수 있습니다."
MSG_DAYS = "픽업은 오늘부터 7일 이내로만 예약할 수 있습니다."
MSG_QTY = "한 번에 1~10개까지 예약할 수 있습니다."
MSG_LIMIT_2 = "선택한 날의 예약 가능 수량을 넘었습니다(남은 수량 2개)."


class PickupFeatureTests(TestCase):
    def setUp(self):
        self.store = make_pickup_store("본점", opens=8, closes=20, closed_weekday=0)  # 08:00~20:00, 월요일 휴무
        self.product = make_product("호두 깜빠뉴", make_category("빵", "bread"), slug=SLUG)

    # 기능: 규칙을 모두 지킨 예약은 받고, 예약 1건과 매장 알림 1건을 저장한다 (OK) · F-PICKUP-001 · T-PICKUP-001-FUNC-001
    def test_ok_valid_reservation_is_saved_with_notification(self):
        # Given: 수요일 11:00, 2개, 그날 예약 없음(setUp)
        # When
        with frozen_now(NOW):
            result = reserve(self.client, self.store, SLUG, 2, "2026-12-02", "11:00")
        # Then
        self.assertRegex(result["message"], r"^예약 완료: 확인 번호 P\d{5}$")
        self.assertEqual({"reservations": 1, "notifications": 1}, saved_counts())

    # 기능: 픽업 시각은 영업시간 안, 마감 30분 전까지만 받는다 (RP2) · F-PICKUP-002 · T-PICKUP-002-FUNC-001
    def test_rp2_pickup_time_within_opening_hours_until_30_minutes_before_close(self):
        for pickup_time, want in [("19:30", None), ("19:31", MSG_TIME), ("08:00", None), ("07:59", MSG_TIME)]:  # 정답 데이터셋 한 줄 = 한 행
            with self.subTest(pickup_time=pickup_time):
                before = saved_counts()  # Given
                with frozen_now(NOW):  # When
                    result = reserve(self.client, self.store, SLUG, 2, "2026-12-02", pickup_time)
                if want is None:  # Then
                    self.assertTrue(result["ok"], result["message"])
                else:
                    self.assertEqual(want, result["message"])
                    self.assertEqual(before, saved_counts())

    # 기능: 픽업은 지금부터 2시간 뒤부터 받는다 (RP3) · F-PICKUP-003 · T-PICKUP-003-FUNC-001
    def test_rp3_pickup_from_two_hours_after_now(self):
        for pickup_time, want in [("16:00", None), ("15:59", MSG_LEAD)]:  # 지금 14:00 → 정확히 2시간 뒤 16:00부터
            with self.subTest(pickup_time=pickup_time):
                before = saved_counts()  # Given
                with frozen_now(NOW):  # When
                    result = reserve(self.client, self.store, SLUG, 2, "2026-12-01", pickup_time)
                if want is None:  # Then
                    self.assertTrue(result["ok"], result["message"])
                else:
                    self.assertEqual(want, result["message"])
                    self.assertEqual(before, saved_counts())

    # 기능: 픽업 날짜는 오늘부터 7일 이내만 받는다 (RP4) · F-PICKUP-004 · T-PICKUP-004-FUNC-001
    def test_rp4_pickup_date_within_seven_days(self):
        for pickup_date, want in [("2026-12-08", None), ("2026-12-09", MSG_DAYS)]:  # 7일째(화) · 8일째(수)
            with self.subTest(pickup_date=pickup_date):
                before = saved_counts()  # Given
                with frozen_now(NOW):  # When
                    result = reserve(self.client, self.store, SLUG, 2, pickup_date, "11:00")
                if want is None:  # Then
                    self.assertTrue(result["ok"], result["message"])
                else:
                    self.assertEqual(want, result["message"])
                    self.assertEqual(before, saved_counts())

    # 기능: 한 번에 1~10개만 받는다 (RP5) · F-PICKUP-005 · T-PICKUP-005-FUNC-001
    def test_rp5_quantity_one_to_ten(self):
        for quantity, want in [(1, None), (10, None), (0, MSG_QTY), (11, MSG_QTY)]:
            with self.subTest(quantity=quantity):
                before = saved_counts()  # Given
                with frozen_now(NOW):  # When
                    result = reserve(self.client, self.store, SLUG, quantity, "2026-12-02", "11:00")
                if want is None:  # Then
                    self.assertTrue(result["ok"], result["message"])
                else:
                    self.assertEqual(want, result["message"])
                    self.assertEqual(before, saved_counts())

    # 기능: 같은 시각에 몰린 예약이 하루 한도를 넘으면 남은 수량을 안내하고 거절한다 (RP6) · F-PICKUP-006 · T-PICKUP-006-FUNC-001
    def test_rp6_over_daily_limit_is_refused_with_remaining_quantity(self):
        # Given: 본점 · 호두 깜빠뉴 하루 한도 12개, 수요일 11:00에 이미 10개
        DailyCapacity.objects.create(store=self.store, product=self.product, daily_limit=12)
        Reservation.objects.create(store=self.store, product=self.product, quantity=10, pickup_at=at("2026-12-02 11:00"), created_at=at(NOW))
        for quantity, want in [(3, MSG_LIMIT_2), (2, None)]:  # 한도를 1개 넘김(10 + 3) → 거절, 딱 채움(10 + 2) → 완료
            with self.subTest(quantity=quantity):
                before = saved_counts()
                with frozen_now(NOW):  # When
                    result = reserve(self.client, self.store, SLUG, quantity, "2026-12-02", "11:00")
                if want is None:  # Then
                    self.assertTrue(result["ok"], result["message"])
                    self.assertEqual({"reservations": before["reservations"] + 1, "notifications": before["notifications"] + 1}, saved_counts())
                else:
                    self.assertEqual(want, result["message"])
                    self.assertEqual(before, saved_counts())

    # 기능: 여러 규칙을 함께 어겨도 안내는 우선순위가 가장 높은 하나만 보인다 (PRIO) · F-PICKUP-007 · T-PICKUP-007-FUNC-001
    def test_prio_only_highest_priority_message_is_shown(self):
        # Given: 한도 12개, 오늘 15:00에 이미 10개
        DailyCapacity.objects.create(store=self.store, product=self.product, daily_limit=12)
        Reservation.objects.create(store=self.store, product=self.product, quantity=10, pickup_at=at("2026-12-01 15:00"), created_at=at(NOW))
        rows = [  # (수량, 날짜, 시각, 보이는 안내) — 제약 1 순서: 수량 → 날짜 → 휴무 → 영업시간 → 2시간 → 한도
            (11, "2026-12-09", "07:59", MSG_QTY),  # 수량 + 8일째 + 영업 전
            (2, "2026-12-09", "07:59", MSG_DAYS),  # 8일째 + 영업 전
            (2, "2026-12-01", "07:59", MSG_TIME),  # 영업 전 + 2시간 안
            (3, "2026-12-01", "15:00", MSG_LEAD),  # 2시간 안 + 한도 초과
        ]
        for quantity, pickup_date, pickup_time, want in rows:
            with self.subTest(quantity=quantity, pickup_date=pickup_date, pickup_time=pickup_time):
                before = saved_counts()
                with frozen_now(NOW):  # When
                    result = reserve(self.client, self.store, SLUG, quantity, pickup_date, pickup_time)
                self.assertEqual(want, result["message"])  # Then
                self.assertEqual(before, saved_counts())

    # 기능: 접수 뒤 「예약 현황」 표는 날짜별 예약 합계와 한도 초과를 보여 준다 (ST) · F-PICKUP-010 · T-PICKUP-010-FUNC-001
    def test_st_status_table_shows_daily_totals_and_over_limit(self):
        # Given: 한도 12개. 12-02는 화면으로 5개 + 5개를 접수, 12-03(8 + 6)과 12-04(6 + 6)는 저장해 둔다
        DailyCapacity.objects.create(store=self.store, product=self.product, daily_limit=12)
        with frozen_now(NOW):
            for pickup_time in ("11:00", "12:00"):
                reserve(self.client, self.store, SLUG, 5, "2026-12-02", pickup_time)
        for pickup_at, quantity in [("2026-12-03 11:00", 8), ("2026-12-03 12:00", 6), ("2026-12-04 11:00", 6), ("2026-12-04 12:00", 6)]:
            Reservation.objects.create(store=self.store, product=self.product, quantity=quantity, pickup_at=at(pickup_at), created_at=at(NOW))
        # When
        with frozen_now(NOW):
            html = self.client.get("/reservations/new/").content.decode("utf-8")
        cells = re.findall(
            r'data-col="date">(.*?)</td>.*?data-col="total">(.*?)</td>.*?data-col="limit">(.*?)</td>.*?data-col="state">(.*?)</td>', html, re.S
        )
        shown = {date.strip(): (total.strip(), limit.strip(), re.sub(r"<[^>]+>", "", state).strip()) for date, total, limit, state in cells}
        # Then
        for date, want in [("12-02(수)", ("10개", "12개", "정상")), ("12-03(목)", ("14개", "12개", "한도 초과")), ("12-04(금)", ("12개", "12개", "정상"))]:
            with self.subTest(date=date):
                self.assertEqual(want, shown.get(date))
