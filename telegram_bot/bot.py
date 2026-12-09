"""
Sherik Topish — Telegram Bot
Bot: @SheriktopishBot
"""
import html
import json
import logging
import os
import threading
import time
import urllib.request
from types import SimpleNamespace
import telebot
from telebot import types, apihelper

from telegram_bot.config import get_bot_token

apihelper.ENABLE_MIDDLEWARE = True

BOT_TOKEN = get_bot_token()
if not BOT_TOKEN or ":" not in BOT_TOKEN:
    import logging
    logging.getLogger(__name__).warning("TELEGRAM_BOT_TOKEN muhit o'zgaruvchisi topilmadi yoki yaroqsiz formatda.")
    BOT_TOKEN = "0000000000:dummy_unconfigured_token"

API_BASE_URL = os.environ.get("API_BASE_URL", "https://sherik-backend.onrender.com/api/v1")
MINI_APP_URL = os.environ.get("MINI_APP_URL", "https://sherik-frontend.onrender.com")

bot = telebot.TeleBot(BOT_TOKEN, parse_mode="HTML")

# Shaharlar ro'yxati (ID lar DB ga mos)
CITIES = [
    (1, "Toshkent"), (2, "Samarqand"), (3, "Buxoro"), (4, "Andijon"),
    (5, "Namangan"), (6, "Farg'ona"), (7, "Qashqadaryo"), (8, "Surxondaryo"),
    (9, "Xorazm"), (10, "Jizzax"), (11, "Sirdaryo"), (12, "Navoiy"),
    (13, "Qoraqalpog'iston")
]

CITY_DISTRICTS = {
    1: [
        (1, "Yunusobod"), (2, "Chilonzor"), (3, "Yakkasaroy"), (4, "Mirzo Ulug'bek"),
        (5, "Shayxontohur"), (6, "Uchtepa"), (7, "Olmazor"), (8, "Bektemir"),
        (9, "Sergeli"), (10, "Yangihayot"), (11, "Mirobod"), (12, "Yashnobod")
    ],
    2: [
        (13, "Samarqand shahri"), (14, "Urgut"), (15, "Bulungur"), (16, "Kattaqo'rg'on"),
        (17, "Narpay"), (18, "Paxtachi"), (19, "Payariq"), (20, "Pastdarg'om")
    ],
    3: [
        (21, "Buxoro shahri"), (22, "G'ijduvon"), (23, "Kogon"), (24, "Qorovulbozor"),
        (25, "Romitan"), (26, "Shofirkon"), (27, "Vobkent")
    ],
    4: [
        (28, "Andijon shahri"), (29, "Asaka"), (30, "Baliqchi"), (31, "Bo'z"),
        (32, "Jalaquduq"), (33, "Marhamat"), (34, "Oltinkul"), (35, "Paxtaobod"),
        (36, "Qo'rg'ontepa"), (37, "Shahrixon"), (38, "Xo'jaobod")
    ],
    5: [
        (39, "Namangan shahri"), (40, "Chortoq"), (41, "Chust"), (42, "Kosonsoy"),
        (43, "Mingbuloq"), (44, "Norin"), (45, "Pop"), (46, "To'raqo'rg'on"),
        (47, "Uchqo'rg'on"), (48, "Uychi"), (49, "Yangiqo'rg'on")
    ],
    6: [
        (50, "Farg'ona shahri"), (51, "Beshariq"), (52, "Bog'dod"), (53, "Buvayda"),
        (54, "Dang'ara"), (55, "Furqat"), (56, "Qo'shtepa"), (57, "Quva"),
        (58, "Rishton"), (59, "So'x"), (60, "Toshloq"), (61, "Uchko'prik"), (62, "Yozyovon")
    ],
    7: [
        (63, "Qarshi"), (64, "Chiroqchi"), (65, "Dehqonobod"), (66, "G'uzor"),
        (67, "Kamashi"), (68, "Kasbi"), (69, "Kitob"), (70, "Koson"),
        (71, "Mirishkor"), (72, "Muborak"), (73, "Nishon"), (74, "Shahrisabz")
    ],
    8: [
        (75, "Termiz"), (76, "Angor"), (77, "Bandixon"), (78, "Boysun"),
        (79, "Denov"), (80, "Jarqo'rg'on"), (81, "Qiziriq"), (82, "Qumqo'rg'on"),
        (83, "Muzrabot"), (84, "Oltinsoy"), (85, "Sariosiyo"), (86, "Sherobod"), (87, "Uzun")
    ],
    9: [
        (88, "Urganch"), (89, "Bog'ot"), (90, "Gurlan"), (91, "Xonqa"),
        (92, "Xiva"), (93, "Hazorasp"), (94, "Shovot"), (95, "Tuproqqal'a"),
        (96, "Yangiariq"), (97, "Yangibozor")
    ],
    10: [
        (98, "Jizzax shahri"), (99, "Arnasoy"), (100, "Baxmal"), (101, "Do'stlik"),
        (102, "Forish"), (103, "G'allaorol"), (104, "Mirzacho'l"), (105, "Paxtakor"),
        (106, "Sharof Rashidov"), (107, "Yangiobod"), (108, "Zafarobod")
    ],
    11: [
        (109, "Guliston"), (110, "Boyovut"), (111, "Mirzaobod"), (112, "Oqoltin"),
        (113, "Sardoba"), (114, "Sayxunobod"), (115, "Shirin"), (116, "Xovos")
    ],
    12: [
        (117, "Navoiy shahri"), (118, "Karmana"), (119, "Konimex"), (120, "Navbahor"),
        (121, "Nurota"), (122, "Tomdi"), (123, "Uchquduq"), (124, "Xatirchi"), (125, "Zarafshon")
    ],
    13: [
        (126, "Nukus"), (127, "Amudaryo"), (128, "Beruniy"), (129, "Chimboy"),
        (130, "Ellikkala"), (131, "Kegeyli"), (132, "Mo'ynoq"), (133, "Nukus tumani"),
        (134, "Qanliko'l"), (135, "Qo'ng'irot"), (136, "Shumanay"), (137, "Taxtako'pir"),
        (138, "To'rtko'l"), (139, "Xo'jayli")
    ]
}

# Vaqtinchalik foydalanuvchi ma'lumotlari saqlash (state)
user_drafts = {}


def _keep_alive_loop():
    """Render bepul tarifida sayt va backend uxlab qolmasligi uchun fon rejimida har 5 daqiqada ping yuboradi."""
    time.sleep(3)
    while True:
        for url in [MINI_APP_URL, f"{API_BASE_URL}/listings/"]:
            try:
                urllib.request.urlopen(url, timeout=15).close()
            except Exception:
                pass
        time.sleep(300)  # 5 daqiqa


def _ensure_django():
    """Standalone ishga tushganda ham Django ORM va sozlamalari tayyor bo'lishini ta'minlaydi."""
    import django
    from django.apps import apps

    if not apps.ready:
        os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
        django.setup()


def _get_backend_origin() -> str:
    if "/api/" in API_BASE_URL:
        return API_BASE_URL.split("/api/", 1)[0].rstrip("/")
    return API_BASE_URL.rstrip("/")


def _build_bot_request_context(user=None):
    _ensure_django()
    from django.contrib.auth.models import AnonymousUser

    origin = _get_backend_origin()
    return SimpleNamespace(
        user=user if user is not None else AnonymousUser(),
        build_absolute_uri=lambda uri: (
            str(uri)
            if str(uri).startswith(("http://", "https://"))
            else f"{origin}/{str(uri).lstrip('/')}"
        ),
    )


def _get_or_create_bot_user(tg_user, phone_number="", reset_phone=False):
    _ensure_django()
    from users.services import authenticate_or_create_telegram_user

    return authenticate_or_create_telegram_user(
        telegram_id=getattr(tg_user, "id", None),
        first_name=getattr(tg_user, "first_name", "") or "",
        last_name=getattr(tg_user, "last_name", "") or "",
        username=getattr(tg_user, "username", "") or "",
        phone_number=phone_number or "",
        reset_phone=reset_phone,
    )


def _format_validation_error(detail) -> str:
    if isinstance(detail, dict):
        parts = []
        for field, errs in detail.items():
            msg = _format_validation_error(errs)
            parts.append(msg if field == "non_field_errors" else f"{field}: {msg}")
        return "; ".join(parts)
    if isinstance(detail, list):
        return "; ".join(_format_validation_error(item) for item in detail)
    return str(detail)


def _detect_image_meta(raw_bytes: bytes, file_path: str = ""):
    header = raw_bytes[:12] if raw_bytes else b""
    if header.startswith(b"\xff\xd8\xff"):
        return ".jpg", "image/jpeg"
    if header.startswith(b"\x89PNG"):
        return ".png", "image/png"
    if header.startswith(b"GIF87a") or header.startswith(b"GIF89a"):
        return ".gif", "image/gif"
    if header.startswith(b"RIFF") and len(header) >= 12 and header[8:12] == b"WEBP":
        return ".webp", "image/webp"

    ext = os.path.splitext(file_path or "")[1].lower()
    if ext in (".jpg", ".jpeg", ".png", ".gif", ".webp"):
        mime = "image/jpeg" if ext in (".jpg", ".jpeg") else f"image/{ext.lstrip('.')}"
        return ext, mime
    return ".jpg", "image/jpeg"


def _save_bot_listing_photo(listing, photo_id: str, is_main: bool, idx: int):
    _ensure_django()
    from django.core.files.uploadedfile import SimpleUploadedFile
    from listings.serializers import ListingPhotoUploadSerializer

    file_info = bot.get_file(photo_id)
    downloaded_bytes = bot.download_file(file_info.file_path)
    ext, mime = _detect_image_meta(downloaded_bytes, getattr(file_info, "file_path", ""))
    uploaded_file = SimpleUploadedFile(f"tg_photo_{idx}{ext}", downloaded_bytes, content_type=mime)

    photo_serializer = ListingPhotoUploadSerializer(data={"image": uploaded_file, "is_main": is_main})
    photo_serializer.is_valid(raise_exception=True)
    return photo_serializer.save(listing=listing)


def _serialize_listings_for_bot(listings, viewer=None):
    _ensure_django()
    from listings.serializers import ListingListSerializer

    req_ctx = _build_bot_request_context(viewer)
    serialized = ListingListSerializer(listings, many=True, context={"request": req_ctx}).data
    for item, obj in zip(serialized, listings):
        item["address_line"] = getattr(obj, "address_line", "") or ""
    return serialized


def _send_public_listing_cards(chat_id, items, default_city=None, default_district=None):
    gender_map = {"male": "👨 Faqat erkaklar", "female": "👩 Faqat ayollar", "any": "🤝 Farqi yo'q"}
    for item in items:
        type_icon = "🏠 Xonam bor" if item.get("listing_type") == "have_room" else "🔍 Xona kerak"
        gender_str = gender_map.get(item.get("gender_preference"), "Farqi yo'q")
        city = item.get("city_name") or default_city or "O'zbekiston"
        district = item.get("district_name") or default_district
        addr = item.get("address_line")
        loc_parts = [city]
        if district:
            loc_parts.append(district)
        if addr:
            loc_parts.append(addr)
        loc_str = html.escape(" • ".join(loc_parts))

        price_str = format_price_display(item.get("price", 0), item.get("currency", "USD"))
        metro_str = f"\n🚇 <b>Metro:</b> {html.escape(str(item.get('near_subway')))}" if item.get("near_subway") else ""
        unis_list = item.get("nearby_universities") or []
        unis_str = f"\n🎓 <b>OTM:</b> {html.escape(', '.join(str(u) for u in unis_list[:3]))}" if unis_list else ""
        amenities_list = item.get("amenities") or []
        amenities_text = f"\n🛋 <b>Jihozlar:</b> {html.escape(', '.join(str(a) for a in amenities_list[:4]))}" if amenities_list else ""
        title = html.escape(str(item.get("title") or ""))

        card = (
            f"<b>{title}</b>\n\n"
            f"📌 <b>Turi:</b> {type_icon}\n"
            f"📍 <b>Joylashuv:</b> {loc_str}\n"
            f"💰 <b>Narxi:</b> {price_str}\n"
            f"👥 <b>Kimga:</b> {gender_str}{metro_str}{unis_str}{amenities_text}\n\n"
            f"<i>ID: #{item.get('id')}</i>"
        )

        item_markup = types.InlineKeyboardMarkup()
        item_markup.add(types.InlineKeyboardButton(
            text="📱 Ilovada ko'rish",
            web_app=types.WebAppInfo(url=f"{MINI_APP_URL}/listings/{item.get('id')}")
        ))

        main_photo = item.get("main_photo")
        if main_photo:
            try:
                bot.send_photo(chat_id, photo=main_photo, caption=card, reply_markup=item_markup)
            except Exception:
                bot.send_message(chat_id, card, reply_markup=item_markup)
        else:
            bot.send_message(chat_id, card, reply_markup=item_markup)


@bot.middleware_handler(update_types=['callback_query'])
def auto_answer_callback(bot_instance, call):
    """Barcha tugma bosilishlarini darhol tasdiqlash (aylanib qolmasligi uchun)."""
    try:
        bot_instance.answer_callback_query(call.id)
    except Exception:
        pass


def _is_bot_admin(tg_user, db_user=None) -> bool:
    """Foydalanuvchi botda admin/moderator huquqiga ega ekanligini tekshiradi."""
    if db_user is not None and (
        getattr(db_user, "is_staff", False) or getattr(db_user, "is_superuser", False)
    ):
        return True
    admin_tg_id = (os.environ.get("ADMIN_TELEGRAM_ID") or "").strip()
    if admin_tg_id and tg_user is not None:
        uid = str(getattr(tg_user, "id", "") or "").strip()
        if uid and uid == admin_tg_id:
            return True
    admin_username = (os.environ.get("TELEGRAM_ADMIN_USERNAME", "id_441") or "").strip().lstrip("@").lower()
    if admin_username and tg_user is not None:
        uname = (getattr(tg_user, "username", "") or "").strip().lstrip("@").lower()
        if uname and uname == admin_username:
            return True
    return False


def _get_menu_markup_for_user(tg_user, db_user=None):
    is_admin = False
    try:
        resolved_user = db_user if db_user is not None else _get_or_create_bot_user(tg_user)
        is_admin = _is_bot_admin(tg_user, db_user=resolved_user)
    except Exception:
        is_admin = _is_bot_admin(tg_user)
    return get_main_menu_keyboard(is_admin=is_admin)


def get_main_menu_keyboard(is_admin: bool = False):
    markup = types.InlineKeyboardMarkup(row_width=2)
    btn_webapp = types.InlineKeyboardButton(
        text="🚀 Ilovani ochish",
        web_app=types.WebAppInfo(url=MINI_APP_URL)
    )
    btn_new = types.InlineKeyboardButton(
        text="📋 E'lon joylash",
        callback_data="btn_new_listing"
    )
    btn_browse = types.InlineKeyboardButton(
        text="🔍 E'lonlar",
        callback_data="btn_browse_listings"
    )
    btn_my = types.InlineKeyboardButton(
        text="👤 Mening e'lonlarim",
        callback_data="btn_my_listings"
    )
    btn_help = types.InlineKeyboardButton(
        text="ℹ️ Yordam",
        callback_data="btn_help"
    )

    markup.add(btn_webapp)
    if is_admin:
        markup.add(types.InlineKeyboardButton("🛡️ Admin panel", callback_data="btn_admin_panel"))
    markup.add(btn_new, btn_browse)
    markup.add(btn_my, btn_help)
    return markup


def is_allowed_user(user):
    """
    Bot'ga ruxsat berish tekshiruvi.

    TELEGRAM_TEST_MODE=False (default) bo'lsa:
        - Barcha foydalanuvchilar ruxsatli

    TELEGRAM_TEST_MODE=True bo'lsa:
        - Faqat TELEGRAM_TEST_ID uchun ruxsat (default: @id_441)
    """
    test_mode = os.environ.get('TELEGRAM_TEST_MODE', 'False').lower() == 'true'

    if not test_mode:
        return True

    test_id = os.environ.get('TELEGRAM_TEST_ID', 'id_441').strip().lstrip('@').lower()
    uname = (getattr(user, 'username', '') or '').strip().lstrip('@').lower()
    return uname == test_id


def _build_registration_keyboard(allow_skip=True):
    reg_markup = types.ReplyKeyboardMarkup(resize_keyboard=True, one_time_keyboard=True)
    reg_markup.add(types.KeyboardButton("📱 Telefon raqamimni yuborish", request_contact=True))
    reg_markup.add(types.KeyboardButton("⏭️ Keyinroq kiritish" if allow_skip else "❌ Bekor qilish"))
    return reg_markup


def _prompt_phone_registration(chat_id, tg_user, next_action=None, allow_skip=True, heading=None):
    user_name = html.escape(getattr(tg_user, "first_name", None) or "Foydalanuvchi")
    title = heading or (
        f"Assalomu alaykum, <b>{user_name}</b>! 👋\n\n"
        f"<b>Sherik Topish</b> botida ro'yxatdan o'tish:"
    )
    text = (
        f"{title}\n\n"
        f"Davom etish uchun, iltimos, pastdagi <b>«📱 Telefon raqamimni yuborish»</b> "
        f"tugmasini bosing yoki raqamingizni yozing (+998901234567):"
    )
    msg = bot.send_message(
        chat_id=chat_id,
        text=text,
        reply_markup=_build_registration_keyboard(allow_skip=allow_skip),
    )
    bot.register_next_step_handler(msg, process_start_registration, next_action, allow_skip)


def _ensure_bot_registered(chat_id, tg_user, next_action=None, prompt_heading=None):
    """Foydalanuvchi telefon raqami bilan ro'yxatdan o'tganligini tekshiradi."""
    db_user = _get_or_create_bot_user(tg_user)
    phone = (getattr(db_user, "phone_number", "") or "").strip()
    if not phone:
        _prompt_phone_registration(
            chat_id,
            tg_user,
            next_action=next_action,
            allow_skip=False,
            heading=prompt_heading,
        )
        return None
    return db_user


@bot.message_handler(commands=['start', 'menu'])
def handle_start(message: types.Message):
    bot.clear_step_handler_by_chat_id(message.chat.id)

    if not is_allowed_user(message.from_user):
        bot.send_message(
            chat_id=message.chat.id,
            text="⛔ <b>Kirish cheklangan!</b>\n\nKechirasiz, bot hozirda yopiq test rejimida.",
            reply_markup=types.ReplyKeyboardRemove()
        )
        return

    try:
        bot.set_chat_menu_button(
            chat_id=message.chat.id,
            menu_button=types.MenuButtonWebApp(
                type="web_app",
                text="📱 Ilova",
                web_app=types.WebAppInfo(url=MINI_APP_URL)
            )
        )
    except Exception:
        pass

    user_name = html.escape(message.from_user.first_name or "Foydalanuvchi")
    try:
        db_user = _get_or_create_bot_user(message.from_user)
    except PermissionError as auth_err:
        bot.send_message(
            chat_id=message.chat.id,
            text=f"⛔ <b>Kirish cheklangan!</b>\n\n{html.escape(str(auth_err))}",
            reply_markup=types.ReplyKeyboardRemove()
        )
        return

    phone = getattr(db_user, "phone_number", "") or ""
    is_admin = _is_bot_admin(message.from_user, db_user=db_user)
    account_line = f"\nHisobingiz: 📱 <b>{html.escape(phone)}</b>" if phone else ""
    role_line = "\n🛡️ <b>Maqom:</b> Administrator (pastda Admin panel tugmasi mavjud)" if is_admin else ""
    text = (
        f"Assalomu alaykum, <b>{user_name}</b>! 👋\n\n"
        f"<b>Sherik Topish</b> rasmiy botiga xush kelibsiz.{account_line}{role_line}\n\n"
        f"Pastdagi tugmalar orqali kerakli bo'limni tanlang:"
    )
    bot.send_message(
        chat_id=message.chat.id,
        text=text,
        reply_markup=get_main_menu_keyboard(is_admin=is_admin)
    )


@bot.message_handler(commands=['restart', 'register'])
def handle_restart_registration(message: types.Message):
    bot.clear_step_handler_by_chat_id(message.chat.id)
    if not is_allowed_user(message.from_user):
        bot.send_message(
            chat_id=message.chat.id,
            text="⛔ <b>Kirish cheklangan!</b>\n\nKechirasiz, bot hozirda yopiq test rejimida.",
            reply_markup=types.ReplyKeyboardRemove()
        )
        return

    try:
        _get_or_create_bot_user(message.from_user, reset_phone=True)
    except PermissionError as auth_err:
        bot.send_message(
            chat_id=message.chat.id,
            text=f"⛔ <b>Kirish cheklangan!</b>\n\n{html.escape(str(auth_err))}",
            reply_markup=types.ReplyKeyboardRemove()
        )
        return

    _prompt_phone_registration(message.chat.id, message.from_user, next_action=None, allow_skip=True)


