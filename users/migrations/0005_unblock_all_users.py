from django.db import migrations


def unblock_test_restricted_users(apps, schema_editor):
    User = apps.get_model('users', 'User')
    if not User.objects.exists():
        return
    # Yopiq test rejimi sababli is_active=False qilingan foydalanuvchilarni qayta faollashtirish;
    # moderator tomonidan sabab bilan bloklangan (blocked_reason bo'sh bo'lmagan) hisoblar blokda qoladi.
    User.objects.filter(is_active=False, blocked_reason='').update(is_active=True)


def reverse_func(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ('users', '0004_restore_admin_access'),
    ]

    operations = [
        migrations.RunPython(unblock_test_restricted_users, reverse_func),
    ]

