import os
import hmac
import hashlib
import time
import urllib.parse
import json
from django.db.models import Q
from .models import AdminActionLog, User


def get_client_ip(request):
    """So'rov yuborgan mijozning IP manzilini aniqlash."""
    if not request:
        return None
    x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
    if x_forwarded_for:
        return x_forwarded_for.split(',')[0].strip()
    return request.META.get('REMOTE_ADDR')


def log_admin_action(request_or_user, action: str, target_obj, details: str = ""):
    """Moderator va Admin harakatini jurnalga qayd qilish."""
    user = None
    ip_address = None

    if hasattr(request_or_user, 'user'):
        user = request_or_user.user
        ip_address = get_client_ip(request_or_user)
    else:
        user = request_or_user

    AdminActionLog.objects.create(
        user=user if getattr(user, 'is_authenticated', False) else None,
        action=action,
        target_model=target_obj.__class__.__name__,
        target_id=getattr(target_obj, 'id', None),
        target_repr=str(target_obj)[:250],
        details=details,
        ip_address=ip_address,
    )


def ensure_default_admin_access(
    default_email: str = 'admin@sherik.uz',
    default_password: str = 'SherikAdmin2026!Secure',
):
    """Superuser admin akkaunti faol va kirish huquqiga ega bo'lishini ta'minlaydi."""
    admin_email = (os.environ.get('ADMIN_EMAIL') or default_email).strip()
    env_password = os.environ.get('ADMIN_PASSWORD')

    user = User.objects.filter(email__iexact=admin_email).first()
    created = user is None
    if created:
        user = User(email=admin_email, first_name='Admin')

    changed = created
    for field in ('is_active', 'is_staff', 'is_superuser'):
        if not getattr(user, field):
            setattr(user, field, True)
            changed = True

    if env_password:
        user.set_password(env_password)
        changed = True
    elif created:
        user.set_password(default_password)
        changed = True

    if changed:
        user.save()

    owner_username = (os.environ.get('TELEGRAM_ADMIN_USERNAME', 'id_441') or '').strip().lstrip('@')
    if owner_username:
        User.objects.filter(
            Q(telegram_username__iexact=owner_username)
            | Q(telegram_username__iexact=f'@{owner_username}')
        ).update(is_active=True, is_staff=True, is_superuser=True)

    return user, created, bool(env_password)


def apply_closed_test_access_rules():
    """Yopiq test rejimida faqat @id_441 va superuserlarni faol qoldiradi."""
    admin_email = (os.environ.get('ADMIN_EMAIL') or 'admin@sherik.uz').strip().lower()
    kept = 0
    blocked = 0

    for user in User.objects.all():
        username = (getattr(user, 'telegram_username', '') or '').strip().lstrip('@').lower()
        email_lower = (getattr(user, 'email', '') or '').strip().lower()
        is_owner_tg = username == 'id_441'
        is_admin = bool(user.is_superuser) or email_lower == admin_email

        if is_owner_tg or is_admin:
            updated_fields = []
            if not user.is_active:
                user.is_active = True
                updated_fields.append('is_active')
            if (is_owner_tg or is_admin) and not user.is_staff:
                user.is_staff = True
                updated_fields.append('is_staff')
            if (is_owner_tg or is_admin) and not user.is_superuser:
                user.is_superuser = True
                updated_fields.append('is_superuser')
            if updated_fields:
                user.save(update_fields=updated_fields)
            kept += 1
        else:
            if user.is_active:
                user.is_active = False
                user.save(update_fields=['is_active'])
            blocked += 1

    return {'kept': kept, 'blocked': blocked}


def authenticate_or_create_telegram_user(
    telegram_id,
    first_name='',
    last_name='',
    username='',
    phone_number='',
    reset_phone=False,
):
    """Telegram foydalanuvchisini topadi, kerak bo'lsa yaratadi va blok holatini tekshiradi."""
    if not telegram_id:
        raise ValueError("telegram_id kiritilishi shart.")

    first_name = first_name or 'Foydalanuvchi'
    last_name = last_name or ''
    username = username or ''
    phone_number = phone_number or ''

    if os.environ.get('TELEGRAM_TEST_MODE', 'False').lower() == 'true':
        test_id = os.environ.get('TELEGRAM_TEST_ID', 'id_441').strip().lstrip('@').lower()
        clean_user = username.strip().lstrip('@').lower()
        if clean_user != test_id:
            raise PermissionError("Kechirasiz, platforma hozirda yopiq test rejimida.")

    email = f"tg_{telegram_id}@sherik.uz"
    user = User.objects.filter(email=email).first()

    if not user and username:
        clean_user = username.lstrip('@')
        user = User.objects.filter(telegram_username__iexact=f"@{clean_user}").first()

    owner_username = (os.environ.get('TELEGRAM_ADMIN_USERNAME', 'id_441') or '').strip().lstrip('@').lower()
    clean_tg_username = username.strip().lstrip('@').lower() if username else ''
    is_owner_handle = bool(owner_username and clean_tg_username == owner_username)

    if not user:
        user = User.objects.create(
            email=email,
            first_name=first_name,
            last_name=last_name,
            telegram_username=f"@{username.lstrip('@')}" if username else "",
            phone_number=phone_number,
            is_active=True,
            is_staff=is_owner_handle,
            is_superuser=is_owner_handle,
        )
        user.set_unusable_password()
        user.save()
        return user

    if not user.is_active:
        if user.blocked_reason:
            raise PermissionError(f"Hisobingiz bloklangan: {user.blocked_reason}")
        user.is_active = True
        updated = True
    else:
        updated = False

    if reset_phone:
        user.phone_number = ''
        updated = True
    elif phone_number and user.phone_number != phone_number:
        user.phone_number = phone_number
        updated = True

    if username:
        formatted_username = f"@{username.lstrip('@')}"
        if user.telegram_username != formatted_username:
            user.telegram_username = formatted_username
            updated = True

    if is_owner_handle and (not user.is_staff or not user.is_superuser):
        user.is_staff = True
        user.is_superuser = True
        updated = True

    if updated:
        user.save()

    return user


def verify_telegram_webapp_data(init_data: str, bot_token: str) -> dict:
    """
    Verify Telegram Mini App initData per official spec.
    Raises ValueError on invalid/expired data.
    Returns dict of verified fields on success.
    """
    parsed = dict(urllib.parse.parse_qsl(init_data, keep_blank_values=True))
    received_hash = parsed.pop('hash', None)
    if not received_hash:
        raise ValueError('Missing hash in initData')

    # Validate auth_date (must be within 24 hours)
    auth_date_str = parsed.get('auth_date')
    if not auth_date_str:
        raise ValueError('Missing auth_date in initData')
    try:
        auth_date = int(auth_date_str)
    except ValueError:
        raise ValueError('Invalid auth_date format')
    
    current_time = time.time()
    if current_time - auth_date > 86400:  # 24 hours in seconds
        raise ValueError('initData expired (auth_date too old)')

    # Build data-check string: sorted key=value pairs joined by \n
    data_check_string = '\n'.join(
        f'{k}={v}' for k, v in sorted(parsed.items())
    )

    # secret_key = HMAC_SHA256(key="WebAppData", message=bot_token)
    secret_key = hmac.new(
        b'WebAppData',
        bot_token.encode(),
        hashlib.sha256
    ).digest()

    # expected hash
    expected_hash = hmac.new(
        secret_key,
        data_check_string.encode(),
        hashlib.sha256
    ).hexdigest()

    if not hmac.compare_digest(expected_hash, received_hash):
        raise ValueError('Invalid initData hash')

    return parsed
