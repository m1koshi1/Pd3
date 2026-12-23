"""Страницы: регистрация с кодом из SMS, вход, доступ к служебному интерфейсу."""
from django.urls import reverse

from accounts.models import User

from .base import ClubTestCase


class PagesTests(ClubTestCase):
    def test_public_pages_open(self):
        for name, args in [('club:home', []), ('club:hall', []), ('club:seat', [3]), ('club:prices', []),
                           ('club:contacts', []), ('club:privacy', []), ('bookings:api_hall', [])]:
            with self.subTest(name):
                self.assertEqual(self.client.get(reverse(name, args=args)).status_code, 200)

    def test_booking_requires_login(self):
        response = self.client.get(reverse('bookings:book', args=[3]))
        self.assertRedirects(response, f"{reverse('accounts:login')}?next={reverse('bookings:book', args=[3])}")

    def test_registration_with_sms_code(self):
        response = self.client.post(reverse('accounts:register'), {
            'name': 'Иван', 'phone': '8 (913) 000-11-22', 'password': 'Kl0ub-pass-1', 'password2': 'Kl0ub-pass-1', 'consent': 'on'})
        self.assertRedirects(response, reverse('accounts:register_confirm'))
        code = self.client.session['pending_registration']['code']
        wrong = '0000' if code != '0000' else '1111'
        self.client.post(reverse('accounts:register_confirm'), {'code': wrong})
        self.assertFalse(User.objects.filter(phone='+79130001122').exists())
        response = self.client.post(reverse('accounts:register_confirm'), {'code': code})
        self.assertRedirects(response, reverse('accounts:cabinet'))
        user = User.objects.get(phone='+79130001122')
        self.assertIsNotNone(user.consent_at)
        self.assertNotEqual(user.password, 'Kl0ub-pass-1')  # пароль хранится в виде хеша

    def test_registration_requires_consent(self):
        response = self.client.post(reverse('accounts:register'), {
            'name': 'Иван', 'phone': '+79130001122', 'password': 'Kl0ub-pass-1', 'password2': 'Kl0ub-pass-1'})
        self.assertContains(response, 'согласия')

    def test_staff_pages_need_role(self):
        self.client.force_login(self.client_user)
        self.assertEqual(self.client.get(reverse('staff:shift')).status_code, 403)
        self.client.force_login(self.admin_user)
        self.assertEqual(self.client.get(reverse('staff:shift')).status_code, 200)

    def test_employee_login_redirects_to_staff(self):
        response = self.client.post(reverse('accounts:login'), {'phone': '+7 900 111-22-44', 'password': 'pass-Strong-123'})
        self.assertRedirects(response, reverse('staff:shift'))