def process_start_registration(message: types.Message, next_action=None, allow_skip=True):
    user_name = html.escape(message.from_user.first_name or "Foydalanuvchi")
    phone = None

    if message.contact:
        phone = message.contact.phone_number or ""
        if phone and not phone.startswith("+"):
            phone = "+" + phone
    elif message.text:
        text = message.text.strip()
        if text.startswith('/start') or text.startswith('/menu'):
            handle_start(message)
            return
        if text.startswith('/new'):
            bot.send_message(message.chat.id, "Yangi e'lon yaratish:", reply_markup=types.ReplyKeyboardRemove())
            start_new_listing(message)
            return
        if text.startswith('/listings'):
            bot.send_message(message.chat.id, "E'lonlar:", reply_markup=types.ReplyKeyboardRemove())
            handle_browse_listings(message)
            return
        if text.startswith('/help'):
            handle_help(message)
            return
        if text in ["⏭️ Keyinroq kiritish", "/skip", "❌ Bekor qilish", "/cancel"]:
            bot.send_message(
                message.chat.id,
                "Tushunarli. Asosiy menyu:",
                reply_markup=types.ReplyKeyboardRemove()
            )
            bot.send_message(
                message.chat.id,
                "Pastdagi tugmalar orqali kerakli bo'limni tanlang:",
                reply_markup=get_main_menu_keyboard()
            )
            return
        raw = "".join(c for c in text if c.isdigit() or c == "+")
        if len(raw) >= 9:
            phone = raw if raw.startswith("+") else "+" + raw

    if not phone:
        msg = bot.send_message(
            message.chat.id,
            "❌ Iltimos, ro'yxatdan o'tish uchun pastdagi <b>«📱 Telefon raqamimni yuborish»</b> tugmasini bosing yoki raqamingizni to'liq yozing (+998901234567):",
            reply_markup=_build_registration_keyboard(allow_skip=allow_skip)
        )
        bot.register_next_step_handler(msg, process_start_registration, next_action, allow_skip)
        return

    try:
        db_user = _get_or_create_bot_user(message.from_user, phone_number=phone)
    except PermissionError as auth_err:
        bot.send_message(
            message.chat.id,
            f"⛔ {html.escape(str(auth_err))}",
            reply_markup=types.ReplyKeyboardRemove()
        )
        return

    bot.send_message(
        message.chat.id,
        f"✅ <b>Tabriklaymiz, {user_name}!</b>\n"
        f"Telefon raqamingiz tasdiqlandi va siz muvaffaqiyatli ro'yxatdan o'tdingiz! 🎉",
        reply_markup=types.ReplyKeyboardRemove()
    )
    if next_action == "new_listing":
        _begin_new_listing(message.chat.id, message.from_user)
    elif next_action == "my_listings":
        _show_my_listings(message.chat.id, message.from_user, db_user=db_user)
    else:
        bot.send_message(
            message.chat.id,
            "Pastdagi tugmalar orqali kerakli bo'limni tanlang:",
            reply_markup=get_main_menu_keyboard(is_admin=_is_bot_admin(message.from_user, db_user=db_user))
        )


@bot.callback_query_handler(func=lambda call: not is_allowed_user(call.from_user))
def handle_unauthorized_callback(call: types.CallbackQuery):
    bot.answer_callback_query(call.id, "⛔ Kirish cheklangan! Bot hozirda yopiq test rejimida.", show_alert=True)


@bot.message_handler(commands=['help'])
def handle_help(message: types.Message):
    if not is_allowed_user(message.from_user):
        bot.send_message(message.chat.id, "⛔ Kirish cheklangan! Bot hozirda yopiq test rejimida.")
        return

    text = (
        "ℹ️ <b>Sherik Bot bo'yicha ko'rsatmalar:</b>\n\n"
        "• <b>📋 E'lon joylash</b> — Bot ichida bosqichma-bosqich e'lon joylash.\n"
        "• <b>🔍 E'lonlar</b> — Barcha tasdiqlangan e'lonlarni ko'rish va filterlash.\n"
        "• <b>👤 Mening e'lonlarim</b> — E'lonlaringizni boshqarish.\n"
        "• <b>🚀 Ilovani ochish</b> — Mini Ilovani Telegram ichida ochish.\n\n"
        "Buyruqlar:\n"
        "/start — Bosh menyu\n"
        "/register — Telefon raqam bilan ro'yxatdan o'tish\n"
        "/new — Yangi e'lon berish\n"
        "/listings — E'lonlarni ko'rish\n"
        "/help — Yordam"
    )
    markup = _get_menu_markup_for_user(message.from_user)
    if _is_bot_admin(message.from_user) or "btn_admin_panel" in str(getattr(markup, "keyboard", "")):
        text += "\n/admin — Admin boshqaruv paneli"
    bot.send_message(message.chat.id, text, reply_markup=markup)


def format_price_display(price, currency="USD"):
    """Narx va valyutani chiroyli formatlash."""
    try:
        val = float(price)
        if currency == "USD":
            return f"${int(val) if val.is_integer() else val}"
        else:
            return f"{int(val):,} so'm".replace(",", " ")
    except Exception:
        return f"{price} {currency}"


DEFAULT_AMENITIES = [
    "Wi-Fi", "Konditsioner", "Kir yuvish m.", "Muzlatgich",
    "Televizor", "Gaz plitasi", "Oshxona mebeli", "Krovat / Divan",
    "Issiq suv / Dush", "Isitish tizimi", "Changyutgich", "Balkon"
]

METRO_STATIONS = [
    "Chilonzor", "Novza", "Mirzo Ulug'bek", "Paxtakor",
    "Buyuk Ipak Yo'li", "Oybek", "Beruniy", "Yunusobod",
    "Shahriston", "Bodomzor", "Amir Temur", "Do'stlik"
]

CITY_UNIVERSITIES = {
    1: [  # Toshkent
        "TATU", "O'zMU", "TDTU (Politex)", "TDPU (Nizomiy)",
        "TDIU (Narxoz)", "O'zDJTU (Jahon tillari)", "TMA (Med)", "Inha",
        "Vestminster (WIUT)", "Turin", "O'zJOKU", "Singapur (MDIST)"
    ],
    2: [  # Samarqand
        "SamDU", "SamDTI (Med)", "SamISI (Iqtisod)", "SamDAQI",
        "SamCHTI (Chet tillari)", "Ipak Yo'li Turizm Univ", "TATU Samarqand f."
    ],
    3: [  # Buxoro
        "BuxDU", "BuxMTI", "BuxDTI (Med)", "BuxITMU", "Buxoro Davlat Pedagogika"
    ],
    4: [  # Andijon
        "ADU", "ADTI (Tibbiyot)", "AndMI (Mashinasozlik)", "AndQXAI"
    ],
    5: [  # Namangan
        "NamDU", "NamMQI", "NamMTI", "Namangan Chet Tillari"
    ],
    6: [  # Farg'ona
        "FarDU", "FarPI", "TATU Farg'ona f.", "Qo'qon DPI", "TMA Farg'ona f."
    ],
    7: [  # Qashqadaryo
        "QarDU", "QarMII (Muhandislik)", "TATU Qarshi f.", "Qarshi Pedagogika"
    ],
    8: [  # Surxondaryo
        "TerDU", "TerDPI", "TerMI (Muhandislik)", "Termiz Agrotex"
    ],
    9: [  # Xorazm
        "UrDU", "TATU Urganch f.", "TMA Urganch f."
    ],
    10: [  # Jizzax
        "JizDPU", "JizPI (Politex)", "O'zMU Jizzax f.", "Sambhram Univ"
    ],
    11: [  # Sirdaryo
        "GulDU (Guliston davlat)", "GulDPI", "Toshkent Kimyo Guliston f."
    ],
    12: [  # Navoiy
        "NavDKTU (Konchilik)", "NavDPI"
    ],
    13: [  # Qoraqalpog'iston
        "QDU (Berdaq)", "NMPI (Ajdiniyaz)", "Qoraqalpoq QXAI", "TATU Nukus f.", "TMA Nukus f."
    ]
}

POPULAR_UNIVERSITIES = CITY_UNIVERSITIES[1]


# ==================== E'LONLARNI KO'RISH ====================

def _get_update_chat_id(update):
    msg = getattr(update, "message", None)
    if msg is not None:
        return msg.chat.id
    return update.chat.id


@bot.callback_query_handler(func=lambda call: call.data == "btn_browse_listings")
@bot.message_handler(commands=['listings'])
def handle_browse_listings(update):
    user = update.from_user
    chat_id = _get_update_chat_id(update)
    if not is_allowed_user(user):
        bot.send_message(chat_id, "⛔ Kirish cheklangan! Bot hozirda yopiq test rejimida.")
        return

    wait_msg = bot.send_message(chat_id, "🔍 E'lonlar yuklanmoqda...")
    try:
        _ensure_django()
        from listings.services import get_public_listings_queryset

        qs = get_public_listings_queryset()
        total = qs.count()
        listings = list(qs[:5])

        if not listings:
            markup = types.InlineKeyboardMarkup(row_width=1)
            markup.add(
                types.InlineKeyboardButton("📍 Tuman bo'yicha filter", callback_data="browse_filter_city"),
                types.InlineKeyboardButton("📋 Birinchi bo'lib e'lon joylash", callback_data="btn_new_listing"),
                types.InlineKeyboardButton("🏠 Asosiy menyu", callback_data="btn_back_to_menu")
            )
            bot.edit_message_text(
                chat_id=chat_id,
                message_id=wait_msg.message_id,
                text="📭 Hozircha e'lonlar mavjud emas.\nBirinchi bo'lib e'lon joylang!",
                reply_markup=markup
            )
            return

        safe_delete_message(chat_id, wait_msg.message_id)
        bot.send_message(chat_id, f"📋 <b>Jami {total} ta e'lon mavjud. Eng so'nggilari:</b>")

        results = _serialize_listings_for_bot(listings)
        _send_public_listing_cards(chat_id, results)

        # Tugatish tugmasi
        end_markup = types.InlineKeyboardMarkup(row_width=2)
        end_markup.add(
            types.InlineKeyboardButton("📍 Tuman bo'yicha filter", callback_data="browse_filter_city"),
            types.InlineKeyboardButton("📋 E'lon joylash", callback_data="btn_new_listing")
        )
        end_markup.add(
            types.InlineKeyboardButton("📱 Ilovada ko'proq ko'rish", web_app=types.WebAppInfo(url=MINI_APP_URL)),
            types.InlineKeyboardButton("🏠 Asosiy menyu", callback_data="btn_back_to_menu")
        )
        bot.send_message(chat_id, "Qidiruvni davom ettirish yoki ilovada to'liq ko'rish:", reply_markup=end_markup)
    except Exception as e:
        safe_delete_message(chat_id, wait_msg.message_id)
        bot.send_message(
            chat_id=chat_id,
            text=f"❌ Xatolik: {e}",
            reply_markup=get_main_menu_keyboard()
        )


@bot.callback_query_handler(func=lambda call: call.data == "browse_filter_city")
def handle_browse_filter_city(call: types.CallbackQuery):
    markup = types.InlineKeyboardMarkup(row_width=2)
    buttons = [types.InlineKeyboardButton(name, callback_data=f"bfilt_city_{cid}") for cid, name in CITIES]
    markup.add(*buttons)
    markup.add(types.InlineKeyboardButton("⬅️ E'lonlarga qaytish", callback_data="btn_browse_listings"))

    text = "📍 <b>Qaysi shahardan e'lon qidiryapsiz?</b>"
    try:
        bot.edit_message_text(chat_id=call.message.chat.id, message_id=call.message.message_id, text=text, reply_markup=markup)
    except Exception:
        bot.send_message(call.message.chat.id, text, reply_markup=markup)


@bot.callback_query_handler(func=lambda call: call.data.startswith("bfilt_city_"))
def handle_browse_filter_district(call: types.CallbackQuery):
    cid = int(call.data.replace("bfilt_city_", ""))
    city_name = dict(CITIES).get(cid, "Toshkent")
    districts = CITY_DISTRICTS.get(cid, [])

    markup = types.InlineKeyboardMarkup(row_width=2)
    buttons = [types.InlineKeyboardButton(name, callback_data=f"bfilt_dist_{cid}_{did}") for did, name in districts]
    markup.add(*buttons)
    markup.add(
        types.InlineKeyboardButton(f"🏙 {city_name} barcha e'lonlari", callback_data=f"bfilt_all_{cid}"),
        types.InlineKeyboardButton("⬅️ Shaharlarga qaytish", callback_data="browse_filter_city")
    )

    text = f"📍 <b>{city_name} — Qaysi tumandan sherik / kvartira qidiryapsiz?</b>"
    try:
        bot.edit_message_text(chat_id=call.message.chat.id, message_id=call.message.message_id, text=text, reply_markup=markup)
    except Exception:
        bot.send_message(call.message.chat.id, text, reply_markup=markup)


@bot.callback_query_handler(func=lambda call: call.data.startswith("bfilt_dist_") or call.data.startswith("bfilt_all_"))
def handle_browse_district_results(call: types.CallbackQuery):
    chat_id = call.message.chat.id

    if call.data.startswith("bfilt_all_"):
        cid = int(call.data.replace("bfilt_all_", ""))
        did = None
        city_name = dict(CITIES).get(cid, "Toshkent")
        district_name = None
        params = {"city": cid}
        heading = f"🏙 <b>{city_name}</b> bo'yicha e'lonlar:"
    else:
        parts = call.data.replace("bfilt_dist_", "").split("_")
        cid = int(parts[0])
        did = int(parts[1])
        city_name = dict(CITIES).get(cid, "Toshkent")
        districts_map = dict(CITY_DISTRICTS.get(cid, []))
        district_name = districts_map.get(did, "Tuman")
        params = {"city": cid, "district": did}
        heading = f"📍 <b>{city_name}, {district_name} tumani</b> bo'yicha e'lonlar:"

    wait_msg = bot.send_message(chat_id, "🔍 E'lonlar qidirilmoqda...")
    try:
        _ensure_django()
        from listings.services import get_public_listings_queryset

        qs = get_public_listings_queryset().filter(city_id=cid)
        if did is not None:
            qs = qs.filter(district_id=did)
        total = qs.count()
        listings = list(qs[:5])
        safe_delete_message(chat_id, wait_msg.message_id)

        if not listings:
            markup = types.InlineKeyboardMarkup(row_width=1)
            markup.add(
                types.InlineKeyboardButton("📍 Boshqa tuman tanlash", callback_data=f"bfilt_city_{cid}"),
                types.InlineKeyboardButton("📋 Bu tumanga e'lon joylash", callback_data="btn_new_listing"),
                types.InlineKeyboardButton("🏠 Barcha e'lonlar", callback_data="btn_browse_listings")
            )
            bot.send_message(
                chat_id=chat_id,
                text=f"📭 <b>{district_name or city_name}</b> bo'yicha hozircha e'lonlar topilmadi.\n\nBirinchi bo'lib e'lon joylashingiz yoki boshqa hududni tanlashingiz mumkin:",
                reply_markup=markup
            )
            return

        bot.send_message(chat_id, f"{heading}\n(Jami {total} ta e'lon topildi)")

        results = _serialize_listings_for_bot(listings)
        _send_public_listing_cards(chat_id, results, default_city=city_name, default_district=district_name)

        end_markup = types.InlineKeyboardMarkup(row_width=2)
        end_markup.add(
            types.InlineKeyboardButton("📍 Boshqa tuman tanlash", callback_data=f"bfilt_city_{cid}"),
            types.InlineKeyboardButton("🏠 Barcha e'lonlar", callback_data="btn_browse_listings")
        )
        bot.send_message(chat_id, "Boshqa hududlarni qidirish:", reply_markup=end_markup)
    except Exception as e:
        safe_delete_message(chat_id, wait_msg.message_id)
        bot.send_message(chat_id, f"❌ Xatolik: {e}", reply_markup=get_main_menu_keyboard())


# ==================== E'LON JOYLASH (WIZARD) ====================

def init_user_draft(user):
    user_id = user.id
    user_drafts[user_id] = {
        "telegram_id": user_id,
        "first_name": user.first_name or "",
        "last_name": user.last_name or "",
        "username": user.username or "",
        "city_id": 1,
        "city_name": "Toshkent",
        "district_id": None,
        "district_name": "",
        "address_line": "",
        "capacity": 1,
        "total_residents": 2,
        "rooms_count": None,
        "floor": None,
        "total_floors": None,
        "amenities": [],
        "currency": "USD",
        "selected_metros": [],
        "near_subway": "",
        "nearby_universities": [],
        "photo_file_ids": [],
    }
    return user_drafts[user_id]


def _begin_new_listing(chat_id, user, message_id=None):
    init_user_draft(user)
    bot.clear_step_handler_by_chat_id(chat_id)
    render_step_1_type(chat_id, message_id=message_id)


@bot.callback_query_handler(func=lambda call: call.data == "btn_new_listing")
@bot.message_handler(commands=['new'])
def start_new_listing(update):
    user = update.from_user
    msg = getattr(update, "message", None)
    chat_id = _get_update_chat_id(update)
    if not is_allowed_user(user):
        bot.send_message(chat_id, "⛔ Kirish cheklangan! Bot hozirda yopiq test rejimida.")
        return

    bot.clear_step_handler_by_chat_id(chat_id)
    try:
        db_user = _ensure_bot_registered(
            chat_id,
            user,
            next_action="new_listing",
            prompt_heading="📋 <b>E'lon joylash</b> uchun avval telefon raqamingiz bilan ro'yxatdan o'ting:",
        )
    except PermissionError as auth_err:
        bot.send_message(chat_id, f"⛔ <b>Kirish cheklangan!</b>\n\n{html.escape(str(auth_err))}", reply_markup=types.ReplyKeyboardRemove())
        return
    if not db_user:
        return

    _begin_new_listing(chat_id, user, message_id=msg.message_id if msg is not None else None)


def render_step_1_type(chat_id, message_id=None):
    bot.clear_step_handler_by_chat_id(chat_id)
    markup = types.InlineKeyboardMarkup(row_width=1)
    markup.add(
        types.InlineKeyboardButton("🏠 Xonam bor (Sherik kerak)", callback_data="wiz_type_have_room"),
        types.InlineKeyboardButton("🔍 Xona kerak (Ijara qidiryapman)", callback_data="wiz_type_need_room"),
        types.InlineKeyboardButton("❌ Bekor qilish", callback_data="cancel_action")
    )
    text = "📋 <b>E'lon joylash — 1-bosqich:</b>\n\nQanday e'lon bermoqchisiz?"
    if message_id:
        try:
            bot.edit_message_text(chat_id=chat_id, message_id=message_id, text=text, reply_markup=markup)
            return
        except Exception:
            pass
    bot.send_message(chat_id=chat_id, text=text, reply_markup=markup)


@bot.callback_query_handler(func=lambda call: call.data in ["wiz_type_have_room", "wiz_type_need_room"])
def handle_listing_type(call: types.CallbackQuery):
    user_id = call.from_user.id
    if user_id not in user_drafts:
        init_user_draft(call.from_user)

    listing_type = "have_room" if call.data == "wiz_type_have_room" else "need_room"
    user_drafts[user_id]["listing_type"] = listing_type
    if listing_type == "need_room":
        user_drafts[user_id]["rooms_count"] = None
        user_drafts[user_id]["floor"] = None
        user_drafts[user_id]["total_floors"] = None
    render_step_2_city(call.message.chat.id, message_id=call.message.message_id)


def render_step_2_city(chat_id, message_id=None):
    bot.clear_step_handler_by_chat_id(chat_id)
    markup = types.InlineKeyboardMarkup(row_width=2)
    buttons = [types.InlineKeyboardButton(name, callback_data=f"wiz_city_{cid}") for cid, name in CITIES]
    markup.add(*buttons)
    markup.add(
        types.InlineKeyboardButton("⬅️ Orqaga", callback_data="wiz_back_to_type"),
        types.InlineKeyboardButton("❌ Bekor qilish", callback_data="cancel_action")
    )

    text = "📍 <b>2-bosqich:</b> Shaharni tanlang:"
    if message_id:
        try:
            bot.edit_message_text(chat_id=chat_id, message_id=message_id, text=text, reply_markup=markup)
            return
        except Exception:
            pass
    bot.send_message(chat_id=chat_id, text=text, reply_markup=markup)


@bot.callback_query_handler(func=lambda call: call.data == "wiz_back_to_type")
def handle_back_to_type(call: types.CallbackQuery):
    render_step_1_type(call.message.chat.id, message_id=call.message.message_id)


@bot.callback_query_handler(func=lambda call: call.data.startswith("wiz_city_"))
def handle_city_selection(call: types.CallbackQuery):
    user_id = call.from_user.id
    if user_id not in user_drafts:
        init_user_draft(call.from_user)

    city_id = int(call.data.replace("wiz_city_", ""))
    city_name = dict(CITIES).get(city_id, "Toshkent")

    user_drafts[user_id]["city_id"] = city_id
    user_drafts[user_id]["city_name"] = city_name
    user_drafts[user_id]["district_id"] = None
    user_drafts[user_id]["district_name"] = ""
    user_drafts[user_id]["address_line"] = ""

    render_step_2b_district(call.message.chat.id, city_id=city_id, city_name=city_name, message_id=call.message.message_id)


