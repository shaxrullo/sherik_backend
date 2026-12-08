import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from users.services import apply_closed_test_access_rules

stats = apply_closed_test_access_rules()
print(
    f"Yakunlandi: {stats['kept']} ta faol (@id_441 va adminlar), "
    f"{stats['blocked']} ta foydalanuvchi bloklandi."
)
