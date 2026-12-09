"""
Telegram Webhook Tests

Webhook rate limiting va secret token validatsiyasi testlari.
"""

import io
import json
import os
import re
import tempfile
import time
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch
from PIL import Image
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.urls import reverse
from rest_framework.test import APIClient
import telebot

from listings.models import Listing, ListingPhoto
from reports.models import Report
from users.models import User, City, District, AdminActionLog, AdminAction


class TelegramWebhookSecretTokenTests(TestCase):
    """Telegram webhook secret token validatsiyasi testlari."""
    
    def setUp(self):
        self.client = APIClient()
        self.webhook_url = reverse('telegram-webhook')
        self.valid_secret = os.environ.get('TELEGRAM_WEBHOOK_SECRET', 'sherik_secure_bot_token_2026_webhook')
    
    def test_reject_webhook_without_secret_token(self):
        """Secret token'siz webhook so'rovini rad etish."""
        # To'g'ri Telegram update JSON'i, lekin secret token'siz
        update_data = {
            'update_id': 123456789,
            'message': {
                'message_id': 1,
                'date': int(time.time()),
                'chat': {'id': 441, 'type': 'private'},
                'from': {'id': 441, 'is_bot': False, 'first_name': 'Test'},
                'text': '/start',
            }
        }
        
        res = self.client.post(
            self.webhook_url,
            data=json.dumps(update_data),
            content_type='application/json',
            HTTP_X_TELEGRAM_BOT_API_SECRET_TOKEN=''
        )
        
        # 403 Forbidden qaytarish kerak
        self.assertEqual(res.status_code, 403)
    
    def test_reject_webhook_with_invalid_secret_token(self):
        """Noto'g'ri secret token bilan webhook so'rovini rad etish."""
        update_data = {
            'update_id': 123456789,
            'message': {
                'message_id': 1,
                'date': int(time.time()),
                'chat': {'id': 441, 'type': 'private'},
                'from': {'id': 441, 'is_bot': False, 'first_name': 'Test'},
                'text': '/start',
            }
        }
        
        res = self.client.post(
            self.webhook_url,
            data=json.dumps(update_data),
            content_type='application/json',
            HTTP_X_TELEGRAM_BOT_API_SECRET_TOKEN='wrong_secret_token'
        )
        
        # 403 Forbidden qaytarish kerak
        self.assertEqual(res.status_code, 403)
    
    def test_accept_webhook_with_valid_secret_token(self):
        """To'g'ri secret token bilan webhook so'rovini qabul qilish."""
        update_data = {
            'update_id': 123456789,
            'message': {
                'message_id': 1,
                'date': int(time.time()),
                'chat': {'id': 441, 'type': 'private'},
                'from': {'id': 441, 'is_bot': False, 'first_name': 'Test'},
                'text': '/start',
            }
        }
        
        with patch('telegram_bot.views.bot.process_new_updates'):
            res = self.client.post(
                self.webhook_url,
                data=json.dumps(update_data),
                content_type='application/json',
                HTTP_X_TELEGRAM_BOT_API_SECRET_TOKEN=self.valid_secret
            )
        
        # 200 OK qaytarish kerak (xatoga qaytmasin)
        self.assertEqual(res.status_code, 200)


class TelegramWebhookRateLimitTests(TestCase):
    """Telegram webhook rate limiting testlari."""
    
    def setUp(self):
        from telegram_bot import views as tg_views
        cache.clear()
        tg_views._SEEN_UPDATES_FALLBACK.clear()
        self.client = APIClient()
        self.webhook_url = reverse('telegram-webhook')
        self.valid_secret = os.environ.get('TELEGRAM_WEBHOOK_SECRET', 'sherik_secure_bot_token_2026_webhook')
    
    @override_settings(CACHES={
        'default': {
            'BACKEND': 'django.core.cache.backends.locmem.LocMemCache',
            'LOCATION': 'unique-test-cache',
        }
    })
    def test_webhook_rate_limit_exceeded(self):
        """Rate limit o'tganida 429 qaytarish."""
        # Rate limit o'tkazish uchun 61 ta so'rov yuboramiz (limit 60/daqiqa)
        update_data = {
            'update_id': 123456789,
            'message': {
                'message_id': 1,
                'date': int(time.time()),
                'chat': {'id': 441, 'type': 'private'},
                'from': {'id': 441, 'is_bot': False, 'first_name': 'Test'},
                'text': '/start',
            }
        }
        
        with patch('telegram_bot.views.bot.process_new_updates'):
            # Avval 60 ta so'rovni yuborish (ruxsat beriladi)
            for i in range(60):
                res = self.client.post(
                    self.webhook_url,
                    data=json.dumps(update_data),
                    content_type='application/json',
                    HTTP_X_TELEGRAM_BOT_API_SECRET_TOKEN=self.valid_secret
                )
                # 200 OK bo'lishi kerak
                self.assertEqual(res.status_code, 200, f"Request {i+1} qilmadi")
            
            # 61-chi so'rov rad etilishi kerak (429 Too Many Requests)
            res_throttled = self.client.post(
                self.webhook_url,
                data=json.dumps(update_data),
                content_type='application/json',
                HTTP_X_TELEGRAM_BOT_API_SECRET_TOKEN=self.valid_secret
            )
        
        self.assertEqual(res_throttled.status_code, 429)
        # Xatoning matnida "rate" bo'lishi kerak
        self.assertIn('rate', str(res_throttled.content).lower())


