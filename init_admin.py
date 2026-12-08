import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from users.services import ensure_default_admin_access

user, created, used_env_password = ensure_default_admin_access()

if created:
    print(f'>>> Superuser {user.email} muvaffaqiyatli yaratildi!')
elif used_env_password:
    print(f'>>> Superuser {user.email} paroli va faolligi yangilandi!')
else:
    print(f'>>> Superuser {user.email} faolligi tekshirildi!')