def render_step_2b_district(chat_id, city_id, city_name, message_id=None):
    bot.clear_step_handler_by_chat_id(chat_id)
    districts = CITY_DISTRICTS.get(city_id, [])
    markup = types.InlineKeyboardMarkup(row_width=2)
    buttons = [types.InlineKeyboardButton(name, callback_data=f"wiz_dist_{did}") for did, name in districts]
    markup.add(*buttons)
    markup.row(types.InlineKeyboardButton("⏭️ Tumanni ko'rsatmaslik", callback_data="wiz_dist_skip"))
    markup.row(
        types.InlineKeyboardButton("⬅️ Shaharga qaytish", callback_data="wiz_back_to_city"),
        types.InlineKeyboardButton("❌ Bekor qilish", callback_data="cancel_action")
    )

    text = (
        f"📍 <b>2B-bosqich:</b> Tumanni tanlang ({city_name}):\n\n"
        f"<i>Kvartira yoki sherik qidirilayotgan tumanni tanlang:</i>"
    )
    if message_id:
        try:
            bot.edit_message_text(chat_id=chat_id, message_id=message_id, text=text, reply_markup=markup)
            return
        except Exception:
            pass
    bot.send_message(chat_id=chat_id, text=text, reply_markup=markup)


@bot.callback_query_handler(func=lambda call: call.data.startswith("wiz_dist_"))
def handle_district_selection(call: types.CallbackQuery):
    user_id = call.from_user.id
    if user_id not in user_drafts:
        init_user_draft(call.from_user)

    data = call.data.replace("wiz_dist_", "")
    city_id = user_drafts[user_id].get("city_id", 1)
    districts_map = dict(CITY_DISTRICTS.get(city_id, []))

    if data == "skip":
        user_drafts[user_id]["district_id"] = None
        user_drafts[user_id]["district_name"] = ""
    else:
        try:
            did = int(data)
            user_drafts[user_id]["district_id"] = did
            user_drafts[user_id]["district_name"] = districts_map.get(did, "")
        except ValueError:
            user_drafts[user_id]["district_id"] = None
            user_drafts[user_id]["district_name"] = ""

    render_step_2c_address(call.message.chat.id, user_id=user_id)


def render_step_2c_address(chat_id, user_id=None):
    bot.clear_step_handler_by_chat_id(chat_id)
    uid = user_id or chat_id
    draft = user_drafts.get(uid, {})
    city_name = draft.get("city_name") or "Toshkent"
    district_name = draft.get("district_name") or ""
    loc_header = f"{city_name}, {district_name}" if district_name else city_name

    loc_markup = types.ReplyKeyboardMarkup(resize_keyboard=True, one_time_keyboard=True)
    loc_markup.add(types.KeyboardButton("📍 Lokatsiyamni yuborish (GPS)", request_location=True))
    loc_markup.add(types.KeyboardButton("⏭️ O'tkazib yuborish"), types.KeyboardButton("⬅️ Orqaga"))

    text = (
        f"📍 <b>2C-bosqich:</b> Aniq manzil yoki lokatsiya ({loc_header}):\n\n"
        f"<i>Kvartiraning aniq manzilini yozing (masalan: Chilonzor 9-mavze, 12-uy, mo'ljal: Rayhon) "
        f"yoki pastdagi <b>«📍 Lokatsiyamni yuborish (GPS)»</b> tugmasini bosing:</i>\n\n"
        f"<i>Agar aniq manzilni ko'rsatishni istamasangiz, <b>«⏭️ O'tkazib yuborish»</b> tugmasini bosing.</i>"
    )
    msg = bot.send_message(chat_id, text, reply_markup=loc_markup)
    bot.register_next_step_handler(msg, process_address_step)


def process_address_step(message: types.Message):
    user_id = message.from_user.id
    if user_id not in user_drafts:
        bot.send_message(message.chat.id, "Boshidan boshlang: /new", reply_markup=get_main_menu_keyboard())
        return

    draft = user_drafts[user_id]
    city_id = draft.get("city_id", 1)
    city_name = draft.get("city_name") or dict(CITIES).get(city_id, "Toshkent")

    if message.location:
        lat = message.location.latitude
        lon = message.location.longitude
        addr_line = f"GPS: {lat:.5f}, {lon:.5f}"
        try:
            req = urllib.request.Request(
                f"https://nominatim.openstreetmap.org/reverse?format=json&lat={lat}&lon={lon}&zoom=18&addressdetails=1",
                headers={"User-Agent": "SherikBot/1.0"},
            )
            with urllib.request.urlopen(req, timeout=5) as resp:
                if resp.status == 200:
                    geo_data = json.loads(resp.read().decode("utf-8"))
                    road = geo_data.get("address", {}).get("road")
                    suburb = geo_data.get("address", {}).get("suburb") or geo_data.get("address", {}).get("residential")
                    if road and suburb:
                        addr_line = f"{suburb}, {road}"
                    elif geo_data.get("display_name"):
                        addr_line = ", ".join(geo_data["display_name"].split(",")[:2]).strip()
        except Exception:
            pass

        draft["address_line"] = addr_line
        bot.send_message(message.chat.id, f"✅ Lokatsiya qabul qilindi: <b>{addr_line}</b>", reply_markup=types.ReplyKeyboardRemove())
        render_step_3_title(message.chat.id, user_id=user_id)
        return

    text = (message.text or "").strip()
    if text in ["⬅️ Orqaga", "/back"]:
        bot.send_message(message.chat.id, "Orqaga qaytildi.", reply_markup=types.ReplyKeyboardRemove())
        render_step_2b_district(message.chat.id, city_id=city_id, city_name=city_name)
        return

    if text in ["❌ Bekor qilish", "/cancel"]:
        bot.send_message(message.chat.id, "Bekor qilindi.", reply_markup=types.ReplyKeyboardRemove())
        handle_cancel_msg(message)
        return

    if text in ["⏭️ O'tkazib yuborish", "/skip"]:
        draft["address_line"] = ""
        bot.send_message(message.chat.id, "Manzil o'tkazib yuborildi.", reply_markup=types.ReplyKeyboardRemove())
        render_step_3_title(message.chat.id, user_id=user_id)
        return

    if len(text) < 3:
        msg = bot.send_message(
            message.chat.id,
            "❌ Manzil juda qisqa. Kamida 3 ta belgi yozing yoki «⏭️ O'tkazib yuborish» tugmasini bosing:"
        )
        bot.register_next_step_handler(msg, process_address_step)
        return

    draft["address_line"] = text
    bot.send_message(message.chat.id, f"✅ Manzil qabul qilindi: <b>{text}</b>", reply_markup=types.ReplyKeyboardRemove())
    render_step_3_title(message.chat.id, user_id=user_id)


def render_step_3_title(chat_id, user_id=None, city_name=None):
    bot.clear_step_handler_by_chat_id(chat_id)
    uid = user_id or chat_id
    draft = user_drafts.get(uid, {})
    c_name = draft.get("city_name") or city_name or "Toshkent"
    d_name = draft.get("district_name") or ""
    loc_header = f"{c_name}, {d_name}" if d_name else c_name
    addr = draft.get("address_line")
    if addr:
        loc_header += f" ({addr})"

    markup = types.InlineKeyboardMarkup(row_width=2)
    markup.add(
        types.InlineKeyboardButton("⬅️ Orqaga", callback_data="wiz_back_to_address"),
        types.InlineKeyboardButton("❌ Bekor qilish", callback_data="cancel_action")
    )

    msg = bot.send_message(
        chat_id,
        f"📍 Joylashuv: <b>{loc_header}</b>\n\n"
        f"✏️ <b>3-bosqich:</b> E'lon sarlavhasini yozing:\n"
        f"<i>(Masalan: Chilonzorda 2 xonali kvartiraga 1 nafar sherik kerak)</i>",
        reply_markup=markup
    )
    bot.register_next_step_handler(msg, process_title_step)


@bot.callback_query_handler(func=lambda call: call.data == "wiz_back_to_address")
def handle_back_to_address(call: types.CallbackQuery):
    bot.clear_step_handler_by_chat_id(call.message.chat.id)
    render_step_2c_address(call.message.chat.id, user_id=call.from_user.id)


@bot.callback_query_handler(func=lambda call: call.data == "wiz_back_to_city")
def handle_back_to_city(call: types.CallbackQuery):
    bot.clear_step_handler_by_chat_id(call.message.chat.id)
    render_step_2_city(call.message.chat.id, message_id=call.message.message_id)


def process_title_step(message: types.Message):
    user_id = message.from_user.id
    if user_id not in user_drafts:
        bot.send_message(message.chat.id, "Boshidan boshlang: /new", reply_markup=get_main_menu_keyboard())
        return

    text = (message.text or "").strip()
    if text in ["⬅️ Orqaga", "/back"]:
        render_step_2c_address(message.chat.id, user_id=user_id)
        return
    if text in ["❌ Bekor qilish", "/cancel"]:
        handle_cancel_msg(message)
        return

    if len(text) < 5:
        msg = bot.send_message(message.chat.id, "❌ Sarlavha juda qisqa. Kamida 5 ta belgi yozing:")
        bot.register_next_step_handler(msg, process_title_step)
        return

    user_drafts[user_id]["title"] = text
    render_step_4_description(message.chat.id)


def render_step_4_description(chat_id):
    bot.clear_step_handler_by_chat_id(chat_id)
    markup = types.InlineKeyboardMarkup(row_width=2)
    markup.add(
        types.InlineKeyboardButton("⬅️ Orqaga", callback_data="wiz_back_to_title"),
        types.InlineKeyboardButton("❌ Bekor qilish", callback_data="cancel_action")
    )

    msg = bot.send_message(
        chat_id,
        "📝 <b>4-bosqich:</b> E'lon tavsifini yozing:\n"
        "<i>(Qavat, sharoitlar, yaqin metro/mo'ljal, kimlar yashaydi va h.k.)</i>",
        reply_markup=markup
    )
    bot.register_next_step_handler(msg, process_description_step)


@bot.callback_query_handler(func=lambda call: call.data == "wiz_back_to_title")
def handle_back_to_title(call: types.CallbackQuery):
    bot.clear_step_handler_by_chat_id(call.message.chat.id)
    render_step_3_title(call.message.chat.id, user_id=call.from_user.id)


def process_description_step(message: types.Message):
    user_id = message.from_user.id
    if user_id not in user_drafts:
        bot.send_message(message.chat.id, "Boshidan boshlang: /new", reply_markup=get_main_menu_keyboard())
        return

    text = (message.text or "").strip()
    if text in ["⬅️ Orqaga", "/back"]:
        render_step_3_title(message.chat.id)
        return
    if text in ["❌ Bekor qilish", "/cancel"]:
        handle_cancel_msg(message)
        return

    if len(text) < 10:
        msg = bot.send_message(message.chat.id, "❌ Tavsif juda qisqa. Kamida 10 ta belgi yozing:")
        bot.register_next_step_handler(msg, process_description_step)
        return

    user_drafts[user_id]["description"] = text
    render_step_5_currency(message.chat.id)


def render_step_5_currency(chat_id, message_id=None):
    bot.clear_step_handler_by_chat_id(chat_id)
    markup = types.InlineKeyboardMarkup(row_width=2)
    markup.add(
        types.InlineKeyboardButton("💵 Dollar ($)", callback_data="wiz_curr_USD"),
        types.InlineKeyboardButton("🇺🇿 So'm (UZS)", callback_data="wiz_curr_UZS")
    )
    markup.add(
        types.InlineKeyboardButton("⬅️ Orqaga", callback_data="wiz_back_to_desc"),
        types.InlineKeyboardButton("❌ Bekor qilish", callback_data="cancel_action")
    )

    text = (
        "💰 <b>5-bosqich:</b> Valyutani tanlang:\n\n"
        "Oylik to'lov narxini qaysi valyutada kiritmoqchisiz?"
    )
    if message_id:
        try:
            bot.edit_message_text(chat_id=chat_id, message_id=message_id, text=text, reply_markup=markup)
            return
        except Exception:
            pass
    bot.send_message(chat_id=chat_id, text=text, reply_markup=markup)


@bot.callback_query_handler(func=lambda call: call.data == "wiz_back_to_desc")
def handle_back_to_desc(call: types.CallbackQuery):
    bot.clear_step_handler_by_chat_id(call.message.chat.id)
    render_step_4_description(call.message.chat.id)


@bot.callback_query_handler(func=lambda call: call.data in ["wiz_curr_USD", "wiz_curr_UZS"])
def handle_currency_selection(call: types.CallbackQuery):
    user_id = call.from_user.id
    if user_id not in user_drafts:
        init_user_draft(call.from_user)

    currency = "USD" if call.data == "wiz_curr_USD" else "UZS"
    user_drafts[user_id]["currency"] = currency
    render_step_5b_price(call.message.chat.id, currency)


def render_step_5b_price(chat_id, currency="USD"):
    bot.clear_step_handler_by_chat_id(chat_id)
    markup = types.InlineKeyboardMarkup(row_width=2)
    markup.add(
        types.InlineKeyboardButton("⬅️ Valyutani o'zgartirish", callback_data="wiz_back_to_curr"),
        types.InlineKeyboardButton("❌ Bekor qilish", callback_data="cancel_action")
    )

    if currency == "USD":
        prompt_text = (
            "💵 <b>Narxni kiriting (AQSH dollarida):</b>\n"
            "<i>(Masalan: 50 yoki 150)</i>"
        )
    else:
        prompt_text = (
            "🇺🇿 <b>Narxni kiriting (O'zbek so'mida):</b>\n"
            "<i>(Masalan: 1 500 000 yoki 2000000)</i>"
        )

    msg = bot.send_message(chat_id, prompt_text, reply_markup=markup)
    bot.register_next_step_handler(msg, process_price_step)


@bot.callback_query_handler(func=lambda call: call.data == "wiz_back_to_curr")
def handle_back_to_curr(call: types.CallbackQuery):
    bot.clear_step_handler_by_chat_id(call.message.chat.id)
    render_step_5_currency(call.message.chat.id, message_id=call.message.message_id)


def process_price_step(message: types.Message):
    user_id = message.from_user.id
    if user_id not in user_drafts:
        bot.send_message(message.chat.id, "Boshidan boshlang: /new", reply_markup=get_main_menu_keyboard())
        return

    text = (message.text or "").strip()
    if text in ["⬅️ Orqaga", "/back"]:
        render_step_5_currency(message.chat.id)
        return
    if text in ["❌ Bekor qilish", "/cancel"]:
        handle_cancel_msg(message)
        return

    # Tozalash
    cleaned = text.replace("$", "").replace(" ", "").replace(",", "").replace("so'm", "").replace("som", "")
    try:
        price = int(round(float(cleaned)))
        if price <= 0:
            raise ValueError
    except ValueError:
        curr = user_drafts[user_id].get("currency", "USD")
        hint = "50 yoki 100" if curr == "USD" else "1500000"
        msg = bot.send_message(message.chat.id, f"❌ Noto'g'ri narx. Iltimos, faqat musbat son yozing (masalan: {hint}):")
        bot.register_next_step_handler(msg, process_price_step)
        return

    user_drafts[user_id]["price"] = price
    render_step_6_gender(message.chat.id, user_id=user_id)


def render_step_6_gender(chat_id, user_id=None, message_id=None):
    bot.clear_step_handler_by_chat_id(chat_id)
    uid = user_id or chat_id
    draft = user_drafts.get(uid, {})
    is_need = draft.get("listing_type") == "need_room"

    markup = types.InlineKeyboardMarkup(row_width=1)
    if is_need:
        markup.add(
            types.InlineKeyboardButton("👨 Yigit kishiman / Erkak", callback_data="wiz_gender_male"),
            types.InlineKeyboardButton("👩 Qiz bolaman / Ayol", callback_data="wiz_gender_female"),
        )
        text = "👤 <b>6-bosqich:</b> O'zingizning jinsingizni tanlang:\n\n<i>(Kvartira egalari va sheriklar sizni to'g'ri topishi uchun o'z jinsingizni ko'rsating)</i>"
    else:
        markup.add(
            types.InlineKeyboardButton("👨 Faqat erkaklar / yigitlar", callback_data="wiz_gender_male"),
            types.InlineKeyboardButton("👩 Faqat ayollar / qizlar", callback_data="wiz_gender_female"),
            types.InlineKeyboardButton("🤝 Farqi yo'q", callback_data="wiz_gender_any"),
        )
        text = "👥 <b>6-bosqich:</b> Kimlar uchun mo'ljallangan (Sherik talabi)?"

    markup.row(
        types.InlineKeyboardButton("⬅️ Orqaga", callback_data="wiz_back_to_price"),
        types.InlineKeyboardButton("❌ Bekor qilish", callback_data="cancel_action")
    )
    if message_id:
        try:
            bot.edit_message_text(chat_id=chat_id, message_id=message_id, text=text, reply_markup=markup)
            return
        except Exception:
            pass
    bot.send_message(chat_id=chat_id, text=text, reply_markup=markup)


@bot.callback_query_handler(func=lambda call: call.data == "wiz_back_to_price")
def handle_back_to_price(call: types.CallbackQuery):
    bot.clear_step_handler_by_chat_id(call.message.chat.id)
    user_id = call.from_user.id
    currency = user_drafts.get(user_id, {}).get("currency", "USD")
    render_step_5b_price(call.message.chat.id, currency)


@bot.callback_query_handler(func=lambda call: call.data in ["wiz_gender_male", "wiz_gender_female", "wiz_gender_any"])
def handle_gender_step(call: types.CallbackQuery):
    user_id = call.from_user.id
    if user_id not in user_drafts:
        init_user_draft(call.from_user)

    gender_map = {"wiz_gender_male": "male", "wiz_gender_female": "female", "wiz_gender_any": "any"}
    user_drafts[user_id]["gender_preference"] = gender_map[call.data]

    render_step_6b_capacity(call.message.chat.id, user_id=user_id, message_id=call.message.message_id)


# ==================== 6B-BOSQICH: NECHTA SHERIK KERAK ====================

def render_step_6b_capacity(chat_id, user_id, message_id=None):
    bot.clear_step_handler_by_chat_id(chat_id)
    if user_id not in user_drafts:
        user_drafts[user_id] = {"capacity": 1}

    draft = user_drafts[user_id]
    is_have = draft.get("listing_type") == "have_room"

    markup = types.InlineKeyboardMarkup(row_width=3)
    markup.add(
        types.InlineKeyboardButton("1 nafar", callback_data="wiz_cap_1"),
        types.InlineKeyboardButton("2 nafar", callback_data="wiz_cap_2"),
        types.InlineKeyboardButton("3 nafar", callback_data="wiz_cap_3"),
        types.InlineKeyboardButton("4 nafar", callback_data="wiz_cap_4"),
        types.InlineKeyboardButton("5+ nafar", callback_data="wiz_cap_5"),
        types.InlineKeyboardButton("✏️ Boshqa son", callback_data="wiz_cap_custom")
    )
    markup.row(
        types.InlineKeyboardButton("⬅️ Orqaga", callback_data="wiz_back_to_gender"),
        types.InlineKeyboardButton("❌ Bekor qilish", callback_data="cancel_action")
    )

    if is_have:
        text = "👥 <b>6B-bosqich:</b> Nechta sherik kerak?\n\n<i>Xonaga nechta kishi qabul qilmoqchisiz:</i>"
    else:
        text = "👥 <b>6B-bosqich:</b> Necha kishi bo'lib joy qidiryapsiz?\n\n<i>(O'zingiz bilan birga turadiganlar soni):</i>"

    if message_id:
        try:
            bot.edit_message_text(chat_id=chat_id, message_id=message_id, text=text, reply_markup=markup)
            return
        except Exception:
            pass
    bot.send_message(chat_id=chat_id, text=text, reply_markup=markup)


@bot.callback_query_handler(func=lambda call: call.data.startswith("wiz_cap_"))
def handle_capacity_choice(call: types.CallbackQuery):
    user_id = call.from_user.id
    if user_id not in user_drafts:
        init_user_draft(call.from_user)

    val_str = call.data.replace("wiz_cap_", "")
    if val_str == "custom":
        msg = bot.send_message(call.message.chat.id, "✏️ <b>Nechta sherik kerakligini raqamda yozing:</b>\n<i>(Masalan: 1, 2, 4...)</i>")
        bot.register_next_step_handler(msg, process_custom_capacity_step)
        return

    try:
        user_drafts[user_id]["capacity"] = int(val_str)
    except Exception:
        user_drafts[user_id]["capacity"] = 1

    render_step_6c_residents(call.message.chat.id, user_id=user_id, message_id=call.message.message_id)


def process_custom_capacity_step(message: types.Message):
    user_id = message.from_user.id
    if user_id not in user_drafts:
        return
    text = (message.text or "").strip()
    digits = "".join(c for c in text if c.isdigit())
    val = int(digits) if digits else 1
    user_drafts[user_id]["capacity"] = max(1, min(val, 50))
    render_step_6c_residents(message.chat.id, user_id=user_id)


