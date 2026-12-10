"""
telegram_bot/webhook.py

Webhook dispatcher helper for the Sherik Topish Telegram bot.
The actual HTTP endpoint lives in telegram_bot/views.py (TelegramWebhookView).
This module re-exports the bot instance so other modules can import from one place.
"""
from telegram_bot.bot import bot  # noqa: F401 — re-export

__all__ = ["bot"]
