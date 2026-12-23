"""Правила бронирования, защита от двойной брони, оплата и регламент."""
from datetime import timedelta

from django.db import IntegrityError, transaction
from django.utils import timezone

from bookings.models import Booking
from bookings.services import BookingError, cancel_booking, create_booking, run_regulations
from gizmo.client import get_balance
from payments.models import Payment
from payments.services import mark_paid
from staff.services import mark_arrived

from .base import ClubTestCase


class BookingRulesTests(ClubTestCase):
    def book(self, seats=(3,), kind=None, start=None, hours=2, user=None):
        return create_booking(user or self.client_user, [self.seat(n) for n in seats], kind or self.hour,
                              start or self.at(1, 12), hours)

    def test_booking_is_pending_with_payment(self):
        items = self.book(seats=(3, 4))
        self.assertEqual({b.status for b in items}, {Booking.PENDING})
        self.assertEqual(items[0].payment.amount, sum(b.price for b in items))

    def test_cannot_book_taken_time(self):
        self.book()
        with self.assertRaisesMessage(BookingError, 'занято'):
            self.book(start=self.at(1, 13))

    def test_adjacent_bookings_allowed(self):
        self.book(start=self.at(1, 12))
        self.book(start=self.at(1, 14))
        self.assertEqual(Booking.objects.count(), 2)

    def test_database_rejects_overlap(self):
        """Даже в обход проверок сервиса двойную бронь не даст сохранить ограничение исключения PostgreSQL."""
        b = self.book()[0]
        with self.assertRaises(IntegrityError), transaction.atomic():
            Booking.objects.create(client=self.client_user, seat=b.seat, kind=b.kind, start=b.start + timedelta(hours=1),
                                   end=b.end + timedelta(hours=1), price=100, status=Booking.ACTIVE, group=b.group)

    def test_cancelled_booking_frees_seat(self):
        b = self.book()[0]
        cancel_booking(self.client_user, b.group)
        self.book()  # то же время снова доступно

    def test_rules(self):
        cases = [
            (dict(start=self.at(0, 0) - timedelta(days=1)), 'прошло'),
            (dict(start=self.at(1, 12, 15)), 'кратно 30'),
            (dict(start=self.at(9, 12)), 'суток'),
            (dict(seats=(3, 5)), 'одной комнаты'),
        ]
        for kwargs, message in cases:
            with self.subTest(message), self.assertRaisesMessage(BookingError, message):
                self.book(**kwargs)

    def test_night_only_for_adults(self):
        self.client_user.is_adult = False
        self.client_user.save()
        with self.assertRaisesMessage(BookingError, 'совершеннолетие'):
            self.book(kind=self.night)

    def test_max_two_active_bookings(self):
        self.book(seats=(1,))
        self.book(seats=(2,))
        with self.assertRaisesMessage(BookingError, 'максимум'):
            self.book(seats=(5,))

    def test_maintenance(self):
        seat = self.seat(9)
        seat.under_maintenance = True
        seat.save()
        with self.assertRaisesMessage(BookingError, 'обслуживании'):
            self.book(seats=(9,))


class PaymentFlowTests(ClubTestCase):
    def test_paid_booking_becomes_active_and_refund_on_cancel(self):
        items = create_booking(self.client_user, [self.seat(3)], self.hour, self.at(2, 12), 2)
        payment = mark_paid(items[0].payment)
        mark_paid(payment)  # повторное уведомление ничего не меняет
        self.assertEqual(Booking.objects.get(pk=items[0].pk).status, Booking.ACTIVE)
        self.assertEqual(payment.status, Payment.PAID)
        amount = cancel_booking(self.client_user, items[0].group)
        self.assertEqual(amount, payment.amount)  # больше 2 часов до начала — полный возврат
        self.assertEqual(Payment.objects.get(pk=payment.pk).status, Payment.REFUNDED)

    def test_unpaid_booking_expires(self):
        items = create_booking(self.client_user, [self.seat(3)], self.hour, self.at(1, 12), 1)
        Booking.objects.update(created_at=timezone.now() - timedelta(minutes=11))
        self.assertEqual(run_regulations()['unpaid_cancelled'], 1)
        self.assertEqual(Payment.objects.get(pk=items[0].payment_id).status, Payment.CANCELLED)

    def test_no_show_after_15_minutes(self):
        items = create_booking(self.client_user, [self.seat(3)], self.hour, self.at(1, 12), 1)
        mark_paid(items[0].payment)
        Booking.objects.update(start=timezone.now() - timedelta(minutes=16), end=timezone.now() + timedelta(minutes=44))
        self.assertEqual(run_regulations()['no_show'], 1)

    def test_arrival_credits_gizmo_once(self):
        items = create_booking(self.client_user, [self.seat(3)], self.hour, self.at(1, 12), 2)
        mark_paid(items[0].payment)
        mark_arrived(self.admin_user, items[0].group)
        self.assertEqual(get_balance(self.client_user), items[0].price)
        from gizmo.client import credit_payment
        credit_payment(items[0].payment)  # повторное зачисление не удваивает баланс
        self.assertEqual(get_balance(self.client_user), items[0].price)