# ==================== 6C-BOSQICH: JAMI NECHTA ODAM TURADI ====================

def render_step_6c_residents(chat_id, user_id, message_id=None):
    bot.clear_step_handler_by_chat_id(chat_id)
    if user_id not in user_drafts:
        user_drafts[user_id] = {"total_residents": 2}

    markup = types.InlineKeyboardMarkup(row_width=3)
    markup.add(
        types.InlineKeyboardButton("Jami 1 kishi", callback_data="wiz_tot_1"),
        types.InlineKeyboardButton("Jami 2 kishi", callback_data="wiz_tot_2"),
        types.InlineKeyboardButton("Jami 3 kishi", callback_data="wiz_tot_3"),
        types.InlineKeyboardButton("Jami 4 kishi", callback_data="wiz_tot_4"),
        types.InlineKeyboardButton("Jami 5 kishi", callback_data="wiz_tot_5"),
        types.InlineKeyboardButton("Jami 6+ kishi", callback_data="wiz_tot_6"),
        types.InlineKeyboardButton("✏️ Boshqa son", callback_data="wiz_tot_custom")
    )
    markup.row(
        types.InlineKeyboardButton("⬅️ Orqaga", callback_data="wiz_back_to_cap"),
        types.InlineKeyboardButton("❌ Bekor qilish", callback_data="cancel_action")
    )

    text = (
        "🏠 <b>6C-bosqich:</b> Kvartirada umumiy hisobda jami nechta odam turadi?\n\n"
        "<i>(O'zingiz + sheriklar va barcha birga yashovchilar soni):</i>"
    )

    if message_id:
        try:
            bot.edit_message_text(chat_id=chat_id, message_id=message_id, text=text, reply_markup=markup)
            return
        except Exception:
            pass
    bot.send_message(chat_id=chat_id, text=text, reply_markup=markup)


@bot.callback_query_handler(func=lambda call: call.data.startswith("wiz_tot_"))
def handle_residents_choice(call: types.CallbackQuery):
    user_id = call.from_user.id
    if user_id not in user_drafts:
        init_user_draft(call.from_user)

    cap = user_drafts[user_id].get("capacity", 1) or 1
    val_str = call.data.replace("wiz_tot_", "")
    if val_str == "custom":
        markup = types.InlineKeyboardMarkup(row_width=2)
        markup.add(
            types.InlineKeyboardButton("⬅️ Orqaga", callback_data="wiz_back_to_residents_only"),
            types.InlineKeyboardButton("❌ Bekor qilish", callback_data="cancel_action")
        )
        msg = bot.send_message(
            call.message.chat.id,
            f"✏️ <b>Kvartirada jami yashaydiganlar sonini yozing:</b>\n<i>(Kamida {cap} kishi)</i>",
            reply_markup=markup
        )
        bot.register_next_step_handler(msg, process_custom_residents_step)
        return

    try:
        val = int(val_str)
    except Exception:
        val = max(2, cap)

    if val < cap:
        try:
            bot.answer_callback_query(
                call.id,
                f"⚠️ Jami yashovchilar soni kerakli sheriklar sonidan ({cap}) kam bo'lishi mumkin emas.",
                show_alert=True
            )
        except Exception:
            pass
        return

    user_drafts[user_id]["total_residents"] = val
    if user_drafts[user_id].get("listing_type") == "have_room":
        render_step_6d_rooms(call.message.chat.id, user_id=user_id, message_id=call.message.message_id)
    else:
        render_step_7_amenities(call.message.chat.id, user_id=user_id, message_id=call.message.message_id)


def process_custom_residents_step(message: types.Message):
    user_id = message.from_user.id
    if user_id not in user_drafts:
        return
    text = (message.text or "").strip()
    if text in ["⬅️ Orqaga", "/back"]:
        render_step_6c_residents(message.chat.id, user_id=user_id)
        return
    if text in ["❌ Bekor qilish", "/cancel"]:
        handle_cancel_msg(message)
        return
    digits = "".join(c for c in text if c.isdigit())
    cap = user_drafts[user_id].get("capacity", 1) or 1
    if not digits:
        msg = bot.send_message(message.chat.id, "❌ Iltimos, butun son kiriting (masalan: 3):")
        bot.register_next_step_handler(msg, process_custom_residents_step)
        return
    val = max(1, min(int(digits), 100))
    if val < cap:
        msg = bot.send_message(
            message.chat.id,
            f"❌ Umumiy odamlar soni kerakli sheriklar sonidan ({cap}) kam bo'lishi mumkin emas. Qaytadan kiriting:"
        )
        bot.register_next_step_handler(msg, process_custom_residents_step)
        return
    user_drafts[user_id]["total_residents"] = val
    if user_drafts[user_id].get("listing_type") == "have_room":
        render_step_6d_rooms(message.chat.id, user_id=user_id)
    else:
        render_step_7_amenities(message.chat.id, user_id=user_id)


@bot.callback_query_handler(func=lambda call: call.data == "wiz_back_to_cap")
def handle_back_to_capacity(call: types.CallbackQuery):
    bot.clear_step_handler_by_chat_id(call.message.chat.id)
    render_step_6b_capacity(call.message.chat.id, user_id=call.from_user.id, message_id=call.message.message_id)


@bot.callback_query_handler(func=lambda call: call.data == "wiz_back_to_residents_only")
def handle_back_to_residents_only(call: types.CallbackQuery):
    bot.clear_step_handler_by_chat_id(call.message.chat.id)
    render_step_6c_residents(call.message.chat.id, user_id=call.from_user.id, message_id=call.message.message_id)


def render_step_6d_rooms(chat_id, user_id, message_id=None):
    bot.clear_step_handler_by_chat_id(chat_id)
    markup = types.InlineKeyboardMarkup(row_width=3)
    markup.add(
        types.InlineKeyboardButton("1 xonali", callback_data="wiz_rooms_1"),
        types.InlineKeyboardButton("2 xonali", callback_data="wiz_rooms_2"),
        types.InlineKeyboardButton("3 xonali", callback_data="wiz_rooms_3"),
        types.InlineKeyboardButton("4 xonali", callback_data="wiz_rooms_4"),
        types.InlineKeyboardButton("5 xonali", callback_data="wiz_rooms_5"),
        types.InlineKeyboardButton("6+ xonali", callback_data="wiz_rooms_6"),
        types.InlineKeyboardButton("✏️ Boshqa son", callback_data="wiz_rooms_custom"),
    )
    markup.row(
        types.InlineKeyboardButton("⬅️ Orqaga", callback_data="wiz_back_to_residents_only"),
        types.InlineKeyboardButton("❌ Bekor qilish", callback_data="cancel_action")
    )

    text = (
        "🚪 <b>6D-bosqich:</b> Kvartira / uy necha xonali?\n\n"
        "<i>Umumiy xonalar sonini tanlang:</i>"
    )
    if message_id:
        try:
            bot.edit_message_text(chat_id=chat_id, message_id=message_id, text=text, reply_markup=markup)
            return
        except Exception:
            pass
    bot.send_message(chat_id=chat_id, text=text, reply_markup=markup)


@bot.callback_query_handler(func=lambda call: call.data.startswith("wiz_rooms_"))
def handle_rooms_choice(call: types.CallbackQuery):
    user_id = call.from_user.id
    if user_id not in user_drafts:
        init_user_draft(call.from_user)

    val_str = call.data.replace("wiz_rooms_", "")
    if val_str == "custom":
        markup = types.InlineKeyboardMarkup(row_width=2)
        markup.add(
            types.InlineKeyboardButton("⬅️ Orqaga", callback_data="wiz_back_to_rooms"),
            types.InlineKeyboardButton("❌ Bekor qilish", callback_data="cancel_action")
        )
        msg = bot.send_message(
            call.message.chat.id,
            "✏️ <b>Xonalar sonini raqam bilan yozing:</b>\n<i>(Masalan: 2, 3, 7...)</i>",
            reply_markup=markup
        )
        bot.register_next_step_handler(msg, process_custom_rooms_step)
        return

    try:
        val = max(1, min(int(val_str), 50))
    except Exception:
        val = 2
    user_drafts[user_id]["rooms_count"] = val
    render_step_6e_floor(call.message.chat.id, user_id=user_id, message_id=call.message.message_id)


def process_custom_rooms_step(message: types.Message):
    user_id = message.from_user.id
    if user_id not in user_drafts:
        return
    text = (message.text or "").strip()
    if text in ["⬅️ Orqaga", "/back"]:
        render_step_6d_rooms(message.chat.id, user_id=user_id)
        return
    if text in ["❌ Bekor qilish", "/cancel"]:
        handle_cancel_msg(message)
        return
    digits = "".join(c for c in text if c.isdigit())
    if not digits or int(digits) < 1:
        msg = bot.send_message(message.chat.id, "❌ Iltimos, 1 yoki undan katta butun son kiriting:")
        bot.register_next_step_handler(msg, process_custom_rooms_step)
        return
    user_drafts[user_id]["rooms_count"] = max(1, min(int(digits), 50))
    render_step_6e_floor(message.chat.id, user_id=user_id)


@bot.callback_query_handler(func=lambda call: call.data == "wiz_back_to_rooms")
def handle_back_to_rooms(call: types.CallbackQuery):
    bot.clear_step_handler_by_chat_id(call.message.chat.id)
    render_step_6d_rooms(call.message.chat.id, user_id=call.from_user.id, message_id=call.message.message_id)


def render_step_6e_floor(chat_id, user_id, message_id=None):
    bot.clear_step_handler_by_chat_id(chat_id)
    markup = types.InlineKeyboardMarkup(row_width=3)
    markup.add(
        types.InlineKeyboardButton("1-qavat", callback_data="wiz_floor_1"),
        types.InlineKeyboardButton("2-qavat", callback_data="wiz_floor_2"),
        types.InlineKeyboardButton("3-qavat", callback_data="wiz_floor_3"),
        types.InlineKeyboardButton("4-qavat", callback_data="wiz_floor_4"),
        types.InlineKeyboardButton("5-qavat", callback_data="wiz_floor_5"),
        types.InlineKeyboardButton("6-qavat", callback_data="wiz_floor_6"),
        types.InlineKeyboardButton("7-qavat", callback_data="wiz_floor_7"),
        types.InlineKeyboardButton("8-qavat", callback_data="wiz_floor_8"),
        types.InlineKeyboardButton("9-qavat", callback_data="wiz_floor_9"),
        types.InlineKeyboardButton("✏️ Boshqa qavat", callback_data="wiz_floor_custom"),
    )
    markup.row(
        types.InlineKeyboardButton("⬅️ Orqaga", callback_data="wiz_back_to_rooms"),
        types.InlineKeyboardButton("❌ Bekor qilish", callback_data="cancel_action")
    )

    text = (
        "🏢 <b>6E-bosqich:</b> Kvartira nechanchi qavatda joylashgan?\n\n"
        "<i>Qavatni tanlang (hovli uy bo'lsa 1-qavatni tanlang):</i>"
    )
    if message_id:
        try:
            bot.edit_message_text(chat_id=chat_id, message_id=message_id, text=text, reply_markup=markup)
            return
        except Exception:
            pass
    bot.send_message(chat_id=chat_id, text=text, reply_markup=markup)


@bot.callback_query_handler(func=lambda call: call.data.startswith("wiz_floor_"))
def handle_floor_choice(call: types.CallbackQuery):
    user_id = call.from_user.id
    if user_id not in user_drafts:
        init_user_draft(call.from_user)

    val_str = call.data.replace("wiz_floor_", "")
    if val_str == "custom":
        markup = types.InlineKeyboardMarkup(row_width=2)
        markup.add(
            types.InlineKeyboardButton("⬅️ Orqaga", callback_data="wiz_back_to_floor"),
            types.InlineKeyboardButton("❌ Bekor qilish", callback_data="cancel_action")
        )
        msg = bot.send_message(
            call.message.chat.id,
            "✏️ <b>Qavat raqamini yozing:</b>\n<i>(Masalan: 10, 12...)</i>",
            reply_markup=markup
        )
        bot.register_next_step_handler(msg, process_custom_floor_step)
        return

    try:
        val = max(1, min(int(val_str), 100))
    except Exception:
        val = 1
    user_drafts[user_id]["floor"] = val
    render_step_6f_total_floors(call.message.chat.id, user_id=user_id, message_id=call.message.message_id)


def process_custom_floor_step(message: types.Message):
    user_id = message.from_user.id
    if user_id not in user_drafts:
        return
    text = (message.text or "").strip()
    if text in ["⬅️ Orqaga", "/back"]:
        render_step_6e_floor(message.chat.id, user_id=user_id)
        return
    if text in ["❌ Bekor qilish", "/cancel"]:
        handle_cancel_msg(message)
        return
    digits = "".join(c for c in text if c.isdigit())
    if not digits or int(digits) < 1:
        msg = bot.send_message(message.chat.id, "❌ Iltimos, 1 yoki undan katta qavat raqamini kiriting:")
        bot.register_next_step_handler(msg, process_custom_floor_step)
        return
    user_drafts[user_id]["floor"] = max(1, min(int(digits), 100))
    render_step_6f_total_floors(message.chat.id, user_id=user_id)


@bot.callback_query_handler(func=lambda call: call.data == "wiz_back_to_floor")
def handle_back_to_floor(call: types.CallbackQuery):
    bot.clear_step_handler_by_chat_id(call.message.chat.id)
    render_step_6e_floor(call.message.chat.id, user_id=call.from_user.id, message_id=call.message.message_id)


def render_step_6f_total_floors(chat_id, user_id, message_id=None):
    bot.clear_step_handler_by_chat_id(chat_id)
    floor_val = user_drafts.get(user_id, {}).get("floor") or 1
    candidates = sorted({n for n in [floor_val, floor_val + 1, 2, 4, 5, 9, 12, 16] if n >= floor_val})[:8]

    markup = types.InlineKeyboardMarkup(row_width=3)
    buttons = [types.InlineKeyboardButton(f"{n} qavatli", callback_data=f"wiz_tfloors_{n}") for n in candidates]
    markup.add(*buttons)
    markup.add(types.InlineKeyboardButton("✏️ Boshqa son", callback_data="wiz_tfloors_custom"))
    markup.row(
        types.InlineKeyboardButton("⬅️ Orqaga", callback_data="wiz_back_to_floor"),
        types.InlineKeyboardButton("❌ Bekor qilish", callback_data="cancel_action")
    )

    text = (
        f"🏗 <b>6F-bosqich:</b> Bino jami necha qavatli?\n\n"
        f"<i>Tanlangan qavat: <b>{floor_val}-qavat</b>. Bino qavatliligi kamida {floor_val} bo'lishi kerak:</i>"
    )
    if message_id:
        try:
            bot.edit_message_text(chat_id=chat_id, message_id=message_id, text=text, reply_markup=markup)
            return
        except Exception:
            pass
    bot.send_message(chat_id=chat_id, text=text, reply_markup=markup)


@bot.callback_query_handler(func=lambda call: call.data.startswith("wiz_tfloors_"))
def handle_total_floors_choice(call: types.CallbackQuery):
    user_id = call.from_user.id
    if user_id not in user_drafts:
        init_user_draft(call.from_user)

    floor_val = user_drafts[user_id].get("floor") or 1
    val_str = call.data.replace("wiz_tfloors_", "")
    if val_str == "custom":
        markup = types.InlineKeyboardMarkup(row_width=2)
        markup.add(
            types.InlineKeyboardButton("⬅️ Orqaga", callback_data="wiz_back_to_residents"),
            types.InlineKeyboardButton("❌ Bekor qilish", callback_data="cancel_action")
        )
        msg = bot.send_message(
            call.message.chat.id,
            f"✏️ <b>Bino necha qavatli ekanini yozing:</b>\n<i>(Kamida {floor_val})</i>",
            reply_markup=markup
        )
        bot.register_next_step_handler(msg, process_custom_total_floors_step)
        return

    try:
        val = int(val_str)
    except Exception:
        val = floor_val

    if val < floor_val:
        try:
            bot.answer_callback_query(
                call.id,
                f"⚠️ Bino qavatliligi tanlangan qavatdan ({floor_val}) kam bo'lishi mumkin emas.",
                show_alert=True
            )
        except Exception:
            pass
        return

    user_drafts[user_id]["total_floors"] = val
    render_step_7_amenities(call.message.chat.id, user_id=user_id, message_id=call.message.message_id)


def process_custom_total_floors_step(message: types.Message):
    user_id = message.from_user.id
    if user_id not in user_drafts:
        return
    text = (message.text or "").strip()
    if text in ["⬅️ Orqaga", "/back"]:
        render_step_6f_total_floors(message.chat.id, user_id=user_id)
        return
    if text in ["❌ Bekor qilish", "/cancel"]:
        handle_cancel_msg(message)
        return
    digits = "".join(c for c in text if c.isdigit())
    floor_val = user_drafts[user_id].get("floor") or 1
    if not digits:
        msg = bot.send_message(message.chat.id, "❌ Iltimos, butun son kiriting:")
        bot.register_next_step_handler(msg, process_custom_total_floors_step)
        return
    val = max(1, min(int(digits), 150))
    if val < floor_val:
        msg = bot.send_message(
            message.chat.id,
            f"❌ Bino qavatliligi tanlangan qavatdan ({floor_val}) kam bo'lishi mumkin emas. Qaytadan kiriting:"
        )
        bot.register_next_step_handler(msg, process_custom_total_floors_step)
        return
    user_drafts[user_id]["total_floors"] = val
    render_step_7_amenities(message.chat.id, user_id=user_id)


# ==================== 7-BOSQICH: JIHOZLAR (AMENITIES) ====================

def render_step_7_amenities(chat_id, user_id, message_id=None):
    bot.clear_step_handler_by_chat_id(chat_id)
    if user_id not in user_drafts:
        user_drafts[user_id] = {"amenities": []}

    selected = user_drafts[user_id].get("amenities", [])

    markup = types.InlineKeyboardMarkup(row_width=2)
    chips = []
    for idx, name in enumerate(DEFAULT_AMENITIES):
        is_sel = name in selected
        label = f"✅ {name}" if is_sel else name
        chips.append(types.InlineKeyboardButton(label, callback_data=f"wiz_am_{idx}"))
    markup.add(*chips)

    markup.row(
        types.InlineKeyboardButton("➕ Boshqa jihoz yozish", callback_data="wiz_custom_amenity")
    )
    markup.row(
        types.InlineKeyboardButton("Davom etish ➡️", callback_data="wiz_amenities_done")
    )
    markup.row(
        types.InlineKeyboardButton("⬅️ Orqaga", callback_data="wiz_back_to_residents"),
        types.InlineKeyboardButton("❌ Bekor qilish", callback_data="cancel_action")
    )

    sel_str = ", ".join(selected) if selected else "<i>Hozircha hech narsa tanlanmadi</i>"
    text = (
        "🛋 <b>7-bosqich:</b> Xonadonda bor jihozlar va qulayliklar:\n\n"
        "<i>Kerakli jihozlarni bosing (bir nechtasini tanlashingiz mumkin):</i>\n\n"
        f"Tanlanganlar:\n<b>{sel_str}</b>"
    )

    if message_id:
        try:
            bot.edit_message_text(chat_id=chat_id, message_id=message_id, text=text, reply_markup=markup)
            return
        except Exception:
            pass
    bot.send_message(chat_id=chat_id, text=text, reply_markup=markup)


@bot.callback_query_handler(func=lambda call: call.data.startswith("wiz_am_") and call.data != "wiz_amenities_done")
def handle_amenity_toggle(call: types.CallbackQuery):
    user_id = call.from_user.id
    if user_id not in user_drafts:
        init_user_draft(call.from_user)

    idx = int(call.data.replace("wiz_am_", ""))
    if 0 <= idx < len(DEFAULT_AMENITIES):
        item_name = DEFAULT_AMENITIES[idx]
        selected = user_drafts[user_id].setdefault("amenities", [])
        if item_name in selected:
            selected.remove(item_name)
        else:
            selected.append(item_name)

    render_step_7_amenities(call.message.chat.id, user_id=user_id, message_id=call.message.message_id)


@bot.callback_query_handler(func=lambda call: call.data == "wiz_custom_amenity")
def handle_custom_amenity_prompt(call: types.CallbackQuery):
    bot.clear_step_handler_by_chat_id(call.message.chat.id)
    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton("⬅️ Jihozlar ro'yxatiga qaytish", callback_data="wiz_back_to_amenities"))

    msg = bot.send_message(
        call.message.chat.id,
        "✏️ <b>Qo'shimcha jihoz yoki qulaylik nomini yozing:</b>\n"
        "<i>(Masalan: Mikroto'lqinli pech, Dazmol, Fen, Kofe mashinasi va h.k.)</i>",
        reply_markup=markup
    )
    bot.register_next_step_handler(msg, process_custom_amenity_step)


