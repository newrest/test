"""문제 3 재현 테스트: 휴무 요일 판단(C1)과 하루 한도 합계(C2)가 업무 규칙(docs/rules-3.md)대로인지 본다.

지금은 틀리게 나오는 알려진 버그다 — 고치기 전에는 실패가 정상이고, 고친 뒤 통과해야 한다.
값은 규칙으로 계산한 값이다(지금 화면 값을 베끼지 않는다). 지금 시각은 2026-12-01(화) 14:00으로 고정한다.
"""

from django.test import TestCase

from catalog.tests.factories import make_category, make_product
from reservations.models import DailyCapacity, Reservation
from reservations.tests.flow import at, frozen_now, make_pickup_store, reserve, saved_counts

NOW = "2026-12-01 14:00"  # 화요일
SLUG = "walnut-campagne"
MSG_CLOSED = "선택한 날(월요일)은 본점 휴무일입니다."
MSG_TIME = "픽업 시각은 08:00~19:30 사이여야 합니다."
MSG_DAYS = "픽업은 오늘부터 7일 이내로만 예약할 수 있습니다."
MSG_QTY = "한 번에 1~10개까지 예약할 수 있습니다."
MSG_LIMIT_2 = "선택한 날의 예약 가능 수량을 넘었습니다(남은 수량 2개)."


class ClosedWeekdayProblemTests(TestCase):
    def setUp(self):
        self.store = make_pickup_store("본점", opens=8, closes=20, closed_weekday=0)  # 08:00~20:00, 월요일 휴무
        make_product("호두 깜빠뉴", make_category("빵", "bread"), slug=SLUG)

    # 기능: 휴무 요일에는 거절하고, 휴무가 아닌 요일에는 받는다 (C1) · F-PICKUP-008 · T-PICKUP-008-REG-001
    def test_c1_closed_day_is_refused_and_open_day_is_accepted(self):
        for pickup_date, want in [("2026-12-07", MSG_CLOSED), ("2026-12-06", None)]:  # 월요일(휴무) · 일요일(휴무 아님)
            with self.subTest(pickup_date=pickup_date):
                before = saved_counts()  # Given
                with frozen_now(NOW):  # When
                    result = reserve(self.client, self.store, SLUG, 2, pickup_date, "11:00")
                if want is None:  # Then
                    self.assertTrue(result["ok"], result["message"])
                else:
                    self.assertEqual(want, result["message"])
                    self.assertEqual(before, saved_counts())

    # 기능: 휴무 요일에는 거절하고, 휴무가 아닌 요일에는 받는다 (C1) · F-PICKUP-008 · T-PICKUP-008-REG-002
    def test_c1_closed_day_comes_after_date_range_and_before_business_hours(self):
        rows = [  # (수량, 날짜, 시각, 보이는 안내) — 제약 1 순서: 수량 → 날짜 → 휴무 → 영업시간
            (11, "2026-12-07", "11:00", MSG_QTY),  # 휴무인 월요일이지만 수량이 먼저
            (2, "2026-12-14", "11:00", MSG_DAYS),  # 휴무인 월요일이지만 7일을 넘겨 날짜가 먼저
            (2, "2026-12-07", "07:59", MSG_CLOSED),  # 휴무인 월요일 + 영업 전 → 휴무가 먼저
        ]
        for quantity, pickup_date, pickup_time, want in rows:
            with self.subTest(quantity=quantity, pickup_date=pickup_date, pickup_time=pickup_time):
                before = saved_counts()  # Given
                with frozen_now(NOW):  # When
                    result = reserve(self.client, self.store, SLUG, quantity, pickup_date, pickup_time)
                self.assertEqual(want, result["message"])  # Then
                self.assertEqual(before, saved_counts())


class DailyLimitProblemTests(TestCase):
    def setUp(self):
        self.store = make_pickup_store("본점", opens=8, closes=20, closed_weekday=0)
        self.product = make_product("호두 깜빠뉴", make_category("빵", "bread"), slug=SLUG)
        DailyCapacity.objects.create(store=self.store, product=self.product, daily_limit=12)  # 본점 하루 한도 12개

    # 기능: 하루 한도는 시각이 달라도 그날 합계로 센다 (C2) · F-PICKUP-009 · T-PICKUP-009-REG-001
    def test_c2_daily_limit_counts_other_times_of_same_day(self):
        for quantity, want in [(3, MSG_LIMIT_2), (2, None)]:  # 10 + 3 = 13 > 12 → 거절, 10 + 2 = 12 → 완료
            with self.subTest(quantity=quantity):
                Reservation.objects.all().delete()  # Given: 12-02 11:00에 이미 10개
                Reservation.objects.create(store=self.store, product=self.product, quantity=10, pickup_at=at("2026-12-02 11:00"), created_at=at(NOW))
                before = saved_counts()
                with frozen_now(NOW):  # When: 12:00에 예약
                    result = reserve(self.client, self.store, SLUG, quantity, "2026-12-02", "12:00")
                if want is None:  # Then
                    self.assertTrue(result["ok"], result["message"])
                else:
                    self.assertEqual(want, result["message"])
                    self.assertEqual(before, saved_counts())

    # 기능: 하루 한도는 시각이 달라도 그날 합계로 센다 (C2) · F-PICKUP-009 · T-PICKUP-009-REG-002
    def test_c2_only_same_seoul_date_is_counted(self):
        rows = [  # (먼저 있던 예약, 이번 수량, 보이는 안내) — 이번 예약은 늘 12-02(수) 12:00
            ("2026-12-03 11:00", 10, None),  # 다른 날의 10개는 세지 않는다 → 10 ≤ 12
            ("2026-12-02 08:00", 3, MSG_LIMIT_2),  # 서울 아침 08:00(UTC로는 전날)의 10개도 그날이다 → 13 > 12
            ("2026-12-03 08:00", 10, None),  # 다음 날 서울 아침 08:00(UTC로는 12-02)의 10개는 세지 않는다 → 10 ≤ 12
        ]
        for prior_at, quantity, want in rows:
            with self.subTest(prior_at=prior_at, quantity=quantity):
                Reservation.objects.all().delete()  # Given
                Reservation.objects.create(store=self.store, product=self.product, quantity=10, pickup_at=at(prior_at), created_at=at(NOW))
                before = saved_counts()
                with frozen_now(NOW):  # When
                    result = reserve(self.client, self.store, SLUG, quantity, "2026-12-02", "12:00")
                if want is None:  # Then
                    self.assertTrue(result["ok"], result["message"])
                else:
                    self.assertEqual(want, result["message"])
                    self.assertEqual(before, saved_counts())
