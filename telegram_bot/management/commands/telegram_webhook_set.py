"""
Management command: telegram_webhook_set
Usage: python manage.py telegram_webhook_set <webhook_url>
Registers a Telegram Bot webhook via the Bot API.
"""
import os

from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = "Telegram Bot uchun webhook URL ni ro'yxatdan o'tkazadi (Telegram Bot API orqali)"

    def add_arguments(self, parser):
        parser.add_argument(
            "webhook_url",
            nargs="?",
            type=str,
            default=None,
            help="Webhook URL (masalan: https://sherik-backend.onrender.com/api/v1/telegram-webhook/). "
                 "Ko'rsatilmasa, settings.TELEGRAM_WEBHOOK_URL dan olinadi.",
        )
        parser.add_argument(
            "--drop-pending",
            action="store_true",
            default=False,
            help="Webhookni o'rnatishdan oldin kelgan yangilanishlarni o'chirish",
        )
        parser.add_argument(
            "--remove",
            action="store_true",
            default=False,
            help="Webhookni o'chirib tashlash (polling rejimiga qaytish uchun)",
        )
        parser.add_argument(
            "--info",
            action="store_true",
            default=False,
            help="Joriy webhook ma'lumotlarini ko'rsatish",
        )

    def handle(self, *args, **options):
        try:
            import telebot
        except ImportError as exc:
            raise CommandError(
                "pyTelegramBotAPI (telebot) o'rnatilmagan. "
                "'pip install pyTelegramBotAPI' buyrug'ini bajaring."
            ) from exc

        bot_token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
        if not bot_token or ":" not in bot_token:
            raise CommandError(
                "TELEGRAM_BOT_TOKEN muhit o'zgaruvchisi topilmadi yoki yaroqsiz. "
                ".env faylida TOKEN ni to'g'ri ko'rsating."
            )

        bot = telebot.TeleBot(bot_token)

        # -- Info mode --
        if options["info"]:
            info = bot.get_webhook_info()
            self.stdout.write(self.style.SUCCESS("=== Telegram Webhook Ma'lumotlari ==="))
            self.stdout.write(f"  URL           : {info.url or '(o\'rnatilmagan)'}")
            self.stdout.write(f"  Pending updates: {info.pending_update_count}")
            if info.last_error_message:
                self.stdout.write(
                    self.style.WARNING(f"  So'nggi xato    : {info.last_error_message}")
                )
            if info.last_error_date:
                self.stdout.write(f"  Xato sanasi    : {info.last_error_date}")
            return

        # -- Remove mode --
        if options["remove"]:
            bot.remove_webhook()
            self.stdout.write(self.style.SUCCESS("Webhook muvaffaqiyatli o'chirildi."))
            return

        # -- Set mode --
        webhook_url = options.get("webhook_url")
        if not webhook_url:
            from django.conf import settings
            webhook_url = getattr(settings, "TELEGRAM_WEBHOOK_URL", "").strip()
        if not webhook_url:
            raise CommandError(
                "Webhook URL ko'rsatilmagan. Buyruq argumenti yoki "
                "settings.TELEGRAM_WEBHOOK_URL orqali bering."
            )
        if not webhook_url.startswith("https://"):
            raise CommandError(
                f"Webhook URL HTTPS bo'lishi shart: {webhook_url}"
            )

        secret_token = os.environ.get(
            "TELEGRAM_WEBHOOK_SECRET",
            "sherik_secure_bot_token_2026_webhook",
        ).strip() or None

        self.stdout.write(f"Webhook o'rnatilmoqda: {webhook_url}")
        bot.remove_webhook()

        set_kwargs = {
            "url": webhook_url,
            "drop_pending_updates": options["drop_pending"],
        }
        if secret_token:
            set_kwargs["secret_token"] = secret_token

        result = bot.set_webhook(**set_kwargs)
        if result:
            self.stdout.write(
                self.style.SUCCESS(
                    f"Webhook muvaffaqiyatli o'rnatildi!\n"
                    f"  URL: {webhook_url}\n"
                    f"  Secret token: {'ha' if secret_token else "yo'q"}\n"
                    f"  Drop pending: {options['drop_pending']}"
                )
            )
        else:
            raise CommandError("Webhook o'rnatishda xatolik yuz berdi. Telegram javobini tekshiring.")