def process_custom_amenity_step(message: types.Message):
    user_id = message.from_user.id
    if user_id not in user_drafts:
        bot.send_message(message.chat.id, "Boshidan boshlang: /new", reply_markup=get_main_menu_keyboard())
        return

    text = (message.text or "").strip()
    if text in ["⬅️ Orqaga", "/back"]:
        render_step_7_amenities(message.chat.id, user_id=user_id)
        return
    if text in ["❌ Bekor qilish", "/cancel"]:
        handle_cancel_msg(message)
        return

    if len(text) >= 2:
        selected = user_drafts[user_id].setdefault("amenities", [])
        if text not in selected:
            selected.append(text)
        bot.send_message(message.chat.id, f"✅ Qo'shildi: <b>{text}</b>")

    render_step_7_amenities(message.chat.id, user_id=user_id)


@bot.callback_query_handler(func=lambda call: call.data == "wiz_back_to_amenities")
def handle_back_to_amenities(call: types.CallbackQuery):
    bot.clear_step_handler_by_chat_id(call.message.chat.id)
    render_step_7_amenities(call.message.chat.id, user_id=call.from_user.id, message_id=call.message.message_id)


@bot.callback_query_handler(func=lambda call: call.data == "wiz_back_to_residents")
def handle_back_to_residents(call: types.CallbackQuery):
    bot.clear_step_handler_by_chat_id(call.message.chat.id)
    uid = call.from_user.id
    if user_drafts.get(uid, {}).get("listing_type") == "have_room":
        render_step_6f_total_floors(call.message.chat.id, user_id=uid, message_id=call.message.message_id)
    else:
        render_step_6c_residents(call.message.chat.id, user_id=uid, message_id=call.message.message_id)


@bot.callback_query_handler(func=lambda call: call.data == "wiz_back_to_gender")
def handle_back_to_gender(call: types.CallbackQuery):
    bot.clear_step_handler_by_chat_id(call.message.chat.id)
    render_step_6_gender(call.message.chat.id, user_id=call.from_user.id, message_id=call.message.message_id)


@bot.callback_query_handler(func=lambda call: call.data == "wiz_amenities_done")
def handle_amenities_done(call: types.CallbackQuery):
    user_id = call.from_user.id
    city_id = user_drafts.get(user_id, {}).get("city_id", 1)
    if city_id == 1:
        render_step_8_metro(call.message.chat.id, user_id=user_id, message_id=call.message.message_id)
    else:
        if user_id in user_drafts:
            user_drafts[user_id]["selected_metros"] = []
            user_drafts[user_id]["near_subway"] = ""
        render_step_9_universities(call.message.chat.id, user_id=user_id, message_id=call.message.message_id)


def safe_delete_message(chat_id, message_id):
    try:
        bot.delete_message(chat_id, message_id)
    except Exception:
        pass


# ==================== 8-BOSQICH: METRO ====================

def render_step_8_metro(chat_id, user_id, message_id=None):
    bot.clear_step_handler_by_chat_id(chat_id)
    if user_id not in user_drafts:
        user_drafts[user_id] = {"selected_metros": [], "near_subway": ""}

    selected = user_drafts[user_id].setdefault("selected_metros", [])
    if not selected and user_drafts[user_id].get("near_subway"):
        for m in user_drafts[user_id]["near_subway"].split(","):
            m_s = m.strip()
            if m_s and m_s not in selected:
                selected.append(m_s)

    markup = types.InlineKeyboardMarkup(row_width=2)
    chips = []
    for idx, name in enumerate(METRO_STATIONS):
        is_sel = name in selected
        label = f"✅ {name}" if is_sel else name
        chips.append(types.InlineKeyboardButton(label, callback_data=f"wiz_metro_{idx}"))
    markup.add(*chips)

    markup.row(types.InlineKeyboardButton("➕ Boshqa metro yozish", callback_data="wiz_custom_metro"))
    markup.row(types.InlineKeyboardButton("Davom etish ➡️", callback_data="wiz_metro_done"))
    markup.row(types.InlineKeyboardButton("⏭️ Metroga yaqin emas (O'tkazish)", callback_data="wiz_skip_metro"))
    markup.row(
        types.InlineKeyboardButton("⬅️ Orqaga", callback_data="wiz_back_to_amenities"),
        types.InlineKeyboardButton("❌ Bekor qilish", callback_data="cancel_action")
    )

    sel_str = ", ".join(selected) if selected else "<i>Hozircha tanlanmadi (ixtiyoriy)</i>"
    text = (
        "🚇 <b>8-bosqich:</b> Yaqin metro bekatlari:\n\n"
        "<i>Kvartiraga yaqin metro bekatlarini tanlang (bir nechtasini tanlash mumkin) yoki o'zingiz yozing:</i>\n\n"
        f"Tanlangan metro bekatlari:\n<b>{sel_str}</b>"
    )

    if message_id:
        try:
            bot.edit_message_text(chat_id=chat_id, message_id=message_id, text=text, reply_markup=markup)
            return
        except Exception:
            pass
    bot.send_message(chat_id=chat_id, text=text, reply_markup=markup)


@bot.callback_query_handler(func=lambda call: call.data == "wiz_metro_done")
def handle_metro_done(call: types.CallbackQuery):
    user_id = call.from_user.id
    if user_id in user_drafts:
        selected = user_drafts[user_id].get("selected_metros", [])
        user_drafts[user_id]["near_subway"] = ", ".join(selected)
    render_step_9_universities(call.message.chat.id, user_id=user_id, message_id=call.message.message_id)


@bot.callback_query_handler(func=lambda call: call.data.startswith("wiz_metro_") and call.data != "wiz_metro_done")
def handle_metro_toggle(call: types.CallbackQuery):
    user_id = call.from_user.id
    if user_id not in user_drafts:
        init_user_draft(call.from_user)

    idx = int(call.data.replace("wiz_metro_", ""))
    if 0 <= idx < len(METRO_STATIONS):
        item_name = METRO_STATIONS[idx]
        selected = user_drafts[user_id].setdefault("selected_metros", [])
        if item_name in selected:
            selected.remove(item_name)
        else:
            selected.append(item_name)
        user_drafts[user_id]["near_subway"] = ", ".join(selected)

    render_step_8_metro(call.message.chat.id, user_id=user_id, message_id=call.message.message_id)


@bot.callback_query_handler(func=lambda call: call.data == "wiz_skip_metro")
def handle_skip_metro(call: types.CallbackQuery):
    user_id = call.from_user.id
    if user_id in user_drafts:
        user_drafts[user_id]["selected_metros"] = []
        user_drafts[user_id]["near_subway"] = ""
    render_step_9_universities(call.message.chat.id, user_id=user_id, message_id=call.message.message_id)


@bot.callback_query_handler(func=lambda call: call.data == "wiz_custom_metro")
def handle_custom_metro_prompt(call: types.CallbackQuery):
    bot.clear_step_handler_by_chat_id(call.message.chat.id)
    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton("⬅️ Metro ro'yxatiga qaytish", callback_data="wiz_back_to_metro"))

    msg = bot.send_message(
        call.message.chat.id,
        "✏️ <b>Yaqin metro bekati nomini yozing:</b>\n<i>(Masalan: Chilonzor, Alisher Navoiy, Turkiston...)</i>",
        reply_markup=markup
    )
    bot.register_next_step_handler(msg, process_custom_metro_step)


def process_custom_metro_step(message: types.Message):
    user_id = message.from_user.id
    if user_id not in user_drafts:
        bot.send_message(message.chat.id, "Boshidan boshlang: /new", reply_markup=get_main_menu_keyboard())
        return

    text = (message.text or "").strip()
    if text in ["⬅️ Orqaga", "/back"]:
        render_step_8_metro(message.chat.id, user_id=user_id)
        return
    if text in ["❌ Bekor qilish", "/cancel"]:
        handle_cancel_msg(message)
        return

    if len(text) >= 2:
        selected = user_drafts[user_id].setdefault("selected_metros", [])
        if text not in selected:
            selected.append(text)
        user_drafts[user_id]["near_subway"] = ", ".join(selected)
        bot.send_message(message.chat.id, f"✅ Qo'shildi: <b>{text}</b>")

    render_step_8_metro(message.chat.id, user_id=user_id)


@bot.callback_query_handler(func=lambda call: call.data == "wiz_back_to_metro")
def handle_back_to_metro(call: types.CallbackQuery):
    bot.clear_step_handler_by_chat_id(call.message.chat.id)
    render_step_8_metro(call.message.chat.id, user_id=call.from_user.id, message_id=call.message.message_id)


# ==================== 9-BOSQICH: O'QISH JOYLARI (OTM) ====================

def render_step_9_universities(chat_id, user_id, message_id=None):
    bot.clear_step_handler_by_chat_id(chat_id)
    if user_id not in user_drafts:
        user_drafts[user_id] = {"nearby_universities": []}

    selected = user_drafts[user_id].get("nearby_universities", [])
    city_id = user_drafts[user_id].get("city_id", 1)
    city_name = user_drafts[user_id].get("city_name") or dict(CITIES).get(city_id, "Toshkent")
    uni_list = CITY_UNIVERSITIES.get(city_id, CITY_UNIVERSITIES[1])

    markup = types.InlineKeyboardMarkup(row_width=2)
    chips = []
    for idx, name in enumerate(uni_list):
        is_sel = name in selected
        label = f"✅ {name}" if is_sel else name
        chips.append(types.InlineKeyboardButton(label, callback_data=f"wiz_uni_{idx}"))
    markup.add(*chips)

    markup.row(types.InlineKeyboardButton("➕ Boshqa OTM yozish", callback_data="wiz_custom_uni"))
    markup.row(types.InlineKeyboardButton("Davom etish ➡️", callback_data="wiz_unis_done"))
    
    back_cb = "wiz_back_to_metro" if city_id == 1 else "wiz_back_to_amenities"
    markup.row(
        types.InlineKeyboardButton("⬅️ Orqaga", callback_data=back_cb),
        types.InlineKeyboardButton("❌ Bekor qilish", callback_data="cancel_action")
    )

    sel_str = ", ".join(selected) if selected else "<i>Hozircha tanlanmadi (ixtiyoriy)</i>"
    text = (
        f"🎓 <b>9-bosqich:</b> Yaqin o'qish joylari ({city_name}):\n\n"
        f"<i>Talabalar uchun qulay bo'lishi uchun yaqin oliygohlarni tanlang:</i>\n\n"
        f"Tanlangan OTMlar:\n<b>{sel_str}</b>"
    )

    if message_id:
        try:
            bot.edit_message_text(chat_id=chat_id, message_id=message_id, text=text, reply_markup=markup)
            return
        except Exception:
            pass
    bot.send_message(chat_id=chat_id, text=text, reply_markup=markup)



@bot.callback_query_handler(func=lambda call: call.data == "wiz_unis_done")
def handle_unis_done(call: types.CallbackQuery):
    render_step_10_photo(call.message.chat.id, user_id=call.from_user.id, message_id=call.message.message_id)


@bot.callback_query_handler(func=lambda call: call.data.startswith("wiz_uni_") and call.data != "wiz_unis_done")
def handle_uni_toggle(call: types.CallbackQuery):
    user_id = call.from_user.id
    if user_id not in user_drafts:
        init_user_draft(call.from_user)

    city_id = user_drafts[user_id].get("city_id", 1)
    uni_list = CITY_UNIVERSITIES.get(city_id, CITY_UNIVERSITIES[1])

    idx = int(call.data.replace("wiz_uni_", ""))
    if 0 <= idx < len(uni_list):
        item_name = uni_list[idx]
        selected = user_drafts[user_id].setdefault("nearby_universities", [])
        if item_name in selected:
            selected.remove(item_name)
        else:
            selected.append(item_name)

    render_step_9_universities(call.message.chat.id, user_id=user_id, message_id=call.message.message_id)


@bot.callback_query_handler(func=lambda call: call.data == "wiz_custom_uni")
def handle_custom_uni_prompt(call: types.CallbackQuery):
    bot.clear_step_handler_by_chat_id(call.message.chat.id)
    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton("⬅️ OTMlar ro'yxatiga qaytish", callback_data="wiz_back_to_unis"))

    msg = bot.send_message(
        call.message.chat.id,
        "✏️ <b>Qo'shimcha OTM yoki o'quv markazi nomini yozing:</b>\n<i>(Masalan: Toshkent davlat yuridik universiteti, Singapur, Webster...)</i>",
        reply_markup=markup
    )
    bot.register_next_step_handler(msg, process_custom_uni_step)


def process_custom_uni_step(message: types.Message):
    user_id = message.from_user.id
    if user_id not in user_drafts:
        bot.send_message(message.chat.id, "Boshidan boshlang: /new", reply_markup=get_main_menu_keyboard())
        return

    text = (message.text or "").strip()
    if text in ["⬅️ Orqaga", "/back"]:
        render_step_9_universities(message.chat.id, user_id=user_id)
        return
    if text in ["❌ Bekor qilish", "/cancel"]:
        handle_cancel_msg(message)
        return

    if len(text) >= 2:
        selected = user_drafts[user_id].setdefault("nearby_universities", [])
        if text not in selected:
            selected.append(text)
        bot.send_message(message.chat.id, f"✅ Qo'shildi: <b>{text}</b>")

    render_step_9_universities(message.chat.id, user_id=user_id)


@bot.callback_query_handler(func=lambda call: call.data == "wiz_back_to_unis")
def handle_back_to_unis(call: types.CallbackQuery):
    bot.clear_step_handler_by_chat_id(call.message.chat.id)
    render_step_9_universities(call.message.chat.id, user_id=call.from_user.id, message_id=call.message.message_id)



# ==================== 10-BOSQICH: RASMLAR ====================

def render_step_10_photo(chat_id, user_id=None, message_id=None):
    bot.clear_step_handler_by_chat_id(chat_id)
    photo_count = 0
    if user_id and user_id in user_drafts:
        photo_count = len(user_drafts[user_id].get("photo_file_ids", []))

    markup = types.InlineKeyboardMarkup()
    if photo_count > 0:
        markup.add(types.InlineKeyboardButton(f"➡️ Davom etish ({photo_count} ta rasm)", callback_data="wiz_photos_done"))
        markup.add(types.InlineKeyboardButton("🗑 Rasmlarni tozalash", callback_data="wiz_clear_photos"))
    else:
        markup.add(types.InlineKeyboardButton("⏭️ Rasmsiz davom etish", callback_data="wiz_skip_photo"))

    markup.row(
        types.InlineKeyboardButton("⬅️ Orqaga", callback_data="wiz_back_to_unis"),
        types.InlineKeyboardButton("❌ Bekor qilish", callback_data="cancel_action")
    )

    if photo_count > 0:
        text = (
            f"📸 <b>10-bosqich:</b> Yuklangan rasmlar: <b>{photo_count} ta</b>\n\n"
            f"<i>Yana boshqa rasmlar yuborishingiz mumkin. Barcha rasmlarni yuborib bo'lgach, pastdagi <b>«➡️ Davom etish»</b> tugmasini bosing:</i>"
        )
    else:
        text = (
            "📸 <b>10-bosqich:</b> Xona rasmlarini yuboring (bir yoki bir nechta):\n\n"
            "<i>Rasmlarni bittalab yoki bir nechta qilib yuborishingiz mumkin. Rasm bo'lmasa, pastdagi 'Rasmsiz davom etish' tugmasini bosing:</i>"
        )

    if message_id:
        try:
            bot.edit_message_text(chat_id=chat_id, message_id=message_id, text=text, reply_markup=markup)
        except Exception:
            bot.send_message(chat_id=chat_id, text=text, reply_markup=markup)
    else:
        bot.send_message(chat_id=chat_id, text=text, reply_markup=markup)

    bot.register_next_step_handler_by_chat_id(chat_id, process_photo_step)


def process_photo_step(message: types.Message):
    user_id = message.from_user.id
    if user_id not in user_drafts:
        return

    text = (message.text or "").strip()
    if text in ["⬅️ Orqaga", "/back"]:
        render_step_9_universities(message.chat.id, user_id=user_id)
        return
    if text in ["❌ Bekor qilish", "/cancel"]:
        handle_cancel_msg(message)
        return
    if text in ["➡️ Davom etish", "Davom etish", "/next", "/done"]:
        render_step_11_phone(message.chat.id, user_id=user_id)
        return

    if message.content_type == 'photo':
        photo = message.photo[-1]
        photo_ids = user_drafts[user_id].setdefault("photo_file_ids", [])
        photo_ids.append(photo.file_id)
        user_drafts[user_id]["photo_file_id"] = photo_ids[0]

        markup = types.InlineKeyboardMarkup()
        markup.add(types.InlineKeyboardButton(f"➡️ Davom etish ({len(photo_ids)} ta rasm)", callback_data="wiz_photos_done"))
        markup.row(
            types.InlineKeyboardButton("⬅️ Orqaga", callback_data="wiz_back_to_unis"),
            types.InlineKeyboardButton("❌ Bekor qilish", callback_data="cancel_action")
        )

        bot.send_message(
            message.chat.id,
            f"✅ Rasm qabul qilindi! Jami: <b>{len(photo_ids)} ta rasm</b>.\n\n"
            f"<i>Yana rasm yuborishingiz mumkin yoki davom etish uchun pastdagi <b>«➡️ Davom etish»</b> tugmasini bosing:</i>",
            reply_markup=markup
        )
        bot.register_next_step_handler_by_chat_id(message.chat.id, process_photo_step)
        return

    bot.send_message(
        message.chat.id,
        "Iltimos, rasm yuboring yoki pastdagi tugmalardan foydalaning."
    )
    render_step_10_photo(message.chat.id, user_id=user_id)


@bot.callback_query_handler(func=lambda call: call.data == "wiz_photos_done")
def handle_photos_done(call: types.CallbackQuery):
    bot.clear_step_handler_by_chat_id(call.message.chat.id)
    render_step_11_phone(call.message.chat.id, user_id=call.from_user.id)


@bot.callback_query_handler(func=lambda call: call.data == "wiz_clear_photos")
def handle_clear_photos(call: types.CallbackQuery):
    user_id = call.from_user.id
    if user_id in user_drafts:
        user_drafts[user_id]["photo_file_ids"] = []
        user_drafts[user_id]["photo_file_id"] = None
    render_step_10_photo(call.message.chat.id, user_id=user_id, message_id=call.message.message_id)


@bot.callback_query_handler(func=lambda call: call.data == "wiz_skip_photo")
def handle_skip_photo(call: types.CallbackQuery):
    bot.clear_step_handler_by_chat_id(call.message.chat.id)
    user_id = call.from_user.id
    if user_id in user_drafts:
        user_drafts[user_id]["photo_file_ids"] = []
        user_drafts[user_id]["photo_file_id"] = None
    render_step_11_phone(call.message.chat.id, user_id=user_id)


# ==================== 11-BOSQICH: TELEFON RAQAM ====================

def render_step_11_phone(chat_id, user_id=None):
    bot.clear_step_handler_by_chat_id(chat_id)
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True, one_time_keyboard=True)
    markup.add(types.KeyboardButton("📱 Telefon raqamimni ulashish", request_contact=True))
    markup.row(types.KeyboardButton("⬅️ Orqaga"), types.KeyboardButton("❌ Bekor qilish"))

    msg = bot.send_message(
        chat_id,
        "📞 <b>11-bosqich:</b> Bog'lanish uchun telefon raqamingizni yuboring:\n"
        "<i>Pastdagi «📱 Telefon raqamimni ulashish» tugmasini bosing yoki raqamingizni yozing (+998901234567):</i>",
        reply_markup=markup
    )
    bot.register_next_step_handler(msg, process_phone_step)


def process_phone_step(message: types.Message):
    user_id = message.from_user.id
    if user_id not in user_drafts:
        bot.send_message(message.chat.id, "Sessiya tugadi. Qaytadan boshlang: /new", reply_markup=types.ReplyKeyboardRemove())
        return

    text = (message.text or "").strip()
    if text in ["⬅️ Orqaga", "/back"]:
        bot.send_message(message.chat.id, "Orqaga qaytildi.", reply_markup=types.ReplyKeyboardRemove())
        render_step_10_photo(message.chat.id, user_id=user_id)
        return
    if text in ["❌ Bekor qilish", "/cancel"]:
        bot.send_message(message.chat.id, "E'lon bekor qilindi.", reply_markup=types.ReplyKeyboardRemove())
        handle_cancel_msg(message)
        return

    phone = ""
    if message.contact:
        phone = message.contact.phone_number
        if not phone.startswith("+"):
            phone = "+" + phone
    elif message.text:
        raw = message.text.strip()
        phone = "".join(c for c in raw if c.isdigit() or c == "+")
        if not phone.startswith("+") and phone:
            phone = "+" + phone

    if len(phone) < 9:
        msg = bot.send_message(
            message.chat.id,
            "❌ Noto'g'ri telefon raqami. Iltimos, tugma orqali yuboring yoki to'liq yozing (+998901234567):"
        )
        bot.register_next_step_handler(msg, process_phone_step)
        return

    user_drafts[user_id]["phone_number"] = phone
    bot.send_message(message.chat.id, "✅ Telefon raqamingiz qabul qilindi.", reply_markup=types.ReplyKeyboardRemove())

    # 12-bosqich: To'liq ko'rib chiqish va tasdiqlash
    render_step_12_confirm(message.chat.id, user_id=user_id)


