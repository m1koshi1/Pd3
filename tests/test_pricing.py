"""Расчёт стоимости и возврата."""
from datetime import timedelta
from decimal import Decimal

from bookings.pricing import interval, overlaps, refund_amount, seat_price, team_price

from .base import ClubTestCase


class PricingTests(ClubTestCase):
    def test_hourly_weekday(self):
        """Почасовая оплата: Duo в будни — 180 ₽/ч, 2 часа = 360 ₽."""
        start = self.next_weekday(2, 12)  # среда
        s, e = interval(start, self.hour, 2)
        self.assertEqual(seat_price(self.seat(3).zone, self.hour, s, e), Decimal(360))

    def test_hourly_split_at_midnight(self):
        """Почасовая оплата: бронь с пятницы на субботу делится по полуночи — 2 ч по 180 + 1 ч по 190."""
        start = self.next_weekday(4, 22)  # пятница 22:00
        s, e = interval(start, self.hour, 3)
        self.assertEqual(seat_price(self.seat(3).zone, self.hour, s, e), Decimal(180 * 2 + 190))

    def test_package_price_by_start_day(self):
        """Пакет «3 часа» в Solo: будни 550, выходные 680."""
        solo = self.seat(1).zone
        weekday = self.next_weekday(1, 14)
        weekend = self.next_weekday(5, 14)
        self.assertEqual(seat_price(solo, self.p3, *interval(weekday, self.p3)), Decimal(550))
        self.assertEqual(seat_price(solo, self.p3, *interval(weekend, self.p3)), Decimal(680))

    def test_night_is_fixed_22_to_8(self):
        """Пакет «Ночь»: начало 22:00 выбранного дня, окончание 8:00."""
        s, e = interval(self.at(1, 15), self.night)
        self.assertEqual((s.hour, e.hour, e - s), (22, 8, timedelta(hours=10)))

    def test_team_price(self):
        """Стоимость командной брони — сумма по местам."""
        self.assertEqual(team_price([Decimal(410)] * 5), Decimal(2050))

    def test_overlaps(self):
        """Соседние брони (конец = начало) не пересекаются."""
        a = self.at(1, 10)
        self.assertTrue(overlaps(a, a + timedelta(hours=2), a + timedelta(hours=1), a + timedelta(hours=3)))
        self.assertFalse(overlaps(a, a + timedelta(hours=2), a + timedelta(hours=2), a + timedelta(hours=3)))

    def test_refund_formula(self):
        """Возврат: за 2 ч и раньше — 100 %, позже — 50 %."""
        start = self.at(1, 18)
        self.assertEqual(refund_amount(Decimal(400), start, start - timedelta(hours=3), 2, 0.5), Decimal(400))
        self.assertEqual(refund_amount(Decimal(400), start, start - timedelta(hours=2), 2, 0.5), Decimal(400))
        self.assertEqual(refund_amount(Decimal(400), start, start - timedelta(minutes=90), 2, 0.5), Decimal(200))