class TelegramWebhookDeduplicationTests(TestCase):
    """Webhook takroriy update_id va DB ulanishlarini yopish testlari."""

    def setUp(self):
        from telegram_bot import views as tg_views
        cache.clear()
        tg_views._SEEN_UPDATES_FALLBACK.clear()
        self.client = APIClient()
        self.webhook_url = reverse('telegram-webhook')
        self.valid_secret = os.environ.get('TELEGRAM_WEBHOOK_SECRET', 'sherik_secure_bot_token_2026_webhook')

    def test_duplicate_update_id_skipped_and_close_old_connections_called(self):
        update_data = {
            'update_id': 987654321,
            'message': {
                'message_id': 10,
                'date': int(time.time()),
                'chat': {'id': 7001, 'type': 'private'},
                'from': {'id': 7001, 'is_bot': False, 'first_name': 'Ali'},
                'text': '/start',
            }
        }
        with patch('telegram_bot.views.bot.process_new_updates') as mock_process, \
             patch('telegram_bot.views._close_connections_if_safe') as mock_close:
            res1 = self.client.post(
                self.webhook_url,
                data=json.dumps(update_data),
                content_type='application/json',
                HTTP_X_TELEGRAM_BOT_API_SECRET_TOKEN=self.valid_secret,
            )
            res2 = self.client.post(
                self.webhook_url,
                data=json.dumps(update_data),
                content_type='application/json',
                HTTP_X_TELEGRAM_BOT_API_SECRET_TOKEN=self.valid_secret,
            )

        self.assertEqual(res1.status_code, 200)
        self.assertEqual(res2.status_code, 200)
        self.assertEqual(mock_process.call_count, 1)
        self.assertEqual(mock_close.call_count, 2)

    def test_close_connections_helper_runs_only_outside_atomic_block(self):
        from telegram_bot import views as tg_views

        with patch('telegram_bot.views.connections.all', return_value=[SimpleNamespace(in_atomic_block=False)]), \
             patch('telegram_bot.views.close_old_connections') as mock_close:
            tg_views._close_connections_if_safe()
        self.assertEqual(mock_close.call_count, 1)

        with patch('telegram_bot.views.connections.all', return_value=[SimpleNamespace(in_atomic_block=True)]), \
             patch('telegram_bot.views.close_old_connections') as mock_close_atomic:
            tg_views._close_connections_if_safe()
        self.assertEqual(mock_close_atomic.call_count, 0)

    def test_distinct_update_ids_are_both_processed(self):
        with patch('telegram_bot.views.bot.process_new_updates') as mock_process:
            for uid in (987654322, 987654323):
                payload = {
                    'update_id': uid,
                    'message': {
                        'message_id': uid,
                        'date': int(time.time()),
                        'chat': {'id': 7002, 'type': 'private'},
                        'from': {'id': 7002, 'is_bot': False, 'first_name': 'Vali'},
                        'text': '/help',
                    }
                }
                res = self.client.post(
                    self.webhook_url,
                    data=json.dumps(payload),
                    content_type='application/json',
                    HTTP_X_TELEGRAM_BOT_API_SECRET_TOKEN=self.valid_secret,
                )
                self.assertEqual(res.status_code, 200)
        self.assertEqual(mock_process.call_count, 2)

    def test_unavailable_cache_with_ignore_exceptions_falls_back_and_processes_start(self):
        """Redis ishlamay cache.add False va cache.get None qaytarsa ham /start bajariladi va dublikat o'tkaziladi."""
        from telegram_bot import bot as tg_bot

        start_update = {
            'update_id': 987654324,
            'message': {
                'message_id': 501,
                'date': int(time.time()),
                'chat': {'id': 7003, 'type': 'private'},
                'from': {'id': 7003, 'is_bot': False, 'first_name': 'Hasan'},
                'text': '/start',
            }
        }
        with patch('telegram_bot.views.cache.add', return_value=False), \
             patch('telegram_bot.views.cache.get', return_value=None), \
             patch.object(tg_bot.bot, 'set_chat_menu_button'), \
             patch.object(tg_bot.bot, 'register_next_step_handler'), \
             patch.object(tg_bot.bot, 'send_message', return_value=SimpleNamespace(message_id=502)) as mock_send:
            res1 = self.client.post(
                self.webhook_url,
                data=json.dumps(start_update),
                content_type='application/json',
                HTTP_X_TELEGRAM_BOT_API_SECRET_TOKEN=self.valid_secret,
            )
            res2 = self.client.post(
                self.webhook_url,
                data=json.dumps(start_update),
                content_type='application/json',
                HTTP_X_TELEGRAM_BOT_API_SECRET_TOKEN=self.valid_secret,
            )

        self.assertEqual(res1.status_code, 200)
        self.assertEqual(res2.status_code, 200)
        self.assertEqual(mock_send.call_count, 1)
        self.assertIn('Sherik Topish', mock_send.call_args.kwargs['text'])