# ==================== 12-BOSQICH: TASDIQLASH VA SAQLASH ====================

def render_step_12_confirm(chat_id, user_id, message_id=None):
    bot.clear_step_handler_by_chat_id(chat_id)
    if user_id not in user_drafts:
        bot.send_message(chat_id, "Sessiya tugadi. Qaytadan boshlang: /new", reply_markup=get_main_menu_keyboard())
        return

    draft = user_drafts[user_id]

    type_name = "🏠 Xonam bor (Sherik kerak)" if draft.get("listing_type") == "have_room" else "🔍 Xona kerak (Ijara qidiryapman)"
    city_name = draft.get("city_name") or dict(CITIES).get(draft.get("city_id", 1), "Toshkent")
    district_name = draft.get("district_name") or ""
    address_line = draft.get("address_line") or ""

    loc_parts = [city_name]
    if district_name:
        loc_parts.append(district_name)
    if address_line:
        loc_parts.append(address_line)
    loc_disp = " • ".join(loc_parts)

    price_disp = format_price_display(draft.get("price", 0), draft.get("currency", "USD"))

    is_have = draft.get("listing_type") == "have_room"
    if is_have:
        gender_map = {
            "male": "👨 Faqat o'g'il bolalar / erkaklar",
            "female": "👩 Faqat qizlar / ayollar",
            "any": "🤝 Farqi yo'q"
        }
        gender_disp = gender_map.get(draft.get("gender_preference"), "Farqi yo'q")
        gender_line = f"👥 <b>Kim uchun:</b> {gender_disp}"
    else:
        gender_disp = "👨 Yigit kishi" if draft.get("gender_preference") == "male" else ("👩 Qiz bola" if draft.get("gender_preference") == "female" else "Kiritilmagan")
        gender_line = f"👤 <b>Qidiruvchining jinsi:</b> {gender_disp}"

    amenities = draft.get("amenities", [])
    amenities_disp = ", ".join(amenities) if amenities else "Kiritilmadi"

    metros = draft.get("selected_metros", [])
    if not metros and draft.get("near_subway"):
        metros = [m.strip() for m in draft.get("near_subway", "").split(",") if m.strip()]
    metro_disp = ", ".join(metros) if metros else "Metroga yaqin emas"

    unis = draft.get("nearby_universities", [])
    unis_disp = ", ".join(unis) if unis else "Kiritilmadi"

    photos = draft.get("photo_file_ids", [])
    photos_count = len(photos)

    room_lines = ""
    if is_have:
        rc = draft.get("rooms_count")
        fl = draft.get("floor")
        tf = draft.get("total_floors")
        if rc:
            room_lines += f"🚪 <b>Xonalar soni:</b> {rc} xonali\n"
        if fl and tf:
            room_lines += f"🏢 <b>Qavat:</b> {fl} / {tf}\n"
        elif fl:
            room_lines += f"🏢 <b>Qavat:</b> {fl}-qavat\n"

    summary_card = (
        "📋 <b>E'LONNI TASDIQLASH (12-bosqich)</b>\n\n"
        "<i>E'lon ma'lumotlarini diqqat bilan tekshiring:</i>\n\n"
        f"🏷 <b>Sarlavha:</b> {draft.get('title', '')}\n"
        f"📝 <b>Tavsif:</b> {draft.get('description', '')}\n"
        f"📌 <b>E'lon turi:</b> {type_name}\n"
        f"📍 <b>Joylashuv:</b> {loc_disp}\n"
        f"💰 <b>Narxi:</b> {price_disp}\n"
        f"{gender_line}\n"
        f"👥 <b>Talab qilinadigan sherik:</b> {draft.get('capacity', 1)} nafar\n"
        f"🏠 <b>Kvartirada jami yashovchilar:</b> {draft.get('total_residents', 2)} kishi\n"
        f"{room_lines}"
        f"🚇 <b>Yaqin metro:</b> {metro_disp}\n"
        f"🎓 <b>Yaqin OTMlar:</b> {unis_disp}\n"
        f"🛋 <b>Qulayliklar:</b> {amenities_disp}\n"
        f"📸 <b>Rasmlar:</b> {photos_count} ta rasm\n"
        f"📞 <b>Bog'lanish:</b> {draft.get('phone_number', '')}\n\n"
        "Hammasi to'g'ri bo'lsa, pastdagi <b>«✅ E'lonni saqlash»</b> tugmasini bosing:"
    )

    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton("✅ E'lonni saqlash", callback_data="wiz_confirm_save"))
    markup.row(
        types.InlineKeyboardButton("⬅️ Telefonni o'zgartirish", callback_data="wiz_back_to_phone"),
        types.InlineKeyboardButton("❌ Bekor qilish", callback_data="cancel_action")
    )

    if photos:
        try:
            bot.send_photo(
                chat_id=chat_id,
                photo=photos[0],
                caption=summary_card,
                reply_markup=markup
            )
            return
        except Exception:
            pass

    if message_id:
        try:
            bot.edit_message_text(chat_id=chat_id, message_id=message_id, text=summary_card, reply_markup=markup)
            return
        except Exception:
            pass
    bot.send_message(chat_id=chat_id, text=summary_card, reply_markup=markup)


@bot.callback_query_handler(func=lambda call: call.data == "wiz_back_to_phone")
def handle_back_to_phone(call: types.CallbackQuery):
    bot.clear_step_handler_by_chat_id(call.message.chat.id)
    render_step_11_phone(call.message.chat.id, user_id=call.from_user.id)


@bot.callback_query_handler(func=lambda call: call.data == "wiz_confirm_save")
def handle_confirm_save(call: types.CallbackQuery):
    user_id = call.from_user.id
    chat_id = call.message.chat.id
    bot.clear_step_handler_by_chat_id(chat_id)

    if user_id not in user_drafts:
        bot.send_message(chat_id, "Sessiya tugadi. Qaytadan boshlang: /new", reply_markup=get_main_menu_keyboard())
        return

    wait_msg = bot.send_message(chat_id, "⏳ E'lon saqlanmoqda, kuting...")

    draft = user_drafts[user_id]

    try:
        _ensure_django()
        from rest_framework import exceptions as drf_exceptions
        from listings.serializers import ListingCreateUpdateSerializer
        from users.services import log_admin_action

        # 1. Telegram foydalanuvchisini ORM orqali olish / yaratish
        tg_identity = SimpleNamespace(
            id=draft.get("telegram_id", user_id),
            first_name=draft.get("first_name") or call.from_user.first_name or "Telegram User",
            last_name=draft.get("last_name") or call.from_user.last_name or "",
            username=draft.get("username") or call.from_user.username or "",
        )
        try:
            user = _get_or_create_bot_user(
                tg_identity,
                phone_number=draft.get("phone_number", ""),
            )
        except PermissionError as auth_err:
            safe_delete_message(chat_id, wait_msg.message_id)
            bot.send_message(
                chat_id=chat_id,
                text=f"❌ Autentifikatsiya xatosi: {html.escape(str(auth_err))}",
                reply_markup=get_main_menu_keyboard()
            )
            return

        # 2. E'lonni mavjud serializer va moderatsiya servisi orqali yaratish
        near_subway = draft.get("near_subway", "")
        if not near_subway and draft.get("selected_metros"):
            near_subway = ", ".join(draft.get("selected_metros"))

        listing_payload = {
            "title": draft.get("title", "Sherik kerak"),
            "description": draft.get("description", "Kvartiraga sherik kerak"),
            "listing_type": draft.get("listing_type", "have_room"),
            "city_id": draft.get("city_id", 1),
            "district_id": draft.get("district_id"),
            "address_line": draft.get("address_line", ""),
            "price": int(round(float(draft.get("price", 100)))),
            "currency": draft.get("currency", "USD"),
            "capacity": draft.get("capacity", 1),
            "total_residents": draft.get("total_residents", 2),
            "gender_preference": draft.get("gender_preference", "any"),
            "amenities": draft.get("amenities", []),
            "near_subway": near_subway,
            "nearby_universities": draft.get("nearby_universities", []),
        }
        if listing_payload["listing_type"] == "have_room":
            if draft.get("rooms_count"):
                listing_payload["rooms_count"] = draft["rooms_count"]
            if draft.get("floor"):
                listing_payload["floor"] = draft["floor"]
            if draft.get("total_floors"):
                listing_payload["total_floors"] = draft["total_floors"]

        req_ctx = _build_bot_request_context(user)
        serializer = ListingCreateUpdateSerializer(data=listing_payload, context={"request": req_ctx})
        try:
            serializer.is_valid(raise_exception=True)
            listing = serializer.save()
        except drf_exceptions.ValidationError as val_err:
            safe_delete_message(chat_id, wait_msg.message_id)
            bot.send_message(
                chat_id=chat_id,
                text=f"❌ E'lon yaratishda xato: {html.escape(_format_validation_error(val_err.detail))}",
                reply_markup=get_main_menu_keyboard()
            )
            return

        log_admin_action(user, "BOT_CREATE_LISTING", listing, "Telegram bot orqali e'lon yaratildi")

        listing_id = listing.id
        mod_status = listing.moderation_status

        # 3. Rasmlarni ListingPhoto modeliga saqlash (yuklash xatolari aniq ko'rsatiladi)
        photo_ids = draft.get("photo_file_ids", [])
        if not photo_ids and draft.get("photo_file_id"):
            photo_ids = [draft["photo_file_id"]]

        uploaded_count = 0
        photo_errors = []
        for idx, photo_id in enumerate(photo_ids):
            try:
                _save_bot_listing_photo(listing, photo_id, is_main=(uploaded_count == 0), idx=idx)
                uploaded_count += 1
            except Exception as pe:
                err_detail = _format_validation_error(getattr(pe, "detail", str(pe)))
                photo_errors.append(f"{idx + 1}-rasm: {err_detail}")

        # Tugatish va tozalash
        if user_id in user_drafts:
            del user_drafts[user_id]

        loc_parts = [draft.get("city_name") or "Toshkent"]
        if draft.get("district_name"):
            loc_parts.append(draft["district_name"])
        if draft.get("address_line"):
            loc_parts.append(draft["address_line"])
        loc_disp = " • ".join(loc_parts)

        price_disp = format_price_display(listing_payload["price"], listing_payload["currency"])
        amenities_disp = ", ".join(listing_payload["amenities"]) if listing_payload["amenities"] else "Yo'q"
        metro_disp = listing_payload["near_subway"] if listing_payload["near_subway"] else "Yo'q"
        unis_disp = ", ".join(listing_payload["nearby_universities"]) if listing_payload["nearby_universities"] else "Yo'q"

        if mod_status == "approved":
            status_line = "📌 <b>Holat:</b> ✅ Faol (sayt va botda ko'rinmoqda)"
            status_note = "<i>E'loningiz muvaffaqiyatli chop etildi!</i>"
        else:
            status_line = "📌 <b>Holat:</b> ⏳ Moderatsiyada (kutilmoqda)"
            status_note = "<i>Adminlarimiz tekshirib tasdiqlagach, e'lon ilovada va botda hamma uchun ko'rinadi!</i>"

        room_summary_line = ""
        if listing_payload.get("rooms_count"):
            room_summary_line += f"🚪 <b>Xonalar:</b> {listing_payload['rooms_count']} xonali\n"
        if listing_payload.get("floor") and listing_payload.get("total_floors"):
            room_summary_line += f"🏢 <b>Qavat:</b> {listing_payload['floor']} / {listing_payload['total_floors']}\n"

        photo_warn_block = ""
        if photo_errors:
            errors_joined = "\n".join(f"• {html.escape(msg)}" for msg in photo_errors)
            photo_warn_block = f"\n\n⚠️ <b>Ba'zi rasmlar yuklanmadi:</b>\n{errors_joined}"

        success_text = (
            f"🎉 <b>E'loningiz muvaffaqiyatli saqlandi!</b>\n\n"
            f"📋 <b>E'lon raqami:</b> #{listing_id}\n"
            f"📍 <b>Joylashuv:</b> {html.escape(loc_disp)}\n"
            f"💰 <b>Narx:</b> {price_disp}\n"
            f"{room_summary_line}"
            f"🚇 <b>Yaqin metro:</b> {html.escape(metro_disp)}\n"
            f"🎓 <b>Yaqin OTMlar:</b> {html.escape(unis_disp)}\n"
            f"🛋 <b>Jihozlar:</b> {html.escape(amenities_disp)}\n"
            f"📸 <b>Yuklangan rasmlar:</b> {uploaded_count} ta\n"
            f"{status_line}\n\n"
            f"{status_note}{photo_warn_block}"
        )

        fin_markup = types.InlineKeyboardMarkup()
        fin_markup.add(types.InlineKeyboardButton(
            text="📱 Ilovada ko'rish",
            web_app=types.WebAppInfo(url=f"{MINI_APP_URL}/listings/{listing_id}")
        ))
        fin_markup.add(types.InlineKeyboardButton(text="🏠 Bosh menyu", callback_data="btn_back_to_menu"))

        safe_delete_message(chat_id, wait_msg.message_id)
        bot.send_message(
            chat_id=chat_id,
            text=success_text,
            reply_markup=fin_markup
        )

    except Exception as e:
        safe_delete_message(chat_id, wait_msg.message_id)
        bot.send_message(
            chat_id=chat_id,
            text=f"❌ Tizim xatosi yuz berdi: {e}",
            reply_markup=get_main_menu_keyboard()
        )


def handle_cancel_msg(message: types.Message):
    """Xabar orqali bekor qilish."""
    user_id = message.from_user.id
    bot.clear_step_handler_by_chat_id(message.chat.id)
    if user_id in user_drafts:
        del user_drafts[user_id]
    bot.send_message(
        chat_id=message.chat.id,
        text="❌ E'lon berish bekor qilindi.\n\n📌 Asosiy menyu:",
        reply_markup=get_main_menu_keyboard()
    )


@bot.callback_query_handler(func=lambda call: call.data == "btn_my_listings")
def handle_my_listings(call: types.CallbackQuery):
    chat_id = call.message.chat.id
    if not is_allowed_user(call.from_user):
        bot.answer_callback_query(call.id, "⛔ Kirish cheklangan! Bot hozirda yopiq test rejimida.", show_alert=True)
        return
    bot.clear_step_handler_by_chat_id(chat_id)

    try:
        db_user = _ensure_bot_registered(
            chat_id,
            call.from_user,
            next_action="my_listings",
            prompt_heading="👤 <b>Mening e'lonlarim</b> bo'limiga kirish uchun avval telefon raqamingiz bilan ro'yxatdan o'ting:",
        )
    except PermissionError as auth_err:
        bot.send_message(chat_id, f"⛔ <b>Kirish cheklangan!</b>\n\n{html.escape(str(auth_err))}", reply_markup=types.ReplyKeyboardRemove())
        return
    if not db_user:
        return

    _show_my_listings(chat_id, call.from_user, db_user=db_user)


def _show_my_listings(chat_id, tg_user, db_user=None):
    wait_msg = bot.send_message(chat_id, "⏳ E'lonlaringiz yuklanmoqda...")

    try:
        _ensure_django()
        from listings.services import get_user_listings_queryset

        try:
            user = db_user or _get_or_create_bot_user(tg_user)
        except PermissionError as auth_err:
            safe_delete_message(chat_id, wait_msg.message_id)
            bot.send_message(chat_id, f"❌ Tizimga ulanishda xatolik: {html.escape(str(auth_err))}", reply_markup=get_main_menu_keyboard())
            return

        listings = list(get_user_listings_queryset(user))
        safe_delete_message(chat_id, wait_msg.message_id)

        results = _serialize_listings_for_bot(listings, viewer=user)
        if not results:
            markup = types.InlineKeyboardMarkup()
            markup.add(types.InlineKeyboardButton("📋 Yangi e'lon berish", callback_data="btn_new_listing"))
            markup.add(types.InlineKeyboardButton("🏠 Bosh menyu", callback_data="btn_back_to_menu"))
            bot.send_message(
                chat_id=chat_id,
                text="📭 <b>Sizda hali e'lonlar mavjud emas.</b>\n\nBirinchi e'loningizni joylashtirish uchun pastdagi tugmani bosing:",
                reply_markup=markup
            )
            return

        bot.send_message(
            chat_id=chat_id,
            text=f"👤 <b>Sizning e'lonlaringiz (jami {len(results)} ta):</b>\n\n<i>Har bir e'lonni tahrirlashingiz, o'chirishingiz yoki ilovada ko'rishingiz mumkin:</i>"
        )

        status_map = {
            "pending": "⏳ Moderatsiyada (kutilmoqda)",
            "approved": "✅ Faol va tasdiqlangan",
            "rejected": "❌ Rad etilgan",
            "closed": "🔒 Yopilgan / Arxivda"
        }

        for l in results:
            lid = l.get("id")
            type_icon = "🏠 Xonam bor (Sherik kerak)" if l.get("listing_type") == "have_room" else "🔍 Xona kerak (Ijara qidiryapman)"
            price_disp = format_price_display(l.get('price', 0), l.get('currency', 'USD'))
            st_text = status_map.get(l.get("moderation_status"), l.get("moderation_status"))

            city_name = l.get("city_name") or "O'zbekiston"
            district_name = l.get("district_name")
            addr_line = l.get("address_line")
            loc_parts = [city_name]
            if district_name:
                loc_parts.append(district_name)
            if addr_line:
                loc_parts.append(addr_line)
            loc_disp = " • ".join(loc_parts)

            metro_line = f"\n🚇 <b>Metro:</b> {l.get('near_subway')}" if l.get('near_subway') else ""
            unis = l.get("nearby_universities", [])
            unis_line = f"\n🎓 <b>OTM:</b> {', '.join(unis)}" if unis else ""
            cap = l.get("capacity", 1)
            tot = l.get("total_residents", 2)
            rej_line = f"\n⚠️ <b>Rad etish sababi:</b> {l.get('rejection_reason')}" if l.get('rejection_reason') else ""
            room_details = []
            if l.get("rooms_count"):
                room_details.append(f"{l['rooms_count']} xona")
            if l.get("floor") and l.get("total_floors"):
                room_details.append(f"{l['floor']}/{l['total_floors']}-qavat")
            room_line = f"\n🚪 <b>Uy:</b> {' • '.join(room_details)}" if room_details else ""

            card_text = (
                f"<b>{l.get('title')}</b>\n\n"
                f"📌 <b>Turi:</b> {type_icon}\n"
                f"📍 <b>Joylashuv:</b> {loc_disp}\n"
                f"💰 <b>Narxi:</b> {price_disp}\n"
                f"👥 <b>Talab:</b> {cap} nafar sherik | Jami yashovchilar: {tot} kishi{room_line}\n"
                f"📊 <b>Holat:</b> {st_text}{rej_line}"
                f"{metro_line}{unis_line}\n\n"
                f"🆔 <b>ID:</b> #{lid}"
            )

            item_markup = types.InlineKeyboardMarkup()
            item_markup.row(
                types.InlineKeyboardButton("✏️ Tahrirlash", callback_data=f"my_edit_{lid}"),
                types.InlineKeyboardButton("🗑 O'chirish", callback_data=f"my_del_{lid}")
            )
            item_markup.row(
                types.InlineKeyboardButton("📱 Ilovada ko'rish", web_app=types.WebAppInfo(url=f"{MINI_APP_URL}/listings/{lid}"))
            )

            main_photo = l.get("main_photo")
            if main_photo:
                try:
                    bot.send_photo(chat_id, photo=main_photo, caption=card_text, reply_markup=item_markup)
                except Exception:
                    bot.send_message(chat_id, card_text, reply_markup=item_markup)
            else:
                bot.send_message(chat_id, card_text, reply_markup=item_markup)

        # Navigatsiya
        fin_markup = types.InlineKeyboardMarkup(row_width=2)
        fin_markup.add(
            types.InlineKeyboardButton("➕ Yangi e'lon", callback_data="btn_new_listing"),
            types.InlineKeyboardButton("🏠 Bosh menyu", callback_data="btn_back_to_menu")
        )
        bot.send_message(chat_id, "📌 Amallar:", reply_markup=fin_markup)

    except Exception as e:
        safe_delete_message(chat_id, wait_msg.message_id)
        bot.send_message(chat_id, f"❌ Xatolik yuz berdi: {e}", reply_markup=get_main_menu_keyboard())


# ==================== E'LONNI TAHRIRLASH VA O'CHIRISH ====================

