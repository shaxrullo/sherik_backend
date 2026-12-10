"""
WSGI config for config project.

It exposes the WSGI callable as a module-level variable named ``application``.

For more information on this file, see
https://docs.djangoproject.com/en/5.1/howto/deployment/wsgi/
"""

import os
import sys
import logging

from django.core.wsgi import get_wsgi_application

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')

application = get_wsgi_application()

# Render Free Plan va har qanday serverda avtomatik migratsiya va admin yaratish
try:
    from django.core.management import call_command
    call_command('migrate', interactive=False)

    from users.services import ensure_default_admin_access

    user, created, used_env_password = ensure_default_admin_access()
    if used_env_password:
        print(f'>>> Auto-migration: Admin faolligi va paroli yangilandi: {user.email} <<<', file=sys.stdout)
    elif created:
        print(f'>>> Auto-migration: Yangi admin yaratildi: {user.email} <<<', file=sys.stdout)
    else:
        print('>>> Auto-migration muvaffaqiyatli bajarildi! <<<', file=sys.stdout)
except Exception as e:
    logging.exception('WSGI auto-migration error: %s', e)

# Render muhitida webhook URL va TELEGRAM_WEBHOOK_SECRET ni avtomatik sinxronlashtirish
# (Render Environment Variable o'zgarganda build.sh qayta ishlamasligi mumkin)
if os.environ.get('RENDER') or os.environ.get('RENDER_EXTERNAL_HOSTNAME'):
    import threading

    def _sync_webhook_on_boot():
        try:
            from telegram_bot.config import get_bot_token
            from telegram_bot.views import bot, TELEGRAM_WEBHOOK_SECRET

            if not get_bot_token():
                return
            target_url = (
                os.environ.get(
                    'TELEGRAM_WEBHOOK_URL',
                    'https://sherik-backend.onrender.com/api/v1/telegram-webhook/',
                ).strip()
            )
            kwargs_wh = {'url': target_url, 'drop_pending_updates': False}
            if TELEGRAM_WEBHOOK_SECRET:
                kwargs_wh['secret_token'] = TELEGRAM_WEBHOOK_SECRET
            bot.set_webhook(**kwargs_wh)
            print('>>> Telegram webhook va secret_token muvaffaqiyatli sinxronlashtirildi <<<', file=sys.stdout)
        except Exception as exc:
            logging.warning('WSGI webhook sync ogohlantirish: %s', exc)

    threading.Thread(target=_sync_webhook_on_boot, daemon=True).start()
