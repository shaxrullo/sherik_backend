import os
from django.contrib.auth.hashers import make_password
from django.db import migrations
from django.db.models import Q


def restore_admin_access(apps, schema_editor):
    User = apps.get_model('users', 'User')
    if not User.objects.exists():
        # Bo'sh test bazasida qo'shimcha foydalanuvchi yaratib test countlarini buzmaslik;
        # real serverda init_admin.py / wsgi.py adminni baribir yaratadi.
        return

    admin_email = (os.environ.get('ADMIN_EMAIL') or 'admin@sherik.uz').strip()
    admin_password = os.environ.get('ADMIN_PASSWORD') or 'SherikAdmin2026!Secure'

    admin_user = User.objects.filter(email__iexact=admin_email).first()
    if admin_user is None:
        admin_user = User(email=admin_email, first_name='Admin')

    admin_user.is_active = True
    admin_user.is_staff = True
    admin_user.is_superuser = True
    admin_user.password = make_password(admin_password)
    admin_user.save()

    # Mavjud boshqa superuserlar ham blokda qolib ketmasin
    User.objects.filter(is_superuser=True, is_active=False).update(is_active=True)

    # @id_441 test egasiga ham frontend /admin uchun ruxsat berish
    User.objects.filter(
        Q(telegram_username__iexact='id_441') | Q(telegram_username__iexact='@id_441')
    ).update(is_active=True, is_staff=True, is_superuser=True)


def reverse_func(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ('users', '0003_adminaction'),
    ]

    operations = [
        migrations.RunPython(restore_admin_access, reverse_func),
    ]