class TelegramBotORMHandlersTests(TestCase):
    """Bot handlerlari ORM/serializerlar orqali ishlashini tekshirish."""

    def setUp(self):
        self.city, _ = City.objects.get_or_create(
            slug='toshkent-bot',
            defaults={'name': 'Toshkent'},
        )
        self.district, _ = District.objects.get_or_create(
            city=self.city,
            name='Chilonzor',
        )

    def tearDown(self):
        from telegram_bot import bot as tg_bot
        tg_bot.user_drafts.clear()

    def _make_tg_user(self, uid, first_name='Ali', username='ali_bot'):
        return SimpleNamespace(id=uid, first_name=first_name, last_name='', username=username)

    def _make_image_bytes(self, fmt='JPEG'):
        buf = io.BytesIO()
        Image.new('RGB', (4, 4), color=(10, 120, 200)).save(buf, format=fmt)
        return buf.getvalue()

    def _make_call(self, tg_user, data, chat_id=None, message_id=99):
        cid = chat_id or tg_user.id
        return SimpleNamespace(
            id='cb_1',
            from_user=tg_user,
            data=data,
            message=SimpleNamespace(chat=SimpleNamespace(id=cid), message_id=message_id),
        )

    def test_browse_listings_orm_excludes_pending_and_deleted(self):
        from django.utils import timezone
        from telegram_bot import bot as tg_bot

        author = User.objects.create_user(
            email='author_browse@sherik.uz',
            password='StrongPassword123!',
            first_name='Muallif',
            is_verified=True,
        )
        unverified_author = User.objects.create_user(
            email='unverified_browse@sherik.uz',
            password='StrongPassword123!',
            first_name='Oddiy',
            is_verified=False,
        )
        Listing.objects.create(
            author=author,
            title='Tasdiqlangan Chilonzor kvartira',
            description='Yaxshi sharoitli xona',
            listing_type='have_room',
            city=self.city,
            district=self.district,
            price=150,
            currency='USD',
            moderation_status=Listing.ModerationStatus.APPROVED,
        )
        Listing.objects.create(
            author=unverified_author,
            title='Kutilayotgan yashirin xona',
            description='Pending xona',
            listing_type='have_room',
            city=self.city,
            price=120,
            moderation_status=Listing.ModerationStatus.PENDING,
        )
        Listing.objects.create(
            author=author,
            title='Ochirib tashlangan xona',
            description='Soft deleted',
            listing_type='have_room',
            city=self.city,
            price=130,
            moderation_status=Listing.ModerationStatus.APPROVED,
            deleted_at=timezone.now(),
        )

        tg_user = self._make_tg_user(4001)
        call = self._make_call(tg_user, 'btn_browse_listings')

        with patch.object(tg_bot.bot, 'send_message', return_value=SimpleNamespace(message_id=10)) as mock_send, \
             patch.object(tg_bot.bot, 'delete_message'):
            tg_bot.handle_browse_listings(call)

        texts = [str(c.kwargs.get('text') if 'text' in c.kwargs else c.args[1]) for c in mock_send.call_args_list]
        joined = "\n".join(texts)
        self.assertIn('Jami 1 ta', joined)
        self.assertIn('Tasdiqlangan Chilonzor kvartira', joined)
        self.assertNotIn('Kutilayotgan yashirin xona', joined)
        self.assertNotIn('Ochirib tashlangan xona', joined)

    def test_confirm_save_unverified_user_creates_pending_listing_with_photo_and_audit(self):
        from telegram_bot import bot as tg_bot

        with tempfile.TemporaryDirectory() as tmp_media, override_settings(MEDIA_ROOT=tmp_media):
            uid = 10101010
            tg_user = self._make_tg_user(uid, first_name='Sardor', username='sardor_test')
            tg_bot.user_drafts[uid] = {
                'telegram_id': uid,
                'first_name': 'Sardor',
                'last_name': '',
                'username': 'sardor_test',
                'listing_type': 'have_room',
                'city_id': self.city.id,
                'city_name': self.city.name,
                'district_id': self.district.id,
                'district_name': self.district.name,
                'address_line': '7-kvartal',
                'title': 'Botdan Chilonzor 2 xonali',
                'description': 'Yaxshi sharoitli toza kvartira sherik izlayman',
                'price': 180,
                'currency': 'USD',
                'gender_preference': 'male',
                'capacity': 1,
                'total_residents': 3,
                'rooms_count': 2,
                'floor': 2,
                'total_floors': 5,
                'amenities': ['Wi-Fi'],
                'near_subway': 'Chilonzor',
                'selected_metros': ['Chilonzor'],
                'nearby_universities': ['TATU'],
                'photo_file_ids': ['tg_file_ok'],
                'phone_number': '+998901112233',
            }
            valid_jpeg = self._make_image_bytes('JPEG')
            call = self._make_call(tg_user, 'wiz_confirm_save')

            with patch.object(tg_bot.bot, 'send_message', return_value=SimpleNamespace(message_id=20)) as mock_send, \
                 patch.object(tg_bot.bot, 'delete_message'), \
                 patch.object(tg_bot.bot, 'get_file', return_value=SimpleNamespace(file_path='photos/img.jpg')), \
                 patch.object(tg_bot.bot, 'download_file', return_value=valid_jpeg):
                tg_bot.handle_confirm_save(call)

            listing = Listing.objects.get(title='Botdan Chilonzor 2 xonali')
            self.assertEqual(listing.moderation_status, Listing.ModerationStatus.PENDING)
            self.assertIsNone(listing.moderated_at)
            self.assertEqual(listing.rooms_count, 2)
            self.assertEqual(listing.floor, 2)
            self.assertEqual(listing.total_floors, 5)
            self.assertEqual(ListingPhoto.objects.filter(listing=listing, is_main=True).count(), 1)
            self.assertTrue(
                AdminActionLog.objects.filter(target_id=listing.id, action='BOT_CREATE_LISTING').exists()
            )
            final_text = mock_send.call_args_list[-1].kwargs['text']
            self.assertIn('Moderatsiyada', final_text)
            self.assertIn('1 ta', final_text)

    def test_confirm_save_verified_user_auto_approves_and_reports_photo_error(self):
        from telegram_bot import bot as tg_bot

        with tempfile.TemporaryDirectory() as tmp_media, override_settings(MEDIA_ROOT=tmp_media):
            uid = 20202020
            User.objects.create_user(
                email=f'tg_{uid}@sherik.uz',
                password='StrongPassword123!',
                first_name='VerifiedUser',
                is_verified=True,
                is_active=True,
            )
            tg_user = self._make_tg_user(uid, first_name='VerifiedUser', username='verif_bot')
            tg_bot.user_drafts[uid] = {
                'telegram_id': uid,
                'first_name': 'VerifiedUser',
                'last_name': '',
                'username': 'verif_bot',
                'listing_type': 'need_room',
                'city_id': self.city.id,
                'city_name': self.city.name,
                'district_id': None,
                'district_name': '',
                'address_line': '',
                'title': 'Tasdiqlangan user e-loni',
                'description': 'Toshkentdan xona qidiryapman uzoq muddatga',
                'price': 100,
                'currency': 'USD',
                'gender_preference': 'male',
                'capacity': 1,
                'total_residents': 2,
                'amenities': [],
                'near_subway': '',
                'selected_metros': [],
                'nearby_universities': [],
                'photo_file_ids': ['bad_file', 'good_png'],
                'phone_number': '+998909998877',
            }
            valid_png = self._make_image_bytes('PNG')

            def _fake_get_file(fid):
                if fid == 'bad_file':
                    raise RuntimeError('Telegram server xatosi')
                return SimpleNamespace(file_path='photos/good.png')

            call = self._make_call(tg_user, 'wiz_confirm_save')
            with patch.object(tg_bot.bot, 'send_message', return_value=SimpleNamespace(message_id=21)) as mock_send, \
                 patch.object(tg_bot.bot, 'delete_message'), \
                 patch.object(tg_bot.bot, 'get_file', side_effect=_fake_get_file), \
                 patch.object(tg_bot.bot, 'download_file', return_value=valid_png):
                tg_bot.handle_confirm_save(call)

            listing = Listing.objects.get(title='Tasdiqlangan user e-loni')
            self.assertEqual(listing.moderation_status, Listing.ModerationStatus.APPROVED)
            self.assertIsNotNone(listing.moderated_at)
            self.assertEqual(ListingPhoto.objects.filter(listing=listing).count(), 1)
            self.assertTrue(ListingPhoto.objects.get(listing=listing).is_main)

            final_text = mock_send.call_args_list[-1].kwargs['text']
            self.assertIn('Faol', final_text)
            self.assertIn("Ba'zi rasmlar yuklanmadi", final_text)
            self.assertIn('1-rasm', final_text)

    def test_my_listings_and_soft_delete_via_bot(self):
        from telegram_bot import bot as tg_bot

        uid = 30303030
        db_user = User.objects.create_user(
            email=f'tg_{uid}@sherik.uz',
            password='StrongPassword123!',
            first_name='Egasi',
            phone_number='+998901234567',
            is_verified=False,
            is_active=True,
        )
        listing = Listing.objects.create(
            author=db_user,
            title='Mening bot elonim',
            description='Tavsif mening elonim',
            listing_type='have_room',
            city=self.city,
            price=200,
            currency='USD',
        )
        tg_user = self._make_tg_user(uid, first_name='Egasi', username='egasi_bot')

        with patch.object(tg_bot.bot, 'send_message', return_value=SimpleNamespace(message_id=30)) as mock_send, \
             patch.object(tg_bot.bot, 'delete_message'):
            tg_bot.handle_my_listings(self._make_call(tg_user, 'btn_my_listings'))

        list_texts = "\n".join(str(c.kwargs.get('text') if 'text' in c.kwargs else c.args[1]) for c in mock_send.call_args_list)
        self.assertIn('Mening bot elonim', list_texts)

        with patch.object(tg_bot.bot, 'send_message', return_value=SimpleNamespace(message_id=31)) as mock_del_send:
            tg_bot.handle_del_confirm(self._make_call(tg_user, f'my_del_confirm_{listing.id}'))

        listing.refresh_from_db()
        self.assertIsNotNone(listing.deleted_at)
        self.assertEqual(listing.status, Listing.Status.CLOSED)
        self.assertTrue(
            AdminActionLog.objects.filter(target_id=listing.id, action='BOT_DELETE_LISTING').exists()
        )
        self.assertIn("o'chirildi", mock_del_send.call_args.args[1])

        with patch.object(tg_bot.bot, 'send_message', return_value=SimpleNamespace(message_id=32)) as mock_after, \
             patch.object(tg_bot.bot, 'delete_message'):
            tg_bot.handle_my_listings(self._make_call(tg_user, 'btn_my_listings'))
        after_texts = "\n".join(str(c.kwargs.get('text') if 'text' in c.kwargs else c.args[1]) for c in mock_after.call_args_list)
        self.assertNotIn('Mening bot elonim', after_texts)
        self.assertIn('mavjud emas', after_texts)

    def test_start_opens_menu_without_blocking_and_new_listing_prompts_registration(self):
        from telegram_bot import bot as tg_bot

        uid = 60606060
        tg_user = self._make_tg_user(uid, first_name='Jasur', username='jasur_reg')
        start_msg = SimpleNamespace(
            chat=SimpleNamespace(id=uid),
            from_user=tg_user,
            text='/start',
        )

        with patch.object(tg_bot.bot, 'set_chat_menu_button'), \
             patch.object(tg_bot.bot, 'register_next_step_handler') as mock_reg_step, \
             patch.object(tg_bot.bot, 'send_message', return_value=SimpleNamespace(message_id=70)) as mock_send:
            tg_bot.handle_start(start_msg)

        welcome_text = mock_send.call_args.kwargs['text']
        self.assertIn('Sherik Topish', welcome_text)
        self.assertEqual(mock_reg_step.call_count, 0)

        new_call = self._make_call(tg_user, 'btn_new_listing', message_id=71)
        with patch.object(tg_bot.bot, 'register_next_step_handler') as mock_new_step, \
             patch.object(tg_bot.bot, 'send_message', return_value=SimpleNamespace(message_id=72)) as mock_new_prompt:
            tg_bot.start_new_listing(new_call)

        self.assertIn("ro'yxatdan o'ting", mock_new_prompt.call_args.kwargs['text'])
        self.assertEqual(mock_new_step.call_count, 1)
        self.assertEqual(mock_new_step.call_args.args[2], 'new_listing')

        contact_msg = SimpleNamespace(
            chat=SimpleNamespace(id=uid),
            from_user=tg_user,
            contact=SimpleNamespace(phone_number='998901234567'),
            text=None,
        )
        with patch.object(tg_bot.bot, 'send_message') as mock_after_reg:
            tg_bot.process_start_registration(contact_msg, next_action='new_listing', allow_skip=False)

        db_user = User.objects.get(email=f'tg_{uid}@sherik.uz')
        self.assertEqual(db_user.phone_number, '+998901234567')
        joined = "\n".join(str(c.kwargs.get('text') if 'text' in c.kwargs else c.args[1]) for c in mock_after_reg.call_args_list)
        self.assertIn('Tabriklaymiz', joined)
        self.assertIn("1-bosqich", joined)

        with patch.object(tg_bot.bot, 'set_chat_menu_button'), \
             patch.object(tg_bot.bot, 'send_message') as mock_registered_start:
            tg_bot.handle_start(start_msg)

        self.assertIn('Hisobingiz:', mock_registered_start.call_args.kwargs['text'])
        self.assertIn('+998901234567', mock_registered_start.call_args.kwargs['text'])

    def test_my_listings_unregistered_prompts_phone_then_shows_listings(self):
        from telegram_bot import bot as tg_bot

        uid = 61616161
        db_user = User.objects.create_user(
            email=f'tg_{uid}@sherik.uz',
            password='StrongPassword123!',
            first_name='Kamol',
            phone_number='',
            is_active=True,
        )
        Listing.objects.create(
            author=db_user,
            title='Kamol e-loni',
            description='Qulay xona Toshkentda',
            listing_type='have_room',
            city=self.city,
            price=140,
            currency='USD',
        )
        tg_user = self._make_tg_user(uid, first_name='Kamol', username='kamol_reg')
        call = self._make_call(tg_user, 'btn_my_listings', message_id=80)

        with patch.object(tg_bot.bot, 'register_next_step_handler') as mock_step, \
             patch.object(tg_bot.bot, 'send_message', return_value=SimpleNamespace(message_id=81)) as mock_prompt:
            tg_bot.handle_my_listings(call)

        self.assertIn("ro'yxatdan o'ting", mock_prompt.call_args.kwargs['text'])
        self.assertEqual(mock_step.call_count, 1)
        self.assertEqual(mock_step.call_args.args[2], 'my_listings')

        contact_msg = SimpleNamespace(
            chat=SimpleNamespace(id=uid),
            from_user=tg_user,
            contact=SimpleNamespace(phone_number='+998901119988'),
            text=None,
        )
        with patch.object(tg_bot.bot, 'send_message', return_value=SimpleNamespace(message_id=82)) as mock_after, \
             patch.object(tg_bot.bot, 'delete_message'):
            tg_bot.process_start_registration(contact_msg, next_action='my_listings', allow_skip=False)

        db_user.refresh_from_db()
        self.assertEqual(db_user.phone_number, '+998901119988')
        joined = "\n".join(str(c.kwargs.get('text') if 'text' in c.kwargs else c.args[1]) for c in mock_after.call_args_list)
        self.assertIn('Tabriklaymiz', joined)
        self.assertIn('Kamol e-loni', joined)

    def test_register_command_resets_phone_and_prompts_registration(self):
        from telegram_bot import bot as tg_bot

        uid = 70707070
        db_user = User.objects.create_user(
            email=f'tg_{uid}@sherik.uz',
            password='StrongPassword123!',
            first_name='Olim',
            phone_number='+998909876543',
            is_active=True,
        )
        tg_user = self._make_tg_user(uid, first_name='Olim', username='olim_reg')
        reg_msg = SimpleNamespace(
            chat=SimpleNamespace(id=uid),
            from_user=tg_user,
            text='/register',
        )
        with patch.object(tg_bot.bot, 'register_next_step_handler') as mock_reg_step, \
             patch.object(tg_bot.bot, 'send_message', return_value=SimpleNamespace(message_id=71)) as mock_send:
            tg_bot.handle_restart_registration(reg_msg)

        db_user.refresh_from_db()
        self.assertEqual(db_user.phone_number, '')
        self.assertIn("ro'yxatdan o'tish", mock_send.call_args.kwargs['text'])
        self.assertEqual(mock_reg_step.call_count, 1)

    def test_admin_menu_and_authorization_guard(self):
        from telegram_bot import bot as tg_bot

        regular_uid = 80808080
        admin_uid = 90909090
        User.objects.create_user(
            email=f'tg_{regular_uid}@sherik.uz',
            password='StrongPassword123!',
            first_name='OddiyUser',
            is_staff=False,
            is_active=True,
        )
        User.objects.create_user(
            email=f'tg_{admin_uid}@sherik.uz',
            password='StrongPassword123!',
            first_name='AdminUser',
            is_staff=True,
            is_active=True,
        )

        pending = Listing.objects.create(
            author=User.objects.get(email=f'tg_{regular_uid}@sherik.uz'),
            title='Kutilayotgan test eloni',
            description='Tavsif kutilmoqda',
            listing_type='have_room',
            city=self.city,
            price=150,
            moderation_status=Listing.ModerationStatus.PENDING,
        )

        reg_tg = self._make_tg_user(regular_uid, first_name='OddiyUser', username='oddiy_user')
        admin_tg = self._make_tg_user(admin_uid, first_name='AdminUser', username='admin_user')

        with patch.object(tg_bot.bot, 'set_chat_menu_button'), \
             patch.object(tg_bot.bot, 'send_message') as mock_reg_start:
            tg_bot.handle_start(SimpleNamespace(chat=SimpleNamespace(id=regular_uid), from_user=reg_tg, text='/start'))
        reg_callbacks = {b.callback_data for row in mock_reg_start.call_args.kwargs['reply_markup'].keyboard for b in row if b.callback_data}
        self.assertNotIn('btn_admin_panel', reg_callbacks)

        with patch.object(tg_bot.bot, 'set_chat_menu_button'), \
             patch.object(tg_bot.bot, 'send_message') as mock_adm_start:
            tg_bot.handle_start(SimpleNamespace(chat=SimpleNamespace(id=admin_uid), from_user=admin_tg, text='/start'))
        adm_callbacks = {b.callback_data for row in mock_adm_start.call_args.kwargs['reply_markup'].keyboard for b in row if b.callback_data}
        self.assertIn('btn_admin_panel', adm_callbacks)

        owner_uid = 93939393
        owner_tg = self._make_tg_user(owner_uid, first_name='Owner441', username='id_441')
        with patch.object(tg_bot.bot, 'set_chat_menu_button'), \
             patch.object(tg_bot.bot, 'send_message') as mock_owner_start:
            tg_bot.handle_start(SimpleNamespace(chat=SimpleNamespace(id=owner_uid), from_user=owner_tg, text='/start'))
        owner_callbacks = {b.callback_data for row in mock_owner_start.call_args.kwargs['reply_markup'].keyboard for b in row if b.callback_data}
        self.assertIn('btn_admin_panel', owner_callbacks)
        owner_db = User.objects.get(email=f'tg_{owner_uid}@sherik.uz')
        self.assertTrue(owner_db.is_staff)
        self.assertTrue(owner_db.is_superuser)

        with patch.object(tg_bot.bot, 'answer_callback_query') as mock_ans, \
             patch.object(tg_bot.bot, 'send_message') as mock_deny:
            tg_bot.handle_admin_approve_listing(self._make_call(reg_tg, f'adm_app_{pending.id}'))

        pending.refresh_from_db()
        self.assertEqual(pending.moderation_status, Listing.ModerationStatus.PENDING)
        self.assertEqual(mock_ans.call_count, 1)
        self.assertIn("Ruxsat yo'q", mock_deny.call_args.args[1])

    def test_admin_approve_and_reject_pending_listings_via_bot(self):
        from telegram_bot import bot as tg_bot

        author_uid = 81818181
        admin_uid = 91919191
        author = User.objects.create_user(
            email=f'tg_{author_uid}@sherik.uz',
            password='StrongPassword123!',
            first_name='Muallif',
            phone_number='+998901234000',
            is_active=True,
        )
        admin_user = User.objects.create_user(
            email=f'tg_{admin_uid}@sherik.uz',
            password='StrongPassword123!',
            first_name='Moderator',
            is_staff=True,
            is_active=True,
        )
        l1 = Listing.objects.create(
            author=author,
            title='Tasdiqlanadigan elon',
            description='Tavsif 1',
            listing_type='have_room',
            city=self.city,
            price=200,
            moderation_status=Listing.ModerationStatus.PENDING,
        )
        l2 = Listing.objects.create(
            author=author,
            title='Rad etiladigan elon',
            description='Tavsif 2',
            listing_type='need_room',
            city=self.city,
            price=120,
            moderation_status=Listing.ModerationStatus.PENDING,
        )
        admin_tg = self._make_tg_user(admin_uid, first_name='Moderator', username='mod_bot')

        with patch.object(tg_bot.bot, 'send_message') as mock_list:
            tg_bot.handle_admin_pending_listings(self._make_call(admin_tg, 'adm_pending_0'))
        list_text = "\n".join(str(c.kwargs.get('text') if 'text' in c.kwargs else c.args[1]) for c in mock_list.call_args_list)
        self.assertIn('Tasdiqlanadigan elon', list_text)
        self.assertIn('Rad etiladigan elon', list_text)

        with patch('users.admin_service.notify_listing_approved') as mock_notify_app, \
             patch.object(tg_bot.bot, 'send_message') as mock_app_msg:
            tg_bot.handle_admin_approve_listing(self._make_call(admin_tg, f'adm_app_{l1.id}'))

        l1.refresh_from_db()
        self.assertEqual(l1.moderation_status, Listing.ModerationStatus.APPROVED)
        self.assertIsNotNone(l1.moderated_at)
        self.assertTrue(AdminAction.objects.filter(admin=admin_user, action=AdminAction.ActionType.APPROVE, target_id=l1.id).exists())
        mock_notify_app.assert_called_once_with(l1)
        self.assertIn('tasdiqlandi', mock_app_msg.call_args.args[1])

        with patch('users.admin_service.notify_listing_rejected') as mock_notify_rej, \
             patch.object(tg_bot.bot, 'send_message') as mock_rej_msg:
            tg_bot.process_admin_reject_reason(
                SimpleNamespace(chat=SimpleNamespace(id=admin_uid), from_user=admin_tg, text="Sifatsiz rasm"),
                l2.id,
            )

        l2.refresh_from_db()
        self.assertEqual(l2.moderation_status, Listing.ModerationStatus.REJECTED)
        self.assertEqual(l2.rejection_reason, "Sifatsiz rasm")
        self.assertTrue(AdminAction.objects.filter(admin=admin_user, action=AdminAction.ActionType.REJECT, target_id=l2.id, reason="Sifatsiz rasm").exists())
        mock_notify_rej.assert_called_once_with(l2, "Sifatsiz rasm")
        self.assertIn('rad etildi', mock_rej_msg.call_args_list[0].args[1])

    def test_admin_reports_and_user_verify_block_via_bot(self):
        from telegram_bot import bot as tg_bot

        target_uid = 82828282
        admin_uid = 92929292
        target_user = User.objects.create_user(
            email=f'tg_{target_uid}@sherik.uz',
            password='StrongPassword123!',
            first_name='NishonUser',
            is_verified=False,
            is_active=True,
        )
        admin_user = User.objects.create_user(
            email=f'tg_{admin_uid}@sherik.uz',
            password='StrongPassword123!',
            first_name='SuperMod',
            is_staff=True,
            is_active=True,
        )
        rep = Report.objects.create(
            reporter=admin_user,
            reported_user=target_user,
            reason='Shubhali xatti-harakat',
            status=Report.Status.NEW,
        )
        admin_tg = self._make_tg_user(admin_uid, first_name='SuperMod', username='supermod_bot')

        with patch.object(tg_bot.bot, 'send_message') as mock_rep_list:
            tg_bot.handle_admin_reports(self._make_call(admin_tg, 'adm_reports_0'))
        rep_text = "\n".join(str(c.kwargs.get('text') if 'text' in c.kwargs else c.args[1]) for c in mock_rep_list.call_args_list)
        self.assertIn('Shubhali xatti-harakat', rep_text)

        with patch('users.admin_service.notify_user_blocked') as mock_notify_blk, \
             patch.object(tg_bot.bot, 'send_message'):
            tg_bot.handle_admin_report_status(self._make_call(admin_tg, f'adm_rep_st_{rep.id}_resolved'))
            tg_bot.handle_admin_user_verify(self._make_call(admin_tg, f'adm_u_ver_{target_user.id}'))
            tg_bot.handle_admin_user_block(self._make_call(admin_tg, f'adm_u_blk_{target_user.id}'))

        mock_notify_blk.assert_called_once_with(target_user)

        rep.refresh_from_db()
        target_user.refresh_from_db()
        self.assertEqual(rep.status, Report.Status.RESOLVED)
        self.assertTrue(target_user.is_verified)
        self.assertFalse(target_user.is_active)
        self.assertTrue(AdminAction.objects.filter(admin=admin_user, action=AdminAction.ActionType.REPORT_STATUS, target_id=rep.id).exists())
        self.assertTrue(AdminAction.objects.filter(admin=admin_user, action=AdminAction.ActionType.VERIFY, target_id=target_user.id).exists())
        self.assertTrue(AdminAction.objects.filter(admin=admin_user, action=AdminAction.ActionType.BLOCK, target_id=target_user.id).exists())

    def test_bot_module_has_no_requests_calls(self):
        base_dir = Path(__file__).resolve().parent
        for fname in ('bot.py', 'views.py'):
            content = (base_dir / fname).read_text(encoding='utf-8')
            self.assertNotIn('import requests', content, f"{fname} ichida requests import qolgan")
            self.assertIsNone(re.search(r'\brequests\.', content), f"{fname} ichida requests.* chaqiruvi qolgan")
