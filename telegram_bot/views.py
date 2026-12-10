import json
import logging
import threading
import time
import urllib.request
import telebot
import os
from django.core.cache import cache
from django.db import close_old_connections, connections
from django.http import HttpResponse, JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator
from django.views import View
from rest_framework.throttling import BaseThrottle
from rest_framework.exceptions import Throttled
from telegram_bot.bot import bot
from telegram_bot.throttles import TelegramWebhookThrottle, TelegramWebhookSecretTokenValidator

logger = logging.getLogger(__name__)

# Webhook xavfsizlik maxfiy kaliti
TELEGRAM_WEBHOOK_SECRET = os.environ.get("TELEGRAM_WEBHOOK_SECRET", "sherik_secure_bot_token_2026_webhook").strip()

# Render bepul serverini doimo uyg'oq tutish (har 4 daqiqada ping)
_keep_alive_started = False

def _start_keep_alive():
    global _keep_alive_started
    if _keep_alive_started:
        return
    _keep_alive_started = True

    def _loop():
        time.sleep(10)
        urls = [
            "https://sherik-frontend.onrender.com",
            "https://sherik-backend.onrender.com/api/v1/listings/",
        ]
        while True:
            for url in urls:
                try:
                    urllib.request.urlopen(url, timeout=15).close()
                except Exception:
                    pass
            time.sleep(240)  # Har 4 daqiqada ping

    t = threading.Thread(target=_loop, daemon=True)
    t.start()

_start_keep_alive()


_SEEN_UPDATES_FALLBACK = {}
_SEEN_UPDATES_LOCK = threading.Lock()
_UPDATE_DEDUP_TTL = 300


def _mark_update_seen_in_memory(update_id) -> bool:
    now = time.monotonic()
    with _SEEN_UPDATES_LOCK:
        expired = [k for k, exp in _SEEN_UPDATES_FALLBACK.items() if exp <= now]
        for k in expired:
            _SEEN_UPDATES_FALLBACK.pop(k, None)
        if update_id in _SEEN_UPDATES_FALLBACK:
            return False
        _SEEN_UPDATES_FALLBACK[update_id] = now + _UPDATE_DEDUP_TTL
        return True


def _mark_update_seen(update_id) -> bool:
    """Takroriy update_id ni aniqlaydi; birinchi marta bo'lsa True qaytaradi."""
    if update_id is None:
        return True
    cache_key = f"tg_webhook_update:{update_id}"
    try:
        if cache.add(cache_key, 1, timeout=_UPDATE_DEDUP_TTL):
            return True
        # django_redis IGNORE_EXCEPTIONS=True bo'lganda Redis ishlamasa cache.add False/None qaytaradi,
        # lekin cache.get ham None beradi — bu holatda in-memory fallback ishlatiladi.
        if cache.get(cache_key) is not None:
            return False
    except Exception as exc:
        logger.warning(f"Webhook kesh xatosi (fallback ishlatilmoqda): {exc}")
    return _mark_update_seen_in_memory(update_id)


def _close_connections_if_safe() -> None:
    """Faol atomic tranzaksiya (masalan TestCase) bo'lmaganda eski DB ulanishlarini yopadi."""
    if any(getattr(conn, "in_atomic_block", False) for conn in connections.all(initialized_only=True)):
        return
    close_old_connections()


@method_decorator(csrf_exempt, name='dispatch')
class TelegramWebhookView(View):
    """
    Render serverida Telegram Bot Webhook so'rovlarini qabul qilish.
    Telegram to'g'ridan-to'g'ri ushbu endpointga xabar va tugma bosilishlarini yuboradi.
    
    Rate limiting: 60 so'rov/daqiqa
    Secret token validatsiyasi: X-Telegram-Bot-Api-Secret-Token header'i tekshiriladi
    """
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.throttle = TelegramWebhookThrottle()
        self.secret_validator = TelegramWebhookSecretTokenValidator()
    
    def post(self, request, *args, **kwargs):
        # Rate limiting tekshirish
        try:
            if not self.throttle.throttle_success(request):
                self.throttle.throttle_failure(request)
        except Throttled as exc:
            logger.warning(f"Telegram webhook rate limit o'tdi: {exc.detail}")
            return JsonResponse(
                {"error": f"Rate limit o'tdi. {exc.wait} soniya kuting."},
                status=429
            )
        
        # Secret token validatsiyasi
        try:
            self.secret_validator.validate(request)
        except PermissionError as e:
            logger.warning(f"Ruxsat berilmagan webhook so'rovi: {e}")
            return HttpResponse("Forbidden", status=403)
        
        try:
            body = request.body.decode('utf-8')
            if not body:
                return HttpResponse(status=200)
            update = telebot.types.Update.de_json(body)
            if update:
                if not _mark_update_seen(getattr(update, 'update_id', None)):
                    return HttpResponse(status=200)

                # Agar buyruq kelsa (/start, /restart, /new), eski qadamlarni tozalash
                if update.message:
                    chat_id = update.message.chat.id
                    if update.message.text and update.message.text.startswith('/'):
                        bot.clear_step_handler_by_chat_id(chat_id)
                elif update.callback_query and update.callback_query.message:
                    chat_id = update.callback_query.message.chat.id
                    # Asosiy menyu, admin panel yoki bekor qilish bosilganda qadamlarni tozalash
                    cb_data = update.callback_query.data or ''
                    if (
                        cb_data in ['cancel_action', 'btn_back_to_menu', 'btn_new_listing', 'btn_browse_listings', 'btn_my_listings', 'btn_help', 'btn_admin_panel']
                        or cb_data.startswith('adm_')
                    ):
                        bot.clear_step_handler_by_chat_id(chat_id)

                bot.threaded = False
                bot.process_new_updates([update])
        except Exception as e:
            logger.error(f"Telegram webhook xatosi: {e}")
        finally:
            _close_connections_if_safe()
        return HttpResponse(status=200)

    def get(self, request, *args, **kwargs):
        setup = request.GET.get('setup')
        clear_tg = request.GET.get('clear_tg')
        secret_param = request.GET.get('secret', '')

        # Sozlash yoki o'chirish faqat admin yoki secret bilan
        if (setup or clear_tg) and not (request.user.is_authenticated and request.user.is_staff):
            if secret_param != TELEGRAM_WEBHOOK_SECRET:
                return JsonResponse({"error": "Ruxsat berilmadi: maxfiy kalit (secret) talab qilinadi."}, status=403)

        if clear_tg:
            try:
                from users.models import User
                User.objects.filter(email=f"tg_{clear_tg}@sherik.uz").update(phone_number='')
            except Exception:
                pass
        info = None
        setup_result = None
        target_url = "https://sherik-backend.onrender.com/api/v1/telegram-webhook/"

        try:
            wh = bot.get_webhook_info()
            if setup or wh.url != target_url:
                bot.remove_webhook()
                kwargs_wh = {"url": target_url, "drop_pending_updates": False}
                if TELEGRAM_WEBHOOK_SECRET:
                    kwargs_wh["secret_token"] = TELEGRAM_WEBHOOK_SECRET
                setup_result = bot.set_webhook(**kwargs_wh)
                wh = bot.get_webhook_info()
            info = {
                "url": wh.url,
                "has_custom_certificate": wh.has_custom_certificate,
                "pending_update_count": wh.pending_update_count,
                "last_error_date": wh.last_error_date,
                "last_error_message": wh.last_error_message,
            }
        except Exception as e:
            info = f"Error: {e}"

        return JsonResponse({
            "status": "active",
            "bot": "@SheriktopishBot",
            "setup_result": setup_result,
            "webhook_info": info
        })