@bot.callback_query_handler(func=lambda call: call.data.startswith("my_edit_"))
def handle_my_listing_edit_menu(call: types.CallbackQuery):
    bot.clear_step_handler_by_chat_id(call.message.chat.id)
    lid = int(call.data.replace("my_edit_", ""))

    markup = types.InlineKeyboardMarkup(row_width=1)
    markup.add(
        types.InlineKeyboardButton("💰 Narxni o'zgartirish", callback_data=f"medt_p_{lid}"),
        types.InlineKeyboardButton("🏷 Sarlavhani o'zgartirish", callback_data=f"medt_t_{lid}"),
        types.InlineKeyboardButton("📝 Tavsifni o'zgartirish", callback_data=f"medt_d_{lid}"),
        types.InlineKeyboardButton("👥 Sheriklar sonini o'zgartirish", callback_data=f"medt_c_{lid}"),
        types.InlineKeyboardButton("⬅️ E'lonlarimga qaytish", callback_data="btn_my_listings")
    )
    bot.send_message(
        call.message.chat.id,
        f"✏️ <b>#{lid} — E'lonni tahrirlash:</b>\n\nNimani o'zgartirmoqchisiz?",
        reply_markup=markup
    )


@bot.callback_query_handler(func=lambda call: call.data.startswith("medt_p_"))
def handle_edit_price_prompt(call: types.CallbackQuery):
    bot.clear_step_handler_by_chat_id(call.message.chat.id)
    lid = int(call.data.replace("medt_p_", ""))
    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton("⬅️ Orqaga", callback_data=f"my_edit_{lid}"))
    msg = bot.send_message(
        call.message.chat.id,
        f"💰 <b>#{lid} — Yangi narxni kiriting:</b>\n<i>(Masalan: 120 yoki 1500000)</i>",
        reply_markup=markup
    )
    bot.register_next_step_handler(msg, process_edit_price, lid)


def process_edit_price(message: types.Message, listing_id: int):
    text = (message.text or "").strip()
    digits = "".join(c for c in text if c.isdigit())
    if not digits:
        msg = bot.send_message(message.chat.id, "❌ Iltimos, narxni faqat raqamlarda kiriting:")
        bot.register_next_step_handler(msg, process_edit_price, listing_id)
        return

    new_price = int(digits)
    _patch_listing(message.chat.id, message.from_user, listing_id, {"price": new_price})


@bot.callback_query_handler(func=lambda call: call.data.startswith("medt_t_"))
def handle_edit_title_prompt(call: types.CallbackQuery):
    bot.clear_step_handler_by_chat_id(call.message.chat.id)
    lid = int(call.data.replace("medt_t_", ""))
    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton("⬅️ Orqaga", callback_data=f"my_edit_{lid}"))
    msg = bot.send_message(
        call.message.chat.id,
        f"🏷 <b>#{lid} — Yangi sarlavhani yozing:</b>\n<i>(Kamida 5 ta belgi)</i>",
        reply_markup=markup
    )
    bot.register_next_step_handler(msg, process_edit_title, lid)


def process_edit_title(message: types.Message, listing_id: int):
    title = (message.text or "").strip()
    if len(title) < 5:
        msg = bot.send_message(message.chat.id, "❌ Sarlavha juda qisqa. Kamida 5 ta belgi yozing:")
        bot.register_next_step_handler(msg, process_edit_title, listing_id)
        return

    _patch_listing(message.chat.id, message.from_user, listing_id, {"title": title})


@bot.callback_query_handler(func=lambda call: call.data.startswith("medt_d_"))
def handle_edit_desc_prompt(call: types.CallbackQuery):
    bot.clear_step_handler_by_chat_id(call.message.chat.id)
    lid = int(call.data.replace("medt_d_", ""))
    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton("⬅️ Orqaga", callback_data=f"my_edit_{lid}"))
    msg = bot.send_message(
        call.message.chat.id,
        f"📝 <b>#{lid} — Yangi tavsifni yozing:</b>\n<i>(Kamida 10 ta belgi)</i>",
        reply_markup=markup
    )
    bot.register_next_step_handler(msg, process_edit_desc, lid)


def process_edit_desc(message: types.Message, listing_id: int):
    desc = (message.text or "").strip()
    if len(desc) < 10:
        msg = bot.send_message(message.chat.id, "❌ Tavsif juda qisqa. Kamida 10 ta belgi yozing:")
        bot.register_next_step_handler(msg, process_edit_desc, listing_id)
        return

    _patch_listing(message.chat.id, message.from_user, listing_id, {"description": desc})


@bot.callback_query_handler(func=lambda call: call.data.startswith("medt_c_"))
def handle_edit_cap_menu(call: types.CallbackQuery):
    bot.clear_step_handler_by_chat_id(call.message.chat.id)
    lid = int(call.data.replace("medt_c_", ""))
    markup = types.InlineKeyboardMarkup(row_width=3)
    markup.add(
        types.InlineKeyboardButton("1 nafar", callback_data=f"mset_c_{lid}_1"),
        types.InlineKeyboardButton("2 nafar", callback_data=f"mset_c_{lid}_2"),
        types.InlineKeyboardButton("3 nafar", callback_data=f"mset_c_{lid}_3"),
        types.InlineKeyboardButton("4 nafar", callback_data=f"mset_c_{lid}_4"),
        types.InlineKeyboardButton("5+ nafar", callback_data=f"mset_c_{lid}_5"),
        types.InlineKeyboardButton("⬅️ Orqaga", callback_data=f"my_edit_{lid}")
    )
    bot.send_message(
        call.message.chat.id,
        f"👥 <b>#{lid} — Nechta sherik kerakligini tanlang:</b>",
        reply_markup=markup
    )


@bot.callback_query_handler(func=lambda call: call.data.startswith("mset_c_"))
def handle_set_cap(call: types.CallbackQuery):
    parts = call.data.split("_")
    lid = int(parts[2])
    cap = int(parts[3])
    _patch_listing(call.message.chat.id, call.from_user, lid, {"capacity": cap})


def _patch_listing(chat_id, user, listing_id, patch_data):
    try:
        _ensure_django()
        from rest_framework import exceptions as drf_exceptions
        from listings.serializers import ListingCreateUpdateSerializer
        from listings.services import get_user_listings_queryset
        from users.services import log_admin_action

        try:
            db_user = _get_or_create_bot_user(user)
        except PermissionError as auth_err:
            bot.send_message(chat_id, f"❌ Autentifikatsiya xatosi: {html.escape(str(auth_err))}")
            return

        listing = get_user_listings_queryset(db_user).filter(pk=listing_id).first()
        if not listing:
            bot.send_message(chat_id, "❌ E'lon topilmadi yoki sizga tegishli emas.")
            return

        req_ctx = _build_bot_request_context(db_user)
        serializer = ListingCreateUpdateSerializer(listing, data=patch_data, partial=True, context={"request": req_ctx})
        try:
            serializer.is_valid(raise_exception=True)
            updated = serializer.save()
        except drf_exceptions.ValidationError as val_err:
            bot.send_message(chat_id, f"❌ Tahrirlashda xato: {html.escape(_format_validation_error(val_err.detail))}")
            return

        log_admin_action(
            db_user,
            "BOT_UPDATE_LISTING",
            updated,
            f"Yangilangan maydonlar: {', '.join(patch_data.keys())}",
        )

        markup = types.InlineKeyboardMarkup()
        markup.add(types.InlineKeyboardButton("👤 Mening e'lonlarim", callback_data="btn_my_listings"))
        markup.add(types.InlineKeyboardButton("🏠 Bosh menyu", callback_data="btn_back_to_menu"))
        bot.send_message(
            chat_id,
            f"✅ <b>#{listing_id} raqamli e'lon muvaffaqiyatli tahrirlandi!</b>",
            reply_markup=markup
        )
    except Exception as e:
        bot.send_message(chat_id, f"❌ Xatolik: {e}")


@bot.callback_query_handler(func=lambda call: call.data.startswith("my_del_") and not call.data.startswith("my_del_confirm_"))
def handle_del_prompt(call: types.CallbackQuery):
    lid = int(call.data.replace("my_del_", ""))
    markup = types.InlineKeyboardMarkup(row_width=2)
    markup.add(
        types.InlineKeyboardButton("🗑 Ha, o'chirish", callback_data=f"my_del_confirm_{lid}"),
        types.InlineKeyboardButton("❌ Yo'q, bekor qilish", callback_data="btn_my_listings")
    )
    bot.send_message(
        call.message.chat.id,
        f"⚠️ <b>#{lid} raqamli e'lonni rostdan ham o'chirmoqchimisiz?</b>\n\nBu amalni ortga qaytarib bo'lmaydi.",
        reply_markup=markup
    )


@bot.callback_query_handler(func=lambda call: call.data.startswith("my_del_confirm_"))
def handle_del_confirm(call: types.CallbackQuery):
    lid = int(call.data.replace("my_del_confirm_", ""))
    chat_id = call.message.chat.id
    try:
        _ensure_django()
        from listings.services import get_user_listings_queryset, soft_delete_listing
        from users.services import log_admin_action

        try:
            db_user = _get_or_create_bot_user(call.from_user)
        except PermissionError as auth_err:
            bot.send_message(chat_id, f"❌ Autentifikatsiya xatosi: {html.escape(str(auth_err))}")
            return

        listing = get_user_listings_queryset(db_user).filter(pk=lid).first()
        if not listing:
            bot.send_message(chat_id, "❌ E'lon topilmadi yoki allaqachon o'chirilgan.")
            return

        soft_delete_listing(listing)
        log_admin_action(db_user, "BOT_DELETE_LISTING", listing, "Bot orqali soft-delete qilindi")

        markup = types.InlineKeyboardMarkup()
        markup.add(types.InlineKeyboardButton("👤 E'lonlarimga qaytish", callback_data="btn_my_listings"))
        bot.send_message(
            chat_id,
            f"🗑 <b>#{lid} raqamli e'lon muvaffaqiyatli o'chirildi!</b>",
            reply_markup=markup
        )
    except Exception as e:
        bot.send_message(chat_id, f"❌ Xatolik: {e}")


@bot.callback_query_handler(func=lambda call: call.data in ["cancel_action", "btn_back_to_menu"])
def handle_cancel(call: types.CallbackQuery):
    user_id = call.from_user.id
    bot.clear_step_handler_by_chat_id(call.message.chat.id)
    if user_id in user_drafts:
        del user_drafts[user_id]
    menu_markup = _get_menu_markup_for_user(call.from_user)
    try:
        bot.edit_message_text(
            chat_id=call.message.chat.id,
            message_id=call.message.message_id,
            text="📌 Asosiy menyu:",
            reply_markup=menu_markup
        )
    except Exception:
        bot.send_message(
            chat_id=call.message.chat.id,
            text="📌 Asosiy menyu:",
            reply_markup=menu_markup
        )


@bot.callback_query_handler(func=lambda call: call.data == "btn_help")
def handle_help_callback(call: types.CallbackQuery):
    text = (
        "ℹ️ <b>Sherik Bot bo'yicha ko'rsatmalar:</b>\n\n"
        "• <b>📱 Ilova</b> — Ilovani to'liq holda Telegram ichida ochadi.\n"
        "• <b>📋 E'lon joylash</b> — Saytga kirmasdan bot orqali e'lon joylaysiz.\n"
        "• <b>🔍 E'lonlar</b> — Barcha tasdiqlangan e'lonlarni ko'rish.\n\n"
        "Savol va takliflar bo'yicha: @sherik_support"
    )
    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton("⬅️ Bosh menyuga qaytish", callback_data="btn_back_to_menu"))
    bot.edit_message_text(chat_id=call.message.chat.id, message_id=call.message.message_id, text=text, reply_markup=markup)


# ==================== ADMIN BOSHQARUV PANELI ====================

def _require_bot_admin(update):
    """Foydalanuvchining admin huquqini tekshiradi; ruxsatsiz bo'lsa ogohlantiradi."""
    tg_user = getattr(update, "from_user", None)
    chat_id = _get_update_chat_id(update)
    if not tg_user or not is_allowed_user(tg_user):
        if hasattr(update, "id"):
            try:
                bot.answer_callback_query(update.id, "⛔ Kirish cheklangan!", show_alert=True)
            except Exception:
                pass
        elif chat_id:
            bot.send_message(chat_id, "⛔ <b>Kirish cheklangan!</b>")
        return None

    try:
        db_user = _get_or_create_bot_user(tg_user)
    except PermissionError as auth_err:
        if chat_id:
            bot.send_message(chat_id, f"⛔ {html.escape(str(auth_err))}")
        return None

    if not _is_bot_admin(tg_user, db_user=db_user):
        if hasattr(update, "id"):
            try:
                bot.answer_callback_query(update.id, "⛔ Bu bo'lim faqat administratorlar uchun.", show_alert=True)
            except Exception:
                pass
        if chat_id:
            bot.send_message(
                chat_id,
                "⛔ <b>Ruxsat yo'q!</b>\nBu bo'lim faqat administratorlar uchun.",
                reply_markup=get_main_menu_keyboard(is_admin=False),
            )
        return None
    return db_user


def _build_admin_nav_markup():
    markup = types.InlineKeyboardMarkup(row_width=2)
    markup.add(
        types.InlineKeyboardButton("⏳ Kutilayotganlar", callback_data="adm_pending_0"),
        types.InlineKeyboardButton("🛡 Admin panel", callback_data="btn_admin_panel"),
    )
    return markup


def _render_admin_panel(chat_id, message_id=None):
    _ensure_django()
    from users.admin_service import get_admin_platform_stats

    stats = get_admin_platform_stats()
    open_reports = stats["new_reports"] + stats["in_review_reports"]
    text = (
        "🛡️ <b>Admin Boshqaruv Paneli</b>\n\n"
        f"⏳ <b>Kutilayotgan e'lonlar:</b> {stats['pending_listings']} ta\n"
        f"✅ <b>Faol e'lonlar:</b> {stats['active_listings']} ta\n"
        f"🚩 <b>Ochiq shikoyatlar:</b> {open_reports} ta "
        f"(yangi: {stats['new_reports']}, ko'rib chiqilmoqda: {stats['in_review_reports']})\n"
        f"👥 <b>Foydalanuvchilar:</b> {stats['total_users']} ta "
        f"(tasdiqlangan: {stats['verified_users']}, bloklangan: {stats['blocked_users']})\n\n"
        "Kerakli bo'limni tanlang:"
    )

    markup = types.InlineKeyboardMarkup(row_width=1)
    markup.add(
        types.InlineKeyboardButton(
            f"⏳ Kutilayotgan e'lonlar ({stats['pending_listings']})",
            callback_data="adm_pending_0",
        ),
        types.InlineKeyboardButton(
            f"🚩 Shikoyatlar ({open_reports})",
            callback_data="adm_reports_0",
        ),
        types.InlineKeyboardButton("👥 Foydalanuvchilar boshqaruvi", callback_data="adm_users"),
        types.InlineKeyboardButton("📊 Batafsil statistika", callback_data="adm_stats"),
        types.InlineKeyboardButton("🏠 Bosh menyu", callback_data="btn_back_to_menu"),
    )

    if message_id:
        try:
            bot.edit_message_text(chat_id=chat_id, message_id=message_id, text=text, reply_markup=markup)
            return
        except Exception:
            pass
    bot.send_message(chat_id=chat_id, text=text, reply_markup=markup)


@bot.message_handler(commands=['admin'])
def handle_admin_command(message: types.Message):
    bot.clear_step_handler_by_chat_id(message.chat.id)
    if not _require_bot_admin(message):
        return
    _render_admin_panel(message.chat.id)


@bot.callback_query_handler(func=lambda call: call.data == "btn_admin_panel")
def handle_admin_panel_callback(call: types.CallbackQuery):
    bot.clear_step_handler_by_chat_id(call.message.chat.id)
    if not _require_bot_admin(call):
        return
    _render_admin_panel(call.message.chat.id, message_id=call.message.message_id)


@bot.callback_query_handler(func=lambda call: call.data == "adm_stats")
def handle_admin_stats_callback(call: types.CallbackQuery):
    bot.clear_step_handler_by_chat_id(call.message.chat.id)
    if not _require_bot_admin(call):
        return
    _ensure_django()
    from users.admin_service import get_admin_platform_stats

    s = get_admin_platform_stats()
    default_city = "Noma'lum"
    cities_lines = [
        f"• {html.escape(c['city__name'] or default_city)}: <b>{c['count']}</b> ta"
        for c in (s.get("listings_by_city") or [])[:5]
    ]
    cities_block = "\n".join(cities_lines) if cities_lines else "<i>Ma'lumot yo'q</i>"

    text = (
        "📊 <b>Platforma statistikasi</b>\n\n"
        f"👥 Jami foydalanuvchilar: <b>{s['total_users']}</b>\n"
        f"⭐ Tasdiqlangan (verified): <b>{s['verified_users']}</b>\n"
        f"🚫 Bloklangan: <b>{s['blocked_users']}</b>\n\n"
        f"✅ Faol e'lonlar: <b>{s['active_listings']}</b>\n"
        f"⏳ Kutilayotgan: <b>{s['pending_listings']}</b>\n"
        f"❌ Rad etilgan: <b>{s['rejected_listings']}</b>\n"
        f"🗑 O'chirilgan: <b>{s['deleted_listings']}</b>\n\n"
        f"🚩 Yangi shikoyatlar: <b>{s['new_reports']}</b> | Ko'rilmoqda: <b>{s['in_review_reports']}</b>\n"
        f"📈 Oxirgi 7 kun: +{s['last_7_days_users']} foydalanuvchi, +{s['last_7_days_listings']} e'lon\n\n"
        f"🏙 <b>Shaharlar bo'yicha:</b>\n{cities_block}"
    )
    markup = types.InlineKeyboardMarkup(row_width=2)
    markup.add(
        types.InlineKeyboardButton("🔄 Yangilash", callback_data="adm_stats"),
        types.InlineKeyboardButton("🛡 Admin panel", callback_data="btn_admin_panel"),
    )
    try:
        bot.edit_message_text(chat_id=call.message.chat.id, message_id=call.message.message_id, text=text, reply_markup=markup)
    except Exception:
        bot.send_message(call.message.chat.id, text, reply_markup=markup)


@bot.callback_query_handler(func=lambda call: call.data.startswith("adm_pending_"))
def handle_admin_pending_listings(call: types.CallbackQuery):
    chat_id = call.message.chat.id
    bot.clear_step_handler_by_chat_id(chat_id)
    if not _require_bot_admin(call):
        return

    try:
        offset = max(0, int(call.data.replace("adm_pending_", "")))
    except ValueError:
        offset = 0

    _ensure_django()
    from listings.models import Listing

    qs = (
        Listing.objects.filter(
            deleted_at__isnull=True,
            moderation_status=Listing.ModerationStatus.PENDING,
        )
        .select_related("city", "district", "author")
        .order_by("-created_at")
    )
    total = qs.count()
    items = list(qs[offset:offset + 5])

    if total == 0:
        markup = types.InlineKeyboardMarkup()
        markup.add(types.InlineKeyboardButton("🛡 Admin panel", callback_data="btn_admin_panel"))
        bot.send_message(chat_id, "✅ <b>Kutilayotgan e'lonlar hozircha yo'q!</b>", reply_markup=markup)
        return

    if not items:
        markup = types.InlineKeyboardMarkup()
        markup.add(
            types.InlineKeyboardButton("⬅️ Boshiga qaytish", callback_data="adm_pending_0"),
            types.InlineKeyboardButton("🛡 Admin panel", callback_data="btn_admin_panel"),
        )
        bot.send_message(chat_id, "📭 Boshqa kutilayotgan e'lonlar qolmadi.", reply_markup=markup)
        return

    bot.send_message(
        chat_id,
        f"⏳ <b>Kutilayotgan e'lonlar:</b> jami {total} ta ({offset + 1}-{offset + len(items)} ko'rsatilmoqda):",
    )

    for listing in items:
        author = listing.author
        author_name = html.escape(f"{author.first_name} {author.last_name or ''}".strip() or author.email)
        author_phone = html.escape(author.phone_number or "Kiritilmagan")
        author_tg = f" ({html.escape(author.telegram_username)})" if author.telegram_username else ""
        verified_badge = " ⭐" if author.is_verified else ""
        city_name = html.escape(listing.city.name if listing.city else "Noma'lum")
        dist_name = f", {html.escape(listing.district.name)}" if listing.district else ""
        price_disp = html.escape(format_price_display(listing.price, listing.currency))
        type_disp = "🏠 Xonam bor" if listing.listing_type == "have_room" else "🔍 Xona kerak"

        card = (
            f"🆔 <b>E'lon #{listing.id}</b> — <b>{html.escape(listing.title)}</b>\n"
            f"📌 {type_disp} | 💰 <b>{price_disp}</b>\n"
            f"📍 {city_name}{dist_name}\n"
            f"👤 <b>Muallif:</b> {author_name}{verified_badge}{author_tg}\n"
            f"📞 <b>Tel:</b> {author_phone}\n"
            f"📝 {html.escape((listing.description or '')[:220])}"
        )
        markup = types.InlineKeyboardMarkup(row_width=2)
        markup.add(
            types.InlineKeyboardButton("✅ Tasdiqlash", callback_data=f"adm_app_{listing.id}"),
            types.InlineKeyboardButton("❌ Rad etish", callback_data=f"adm_rej_{listing.id}"),
        )
        extra_btns = [types.InlineKeyboardButton("🗑 O'chirish", callback_data=f"adm_del_{listing.id}")]
        if not author.is_verified:
            extra_btns.append(types.InlineKeyboardButton("⭐ Muallifga ishonch", callback_data=f"adm_u_ver_{author.id}"))
        markup.add(*extra_btns)
        bot.send_message(chat_id, card, reply_markup=markup)

    nav = types.InlineKeyboardMarkup(row_width=2)
    nav_btns = []
    if offset > 0:
        nav_btns.append(types.InlineKeyboardButton("⬅️ Oldingi", callback_data=f"adm_pending_{max(0, offset - 5)}"))
    if offset + len(items) < total:
        nav_btns.append(types.InlineKeyboardButton("➡️ Keyingi", callback_data=f"adm_pending_{offset + 5}"))
    if nav_btns:
        nav.add(*nav_btns)
    nav.add(types.InlineKeyboardButton("🛡 Admin panel", callback_data="btn_admin_panel"))
    bot.send_message(chat_id, "📌 Navigatsiya:", reply_markup=nav)


