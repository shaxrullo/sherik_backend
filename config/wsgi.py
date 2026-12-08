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
