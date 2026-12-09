from unittest.mock import patch
from django.test import TestCase
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from users.models import User


class TelegramOpenAccessTests(TestCase):
    """TelegramAuthView barcha foydalanuvchilar uchun ochiqligi testlari."""

    def setUp(self):
        self.client = APIClient()
        self.url = reverse('auth:telegram_auth')

    def test_telegram_auth_allows_ordinary_user_without_restriction(self):
        response = self.client.post(
            self.url,
            {
                'telegram_id': 777111222,
                'first_name': 'Azizbek',
                'username': 'azizbek_talaba',
            },
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('access', response.data)
        self.assertIn('refresh', response.data)

        user = User.objects.get(email='tg_777111222@sherik.uz')
        self.assertTrue(user.is_active)

    def test_telegram_auth_allows_user_without_username(self):
        response = self.client.post(
            self.url,
            {
                'telegram_id': 888333444,
                'first_name': 'Madina',
                'username': '',
            },
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('access', response.data)

    def test_telegram_auth_reactivates_test_blocked_user_without_reason(self):
        user = User.objects.create_user(
            email='tg_555666777@sherik.uz',
            password='StrongPassword123!',
            first_name='Sardor',
            telegram_username='@sardor_uz',
            is_active=False,
            blocked_reason='',
        )
        response = self.client.post(
            self.url,
            {
                'telegram_id': 555666777,
                'first_name': 'Sardor',
                'username': 'sardor_uz',
            },
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        user.refresh_from_db()
        self.assertTrue(user.is_active)

    def test_telegram_auth_keeps_moderator_blocked_user_forbidden(self):
        User.objects.create_user(
            email='tg_999111000@sherik.uz',
            password='StrongPassword123!',
            first_name='Spammer',
            telegram_username='@spam_user',
            is_active=False,
            blocked_reason="Qoidabuzarlik",
        )
        response = self.client.post(
            self.url,
            {
                'telegram_id': 999111000,
                'first_name': 'Spammer',
                'username': 'spam_user',
            },
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_telegram_auth_respects_explicit_test_mode_env(self):
        with patch.dict('os.environ', {'TELEGRAM_TEST_MODE': 'True', 'TELEGRAM_TEST_ID': 'id_441'}):
            blocked = self.client.post(
                self.url,
                {'telegram_id': 111222333, 'first_name': 'Other', 'username': 'other_user'},
                format='json',
            )
            allowed = self.client.post(
                self.url,
                {'telegram_id': 444555666, 'first_name': 'Owner', 'username': 'id_441'},
                format='json',
            )
        self.assertEqual(blocked.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(allowed.status_code, status.HTTP_200_OK)