@bot.callback_query_handler(func=lambda call: call.data.startswith("adm_app_"))
def handle_admin_approve_listing(call: types.CallbackQuery):
    chat_id = call.message.chat.id
    db_admin = _require_bot_admin(call)
    if not db_admin:
        return

    try:
        lid = int(call.data.replace("adm_app_", ""))
    except ValueError:
        return

    _ensure_django()
    from users.admin_service import approve_listing_as_admin

    listing, err = approve_listing_as_admin(db_admin, lid)
    if err:
        bot.send_message(chat_id, f"❌ {html.escape(err[0])}", reply_markup=_build_admin_nav_markup())
        return

    bot.send_message(
        chat_id,
        f"✅ <b>#{listing.id} raqamli e'lon tasdiqlandi!</b>\n"
        f"Sarlavha: <b>{html.escape(listing.title)}</b>\n"
        f"Muallifga Telegram xabari yuborildi (agar Telegram hisobi ulangan bo'lsa).",
        reply_markup=_build_admin_nav_markup(),
    )


@bot.callback_query_handler(func=lambda call: call.data.startswith("adm_rej_"))
def handle_admin_reject_prompt(call: types.CallbackQuery):
    chat_id = call.message.chat.id
    if not _require_bot_admin(call):
        return

    try:
        lid = int(call.data.replace("adm_rej_", ""))
    except ValueError:
        return

    markup = types.ReplyKeyboardMarkup(resize_keyboard=True, one_time_keyboard=True)
    markup.add(types.KeyboardButton("⏭️ Sababsiz rad etish"))
    markup.add(types.KeyboardButton("❌ Bekor qilish"))

    msg = bot.send_message(
        chat_id,
        f"❌ <b>#{lid} raqamli e'lonni rad etish sababini yozing:</b>\n"
        "<i>(yoki «⏭️ Sababsiz rad etish» tugmasini bosing)</i>",
        reply_markup=markup,
    )
    bot.register_next_step_handler(msg, process_admin_reject_reason, lid)


def process_admin_reject_reason(message: types.Message, listing_id: int):
    chat_id = message.chat.id
    db_admin = _require_bot_admin(message)
    if not db_admin:
        return

    text = (message.text or "").strip()
    if text in ["❌ Bekor qilish", "/cancel"]:
        bot.send_message(chat_id, "Bekor qilindi.", reply_markup=types.ReplyKeyboardRemove())
        _render_admin_panel(chat_id)
        return
    if text.startswith('/admin'):
        bot.send_message(chat_id, "Admin panel:", reply_markup=types.ReplyKeyboardRemove())
        _render_admin_panel(chat_id)
        return
    if text.startswith('/start'):
        bot.send_message(chat_id, "Asosiy menyu:", reply_markup=types.ReplyKeyboardRemove())
        handle_start(message)
        return

    reason = "" if text == "⏭️ Sababsiz rad etish" else text
    _ensure_django()
    from users.admin_service import reject_listing_as_admin

    listing, err = reject_listing_as_admin(db_admin, listing_id, reason=reason)
    if err:
        bot.send_message(chat_id, f"❌ {html.escape(err[0])}", reply_markup=types.ReplyKeyboardRemove())
        _render_admin_panel(chat_id)
        return

    reason_disp = html.escape(reason) if reason else "Ko'rsatilmagan"
    bot.send_message(
        chat_id,
        f"❌ <b>#{listing.id} raqamli e'lon rad etildi.</b>\nSabab: <i>{reason_disp}</i>",
        reply_markup=types.ReplyKeyboardRemove(),
    )
    bot.send_message(chat_id, "📌 Admin amallari:", reply_markup=_build_admin_nav_markup())


@bot.callback_query_handler(func=lambda call: call.data.startswith("adm_del_ok_"))
def handle_admin_delete_execute(call: types.CallbackQuery):
    chat_id = call.message.chat.id
    db_admin = _require_bot_admin(call)
    if not db_admin:
        return

    try:
        lid = int(call.data.replace("adm_del_ok_", ""))
    except ValueError:
        return

    _ensure_django()
    from users.admin_service import delete_listing_as_admin

    listing, err = delete_listing_as_admin(db_admin, lid)
    if err:
        bot.send_message(chat_id, f"❌ {html.escape(err[0])}", reply_markup=_build_admin_nav_markup())
        return

    bot.send_message(
        chat_id,
        f"🗑 <b>#{listing.id} raqamli e'lon o'chirildi (soft-delete).</b>",
        reply_markup=_build_admin_nav_markup(),
    )


@bot.callback_query_handler(func=lambda call: call.data.startswith("adm_del_") and not call.data.startswith("adm_del_ok_"))
def handle_admin_delete_confirm_prompt(call: types.CallbackQuery):
    chat_id = call.message.chat.id
    if not _require_bot_admin(call):
        return

    try:
        lid = int(call.data.replace("adm_del_", ""))
    except ValueError:
        return

    markup = types.InlineKeyboardMarkup(row_width=2)
    markup.add(
        types.InlineKeyboardButton("✅ Ha, o'chirish", callback_data=f"adm_del_ok_{lid}"),
        types.InlineKeyboardButton("❌ Bekor qilish", callback_data="btn_admin_panel"),
    )
    bot.send_message(
        chat_id,
        f"🗑 <b>#{lid} raqamli e'lonni rostdan ham o'chirmoqchimisiz?</b>",
        reply_markup=markup,
    )


@bot.callback_query_handler(func=lambda call: call.data.startswith("adm_reports_"))
def handle_admin_reports(call: types.CallbackQuery):
    chat_id = call.message.chat.id
    bot.clear_step_handler_by_chat_id(chat_id)
    if not _require_bot_admin(call):
        return

    try:
        offset = max(0, int(call.data.replace("adm_reports_", "")))
    except ValueError:
        offset = 0

    _ensure_django()
    from reports.models import Report

    qs = (
        Report.objects.filter(status__in=[Report.Status.NEW, Report.Status.IN_REVIEW])
        .select_related("reporter", "reported_listing", "reported_user")
        .order_by("-created_at")
    )
    total = qs.count()
    items = list(qs[offset:offset + 5])

    if total == 0:
        markup = types.InlineKeyboardMarkup()
        markup.add(types.InlineKeyboardButton("🛡 Admin panel", callback_data="btn_admin_panel"))
        bot.send_message(chat_id, "✅ <b>Yangi yoki ko'rib chiqilayotgan shikoyatlar yo'q!</b>", reply_markup=markup)
        return

    bot.send_message(
        chat_id,
        f"🚩 <b>Ochiq shikoyatlar:</b> jami {total} ta ({offset + 1}-{offset + len(items)}):",
    )

    for rep in items:
        reporter_name = html.escape(rep.reporter.full_name if rep.reporter else "Anonim")
        if rep.reported_listing:
            target_line = f"🏠 E'lon #{rep.reported_listing_id}: {html.escape(rep.reported_listing.title)}"
        elif rep.reported_user:
            target_line = f"👤 Foydalanuvchi #{rep.reported_user_id}: {html.escape(rep.reported_user.full_name)}"
        else:
            target_line = "Noma'lum obyekt"

        text = (
            f"🚩 <b>Shikoyat #{rep.id}</b> [{html.escape(rep.get_status_display())}]\n"
            f"🎯 <b>Maqsad:</b> {target_line}\n"
            f"🗣 <b>Yuboruvchi:</b> {reporter_name}\n"
            f"📝 <b>Sabab:</b> {html.escape((rep.reason or '')[:250])}"
        )
        markup = types.InlineKeyboardMarkup(row_width=2)
        status_btns = []
        if rep.status == Report.Status.NEW:
            status_btns.append(types.InlineKeyboardButton("🔍 Ko'rish", callback_data=f"adm_rep_st_{rep.id}_in_review"))
        status_btns.append(types.InlineKeyboardButton("✅ Hal qilindi", callback_data=f"adm_rep_st_{rep.id}_resolved"))
        status_btns.append(types.InlineKeyboardButton("🚫 Asossiz", callback_data=f"adm_rep_st_{rep.id}_dismissed"))
        markup.add(*status_btns)

        extra_btns = []
        if rep.reported_listing_id and rep.reported_listing and rep.reported_listing.deleted_at is None:
            extra_btns.append(types.InlineKeyboardButton("🗑 E'lonni o'chirish", callback_data=f"adm_del_{rep.reported_listing_id}"))
        if rep.reported_user_id and rep.reported_user and rep.reported_user.is_active and not rep.reported_user.is_superuser:
            extra_btns.append(types.InlineKeyboardButton("🚫 Userni bloklash", callback_data=f"adm_u_blk_{rep.reported_user_id}"))
        if extra_btns:
            markup.add(*extra_btns)

        bot.send_message(chat_id, text, reply_markup=markup)

    nav = types.InlineKeyboardMarkup(row_width=2)
    nav_btns = []
    if offset > 0:
        nav_btns.append(types.InlineKeyboardButton("⬅️ Oldingi", callback_data=f"adm_reports_{max(0, offset - 5)}"))
    if offset + len(items) < total:
        nav_btns.append(types.InlineKeyboardButton("➡️ Keyingi", callback_data=f"adm_reports_{offset + 5}"))
    if nav_btns:
        nav.add(*nav_btns)
    nav.add(types.InlineKeyboardButton("🛡 Admin panel", callback_data="btn_admin_panel"))
    bot.send_message(chat_id, "📌 Shikoyatlar navigatsiyasi:", reply_markup=nav)


@bot.callback_query_handler(func=lambda call: call.data.startswith("adm_rep_st_"))
def handle_admin_report_status(call: types.CallbackQuery):
    chat_id = call.message.chat.id
    db_admin = _require_bot_admin(call)
    if not db_admin:
        return

    rest = call.data.replace("adm_rep_st_", "", 1)
    parts = rest.split("_", 1)
    if len(parts) != 2:
        return
    try:
        rid = int(parts[0])
    except ValueError:
        return
    new_status = parts[1]

    _ensure_django()
    from users.admin_service import update_report_status_as_admin

    report, err = update_report_status_as_admin(db_admin, rid, new_status=new_status)
    if err:
        bot.send_message(chat_id, f"❌ {html.escape(err[0])}", reply_markup=_build_admin_nav_markup())
        return

    markup = types.InlineKeyboardMarkup(row_width=2)
    markup.add(
        types.InlineKeyboardButton("🚩 Shikoyatlar", callback_data="adm_reports_0"),
        types.InlineKeyboardButton("🛡 Admin panel", callback_data="btn_admin_panel"),
    )
    bot.send_message(
        chat_id,
        f"✅ <b>Shikoyat #{report.id} holati yangilandi:</b> {html.escape(report.get_status_display())}",
        reply_markup=markup,
    )


def _send_admin_users_list(chat_id, users_list, heading: str):
    if not users_list:
        markup = types.InlineKeyboardMarkup()
        markup.add(types.InlineKeyboardButton("👥 Foydalanuvchilar", callback_data="adm_users"))
        bot.send_message(chat_id, f"📭 <b>{html.escape(heading)}</b> — topilmadi.", reply_markup=markup)
        return

    bot.send_message(chat_id, f"👥 <b>{html.escape(heading)} ({len(users_list)} ta):</b>")
    for u in users_list:
        full_name = html.escape(u.full_name)
        phone = html.escape(u.phone_number or "Kiritilmagan")
        tg_un = html.escape(u.telegram_username or "-")
        ver_text = "✅ Tasdiqlangan (ishonch belgisi)" if u.is_verified else "⏳ Oddiy foydalanuvchi"
        act_text = "🟢 Faol" if u.is_active else "🚫 Bloklangan"
        staff_badge = " | 🛡️ Staff" if (u.is_staff or u.is_superuser) else ""

        card = (
            f"🆔 <b>#{u.id}</b> — <b>{full_name}</b>{staff_badge}\n"
            f"📧 {html.escape(u.email)}\n"
            f"📞 {phone} | TG: {tg_un}\n"
            f"📊 {ver_text} • {act_text}"
        )
        markup = types.InlineKeyboardMarkup(row_width=2)
        ver_btn = types.InlineKeyboardButton(
            "❎ Ishonchni olish" if u.is_verified else "⭐ Ishonch berish",
            callback_data=f"adm_u_ver_{u.id}",
        )
        btns = [ver_btn]
        if not u.is_superuser:
            btns.append(
                types.InlineKeyboardButton(
                    "🔓 Blokdan chiqarish" if not u.is_active else "🚫 Bloklash",
                    callback_data=f"adm_u_blk_{u.id}",
                )
            )
        markup.add(*btns)
        bot.send_message(chat_id, card, reply_markup=markup)

    footer = types.InlineKeyboardMarkup(row_width=2)
    footer.add(
        types.InlineKeyboardButton("👥 Foydalanuvchilar", callback_data="adm_users"),
        types.InlineKeyboardButton("🛡 Admin panel", callback_data="btn_admin_panel"),
    )
    bot.send_message(chat_id, "📌 Foydalanuvchilar bo'limi:", reply_markup=footer)


@bot.callback_query_handler(func=lambda call: call.data == "adm_users")
def handle_admin_users_menu(call: types.CallbackQuery):
    chat_id = call.message.chat.id
    bot.clear_step_handler_by_chat_id(chat_id)
    if not _require_bot_admin(call):
        return

    markup = types.InlineKeyboardMarkup(row_width=1)
    markup.add(
        types.InlineKeyboardButton("🔎 Qidirish (ism / @username / tel / ID)", callback_data="adm_u_find"),
        types.InlineKeyboardButton("🆕 Oxirgi 5 foydalanuvchi", callback_data="adm_u_recent"),
        types.InlineKeyboardButton("⏳ Ishonch belgisi yo'q foydalanuvchilar", callback_data="adm_u_unverified"),
        types.InlineKeyboardButton("🛡 Admin panel", callback_data="btn_admin_panel"),
    )
    bot.send_message(chat_id, "👥 <b>Foydalanuvchilar boshqaruvi:</b>", reply_markup=markup)


@bot.callback_query_handler(func=lambda call: call.data == "adm_u_recent")
def handle_admin_recent_users(call: types.CallbackQuery):
    chat_id = call.message.chat.id
    if not _require_bot_admin(call):
        return
    _ensure_django()
    from users.models import User

    users_list = list(User.objects.order_by("-date_joined")[:5])
    _send_admin_users_list(chat_id, users_list, "Oxirgi ro'yxatdan o'tganlar")


@bot.callback_query_handler(func=lambda call: call.data == "adm_u_unverified")
def handle_admin_unverified_users(call: types.CallbackQuery):
    chat_id = call.message.chat.id
    if not _require_bot_admin(call):
        return
    _ensure_django()
    from users.models import User

    users_list = list(User.objects.filter(is_verified=False, is_active=True).order_by("-date_joined")[:5])
    _send_admin_users_list(chat_id, users_list, "Tasdiqlanmagan foydalanuvchilar")


@bot.callback_query_handler(func=lambda call: call.data == "adm_u_find")
def handle_admin_user_search_prompt(call: types.CallbackQuery):
    chat_id = call.message.chat.id
    if not _require_bot_admin(call):
        return

    markup = types.ReplyKeyboardMarkup(resize_keyboard=True, one_time_keyboard=True)
    markup.add(types.KeyboardButton("❌ Bekor qilish"))
    msg = bot.send_message(
        chat_id,
        "🔎 Foydalanuvchini topish uchun ism, email, @username, telefon raqam yoki ID kiriting:",
        reply_markup=markup,
    )
    bot.register_next_step_handler(msg, process_admin_user_search)


def process_admin_user_search(message: types.Message):
    chat_id = message.chat.id
    if not _require_bot_admin(message):
        return

    query = (message.text or "").strip()
    if query in ["❌ Bekor qilish", "/cancel", "/admin"]:
        bot.send_message(chat_id, "Admin panel:", reply_markup=types.ReplyKeyboardRemove())
        _render_admin_panel(chat_id)
        return
    if not query:
        bot.send_message(chat_id, "❌ Qidiruv so'rovi bo'sh.", reply_markup=types.ReplyKeyboardRemove())
        _render_admin_panel(chat_id)
        return

    _ensure_django()
    from django.db.models import Q
    from users.models import User

    q_filter = (
        Q(first_name__icontains=query)
        | Q(last_name__icontains=query)
        | Q(email__icontains=query)
        | Q(phone_number__icontains=query)
        | Q(telegram_username__icontains=query)
    )
    if query.isdigit():
        q_filter |= Q(id=int(query))

    users_list = list(User.objects.filter(q_filter).order_by("-date_joined")[:5])
    bot.send_message(chat_id, f"🔎 Qidiruv natijasi: «{html.escape(query)}»", reply_markup=types.ReplyKeyboardRemove())
    _send_admin_users_list(chat_id, users_list, f"«{query}» bo'yicha natijalar")


@bot.callback_query_handler(func=lambda call: call.data.startswith("adm_u_ver_"))
def handle_admin_user_verify(call: types.CallbackQuery):
    chat_id = call.message.chat.id
    db_admin = _require_bot_admin(call)
    if not db_admin:
        return

    try:
        uid = int(call.data.replace("adm_u_ver_", ""))
    except ValueError:
        return

    _ensure_django()
    from users.admin_service import toggle_user_verify_as_admin

    target_user, err = toggle_user_verify_as_admin(db_admin, uid)
    if err:
        bot.send_message(chat_id, f"❌ {html.escape(err[0])}", reply_markup=_build_admin_nav_markup())
        return

    status_msg = "⭐ Ishonch belgisi BERILDI (verified)" if target_user.is_verified else "❎ Ishonch belgisi OLINDI"
    bot.send_message(
        chat_id,
        f"✅ <b>{html.escape(target_user.full_name)}</b> (#{target_user.id}): {status_msg}.",
        reply_markup=_build_admin_nav_markup(),
    )


@bot.callback_query_handler(func=lambda call: call.data.startswith("adm_u_blk_"))
def handle_admin_user_block(call: types.CallbackQuery):
    chat_id = call.message.chat.id
    db_admin = _require_bot_admin(call)
    if not db_admin:
        return

    try:
        uid = int(call.data.replace("adm_u_blk_", ""))
    except ValueError:
        return

    _ensure_django()
    from users.admin_service import toggle_user_block_as_admin

    target_user, err = toggle_user_block_as_admin(db_admin, uid)
    if err:
        bot.send_message(chat_id, f"❌ {html.escape(err[0])}", reply_markup=_build_admin_nav_markup())
        return

    status_msg = "🟢 BLOKDAN CHIQARILDI" if target_user.is_active else "🚫 BLOKLANDI"
    bot.send_message(
        chat_id,
        f"✅ <b>{html.escape(target_user.full_name)}</b> (#{target_user.id}): {status_msg}.",
        reply_markup=_build_admin_nav_markup(),
    )


@bot.message_handler(func=lambda message: True, content_types=['text', 'photo', 'video', 'document', 'audio', 'voice', 'location', 'contact', 'sticker'])
def handle_fallback_message(message: types.Message):
    """Faol qadamdan tashqari oddiy xabarlar uchun asosiy menyuni ko'rsatish."""
    if not is_allowed_user(message.from_user):
        bot.send_message(
            chat_id=message.chat.id,
            text="⛔ <b>Kirish cheklangan!</b>\n\nKechirasiz, bot hozirda yopiq test rejimida.",
            reply_markup=types.ReplyKeyboardRemove()
        )
        return

    bot.send_message(
        chat_id=message.chat.id,
        text="📌 Bo'limni tanlash uchun pastdagi tugmalardan foydalaning yoki /new buyrug'i orqali e'lon joylang:",
        reply_markup=_get_menu_markup_for_user(message.from_user)
    )


if __name__ == "__main__":
    threading.Thread(target=_keep_alive_loop, daemon=True).start()
    print("🤖 @SheriktopishBot ishga tushmoqda...")
    try:
        bot.delete_webhook(drop_pending_updates=True)
    except Exception as _e:
        print(f"Webhook tozalashda ogohlantirish: {_e}")
    bot.infinity_polling(skip_pending=True)

