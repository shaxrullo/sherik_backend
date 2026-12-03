"""
Telegram Webhook Tests

Webhook rate limiting va secret token validatsiyasi testlari.
"""

import json
import os
import time
from django.test import TestCase, override_settings
from django.urls import reverse
from rest_framework.test import APIClient
import telebot


class TelegramWebhookSecretTokenTests(TestCase):
    """Telegram webhook secret token validatsiyasi testlari."""
    
    def setUp(self):
        self.client = APIClient()
        self.webhook_url = reverse('telegram-webhook')
        self.valid_secret = os.environ.get('TELEGRAM_WEBHOOK_SECRET', 'sherik_secure_bot_token_2026_webhook')
    
    def test_reject_webhook_without_secret_token(self):
        """Secret token'siz webhook so'rovini rad etish."""
        # To'g'ri Telegram update JSON'i, lekin secret token'siz
        update_data = {
            'update_id': 123456789,
            'message': {
                'message_id': 1,
                'date': int(time.time()),
                'chat': {'id': 441, 'type': 'private'},
                'from': {'id': 441, 'is_bot': False, 'first_name': 'Test'},
                'text': '/start',
            }
        }
        
        res = self.client.post(
            self.webhook_url,
            data=json.dumps(update_data),
            content_type='application/json',
            HTTP_X_TELEGRAM_BOT_API_SECRET_TOKEN=''
        )
        
        # 403 Forbidden qaytarish kerak
        self.assertEqual(res.status_code, 403)
    
    def test_reject_webhook_with_invalid_secret_token(self):
        """Noto'g'ri secret token bilan webhook so'rovini rad etish."""
        update_data = {
            'update_id': 123456789,
            'message': {
                'message_id': 1,
                'date': int(time.time()),
                'chat': {'id': 441, 'type': 'private'},
                'from': {'id': 441, 'is_bot': False, 'first_name': 'Test'},
                'text': '/start',
            }
        }
        
        res = self.client.post(
            self.webhook_url,
            data=json.dumps(update_data),
            content_type='application/json',
            HTTP_X_TELEGRAM_BOT_API_SECRET_TOKEN='wrong_secret_token'
        )
        
        # 403 Forbidden qaytarish kerak
        self.assertEqual(res.status_code, 403)
    
    def test_accept_webhook_with_valid_secret_token(self):
        """To'g'ri secret token bilan webhook so'rovini qabul qilish."""
        update_data = {
            'update_id': 123456789,
            'message': {
                'message_id': 1,
                'date': int(time.time()),
                'chat': {'id': 441, 'type': 'private'},
                'from': {'id': 441, 'is_bot': False, 'first_name': 'Test'},
                'text': '/start',
            }
        }
        
        res = self.client.post(
            self.webhook_url,
            data=json.dumps(update_data),
            content_type='application/json',
            HTTP_X_TELEGRAM_BOT_API_SECRET_TOKEN=self.valid_secret
        )
        
        # 200 OK qaytarish kerak (xatoga qaytmasin)
        self.assertEqual(res.status_code, 200)


class TelegramWebhookRateLimitTests(TestCase):
    """Telegram webhook rate limiting testlari."""
    
    def setUp(self):
        self.client = APIClient()
        self.webhook_url = reverse('telegram-webhook')
        self.valid_secret = os.environ.get('TELEGRAM_WEBHOOK_SECRET', 'sherik_secure_bot_token_2026_webhook')
    
    @override_settings(CACHES={
        'default': {
            'BACKEND': 'django.core.cache.backends.locmem.LocMemCache',
            'LOCATION': 'unique-test-cache',
        }
    })
    def test_webhook_rate_limit_exceeded(self):
        """Rate limit o'tganida 429 qaytarish."""
        # Rate limit o'tkazish uchun 61 ta so'rov yuboramiz (limit 60/daqiqa)
        update_data = {
            'update_id': 123456789,
            'message': {
                'message_id': 1,
                'date': int(time.time()),
                'chat': {'id': 441, 'type': 'private'},
                'from': {'id': 441, 'is_bot': False, 'first_name': 'Test'},
                'text': '/start',
            }
        }
        
        # Avval 60 ta so'rovni yuborish (ruxsat beriladi)
        for i in range(60):
            res = self.client.post(
                self.webhook_url,
                data=json.dumps(update_data),
                content_type='application/json',
                HTTP_X_TELEGRAM_BOT_API_SECRET_TOKEN=self.valid_secret
            )
            # 200 OK bo'lishi kerak
            self.assertEqual(res.status_code, 200, f"Request {i+1} qilmadi")
        
        # 61-chi so'rov rad etilishi kerak (429 Too Many Requests)
        res_throttled = self.client.post(
            self.webhook_url,
            data=json.dumps(update_data),
            content_type='application/json',
            HTTP_X_TELEGRAM_BOT_API_SECRET_TOKEN=self.valid_secret
        )
        
        self.assertEqual(res_throttled.status_code, 429)
        # Xatoning matnida "rate" bo'lishi kerak
        self.assertIn('rate', str(res_throttled.content).lower())
