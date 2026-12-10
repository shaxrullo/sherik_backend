"""
Telegram Webhook Rate Limiting Throttles

Telegram webhook'iga kelib tushadigan so'rovlarni cheklovga olib, 
DoS (Denial of Service) va abuse'dan himoya qilish.
"""

from rest_framework.throttling import BaseThrottle
from rest_framework.exceptions import Throttled
import time
import os
from django.core.cache import cache

# Rate limiting parametrlari
TELEGRAM_WEBHOOK_RATE_LIMIT = int(os.environ.get('TELEGRAM_WEBHOOK_RATE_LIMIT', 60))  # 60 so'rov/daqiqa
TELEGRAM_WEBHOOK_RATE_WINDOW = 60  # 1 daqiqa ichidagi


class TelegramWebhookThrottle(BaseThrottle):
    """
    Telegram Webhook rate limiting throttle.
    
    Cheklovlar:
    - Maksimum 60 so'rov har 1 daqiqa ichida
    - Cache orqali implementatsiya qilingan (memory, redis, yoki boshqa)
    - Agar limit o'tsa, 429 Too Many Requests qaytaradi
    """
    
    cache_format = 'telegram_webhook_throttle_%(ident)s'
    scope = 'telegram_webhook'
    
    def __init__(self):
        self.rate = TELEGRAM_WEBHOOK_RATE_LIMIT
        self.window = TELEGRAM_WEBHOOK_RATE_WINDOW
    
    def get_cache_key(self, request):
        """
        Cache key yaratish.
        Telegram webhook uchun IP address yoki webhook URL'si bo'yicha gruplyash.
        """
        # Telegram webhook'dan kelib tushadigan so'rovlar faqat Telegram serverlaridan kelyapti
        # Shuning uchun IP address o'rniga "telegram_webhook" identifier ishlatamiz
        ident = "telegram_webhook"
        return self.cache_format % {'ident': ident}
    
    def throttle_success(self, request):
        """
        So'rov ruxsat berilishi kerakligini tekshirish.
        
        Returns:
            True - so'rov ruxsat beriladi
            False - so'rov rad etiladi (rate limit o'tdi)
        """
        cache_key = self.get_cache_key(request)
        
        if cache_key is None:
            return True
        
        # Cache'dan so'rovlar soni va vaqtni olish
        throttle_data = cache.get(cache_key, {'count': 0, 'timestamp': time.time()})
        if not isinstance(throttle_data, dict) or 'timestamp' not in throttle_data:
            throttle_data = {'count': 0, 'timestamp': time.time()}
        now = time.time()
        
        # Agar vaqt oynasi tugagan bo'lsa, hisobni reset qilish
        if now - throttle_data['timestamp'] >= self.window:
            throttle_data = {'count': 0, 'timestamp': now}
        
        # So'rovlar sonini oshirish
        throttle_data['count'] += 1
        
        # Cache'ga saqlash
        cache.set(cache_key, throttle_data, self.window + 1)
        
        # Rate limitga tekshirish
        if throttle_data['count'] > self.rate:
            self.throttle_rate = self.rate
            self.throttle_num_requests = throttle_data['count']
            self.throttle_duration = int(self.window - (now - throttle_data['timestamp']))
            return False
        
        return True
    
    def throttle_failure(self, request):
        """
        Rate limit o'tganida xato qaytarish.
        """
        cache_key = self.get_cache_key(request)
        throttle_data = cache.get(cache_key, {})
        
        wait_time = int(self.window - (time.time() - throttle_data.get('timestamp', time.time())))
        wait_time = max(1, wait_time)  # Kamida 1 soniya kutish kerak
        
        raise Throttled(
            wait=wait_time,
            detail=f"Telegram webhook rate limitiga tekdiginiz. {wait_time} soniya kuting."
        )


class TelegramWebhookSecretTokenValidator:
    """
    Telegram webhook secret token validatorsi.
    
    Telegram yuborgan X-Telegram-Bot-Api-Secret-Token header'ini tekshiradi.
    """
    
    def __init__(self):
        self.secret_token = os.environ.get('TELEGRAM_WEBHOOK_SECRET', 'sherik_secure_bot_token_2026_webhook').strip()
    
    def validate(self, request):
        """
        Secret token'ni validatsiya qilish.
        
        Args:
            request: Django HTTP request
        
        Returns:
            True - token to'g'ri
            False - token noto'g'ri
        
        Raises:
            PermissionError - agar token noto'g'ri bo'lsa
        """
        token_header = request.headers.get('X-Telegram-Bot-Api-Secret-Token', '')
        
        if self.secret_token and token_header != self.secret_token:
            raise PermissionError("Telegram webhook secret token noto'g'ri yoki yo'q!")
        
        return True
