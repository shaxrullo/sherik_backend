import html
import logging
import os
import re
import threading
import requests
from django.conf import settings
from django.db import transaction

logger = logging.getLogger(__name__)

_TG_EMAIL_RE = re.compile(r"^tg_(-?\d+)@sherik\.uz$", re.IGNORECASE)


def _get_bot_token() -> str:
    raw = (
        getattr(settings, "TELEGRAM_BOT_TOKEN", None)
        or os.environ.get("TELEGRAM_BOT_TOKEN")
        or ""
    )
    return str(raw).strip().strip('"').strip("'").strip()


def _get_mini_app_url() -> str:
    raw = (
        getattr(settings, "MINI_APP_URL", None)
        or os.environ.get("MINI_APP_URL")
        or "https://sherik-frontend.onrender.com"
    )
    return str(raw).strip().rstrip("/")


def get_user_telegram_id(user):
    """Foydalanuvchidan Telegram ID ni oladi (maydon yoki tg_<id>@sherik.uz emaildan)."""
    if not user:
        return None
    tg_id = getattr(user, "telegram_id", None)
    if tg_id:
        return tg_id
    email = (getattr(user, "email", "") or "").strip()
    match = _TG_EMAIL_RE.match(email)
    if match:
        return int(match.group(1))
    return None


def escape_html(value: str | None) -> str:
    """Foydalanuvchi matnini Telegram HTML parse_mode uchun xavfsiz qiladi."""
    return html.escape(str(value or ""), quote=False)


def build_mini_app_markup(path: str = "") -> dict:
    """Mini App ochuvchi inline web_app tugmasini yaratadi."""
    base_url = _get_mini_app_url()
    clean_path = f"/{path.lstrip('/')}" if path else ""
    return {
        "inline_keyboard": [
            [
                {
                    "text": "📱 Ilovani ochish",
                    "web_app": {"url": f"{base_url}{clean_path}"},
                }
            ]
        ]
    }


def send_message(
    telegram_id,
    text: str,
    reply_markup: dict | None = None,
    escape_text: bool = True,
) -> bool:
    """Telegram Bot API orqali foydalanuvchiga xabar yuboradi (istisno chiqarmaydi)."""
    if telegram_id is None or str(telegram_id).strip() == "":
        return False

    token = _get_bot_token()
    if not token or ":" not in token:
        logger.warning("TELEGRAM_BOT_TOKEN sozlanmagan; Telegram xabari yuborilmadi.")
        return False

    safe_text = escape_html(text) if escape_text else text
    payload = {
        "chat_id": telegram_id,
        "text": safe_text,
        "parse_mode": "HTML",
        "reply_markup": reply_markup if reply_markup is not None else build_mini_app_markup(),
    }

    url = f"https://api.telegram.org/bot{token}/sendMessage"
    try:
        response = requests.post(url, json=payload, timeout=5)
        if not response.ok:
            logger.warning(
                "Telegram xabari yuborilmadi (chat_id=%s, status=%s): %s",
                telegram_id,
                response.status_code,
                response.text[:200],
            )
            return False
        return True
    except requests.exceptions.Timeout:
        logger.error("Telegram Bot API so'rovi vaqti tugadi (chat_id=%s).", telegram_id)
        return False
    except requests.exceptions.RequestException as exc:
        logger.error("Telegram Bot API tarmoq xatosi (chat_id=%s): %s", telegram_id, exc)
        return False
    except Exception as exc:
        logger.error("Telegram xabarini yuborishda kutilmagan xato (chat_id=%s): %s", telegram_id, exc)
        return False


def _send_in_background(
    telegram_id,
    text: str,
    reply_markup: dict | None = None,
    escape_text: bool = True,
) -> None:
    thread = threading.Thread(
        target=send_message,
        args=(telegram_id, text),
        kwargs={"reply_markup": reply_markup, "escape_text": escape_text},
        daemon=True,
    )
    thread.start()


def schedule_user_notification(
    user,
    text: str,
    web_app_path: str = "",
    escape_text: bool = True,
) -> None:
    """Tranzaksiya commit bo'lgach fonda Telegram xabari yuboradi."""
    telegram_id = get_user_telegram_id(user)
    if not telegram_id:
        return

    markup = build_mini_app_markup(web_app_path)
    transaction.on_commit(
        lambda: _send_in_background(
            telegram_id,
            text,
            reply_markup=markup,
            escape_text=escape_text,
        )
    )


def notify_listing_approved(listing) -> None:
    title = escape_html(listing.title)
    text = f"E'loningiz tasdiqlandi va saytda ko'rinadi: {title}"
    schedule_user_notification(
        listing.author,
        text,
        web_app_path=f"/listings/{listing.id}",
        escape_text=False,
    )


def notify_listing_rejected(listing, reason: str = "") -> None:
    title = escape_html(listing.title)
    clean_reason = escape_html(reason.strip() if reason else "Ko'rsatilmagan")
    text = f"E'loningiz rad etildi: {title}\nSabab: {clean_reason}"
    schedule_user_notification(
        listing.author,
        text,
        web_app_path="/my/listings",
        escape_text=False,
    )


def notify_user_blocked(user) -> None:
    schedule_user_notification(
        user,
        "Hisobingiz bloklandi.",
        web_app_path="",
        escape_text=False,
    )

