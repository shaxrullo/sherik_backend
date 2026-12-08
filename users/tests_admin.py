from datetime import timedelta
import threading
from unittest.mock import MagicMock, patch
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from django.contrib.auth.models import Group, Permission
from rest_framework import status
from rest_framework.test import APIClient
import requests

from users.models import User, City, District, AdminActionLog, AdminAction
from listings.models import Listing, ListingPhoto
from reports.models import Report
from users.services import log_admin_action


class AdminAndModerationTests(TestCase):
    """Admin paneli, moderatsiya, rollar va xavfsizlik testlari."""

    def setUp(self):
        self.client = APIClient()

        # Shahar va tuman
        self.city = City.objects.create(name="Toshkent", slug="toshkent")
        self.district = District.objects.create(city=self.city, name="Yunusobod")

        # Oddiy foydalanuvchi
        self.regular_user = User.objects.create_user(
            email="regular@example.com",
            password="StrongPassword123!",
            first_name="Oddiy",
            city=self.city,
            district=self.district,
            is_verified=False,
        )

        # Tasdiqlangan ishonchli foydalanuvchi
        self.verified_user = User.objects.create_user(
            email="verified@example.com",
            password="StrongPassword123!",
            first_name="Ishonchli",
            city=self.city,
            district=self.district,
            is_verified=True,
        )

        # Superadmin
        self.superadmin = User.objects.create_superuser(
            email="superadmin@sherik.uz",
            password="SuperPassword123!",
            first_name="SuperAdmin",
        )

        # Moderator
        from django.core.management import call_command
        call_command('setup_roles')
        self.moderator_group = Group.objects.get(name='Moderator')

        self.moderator = User.objects.create_user(
            email="moderator@sherik.uz",
            password="ModeratorPass123!",
            first_name="ModeratorAli",
            is_staff=True,
        )
        self.moderator.groups.add(self.moderator_group)

    def test_listing_moderation_flow_unverified_user(self):
        """Oddiy (is_verified=False) foydalanuvchi e'loni avtomatik pending holatida bo'lishi."""
        listing = Listing.objects.create(
            author=self.regular_user,
            title="Ijara xona bor",
            description="2 kishilik xona",
            city=self.city,
            district=self.district,
            price=1500000,
        )
        self.assertEqual(listing.moderation_status, Listing.ModerationStatus.PENDING)
        self.assertIsNone(listing.moderated_at)

    def test_listing_auto_approval_for_verified_user(self):
        """Tasdiqlangan ishonchli (is_verified=True) foydalanuvchi e'loni avtomatik approved bo'lishi."""
        listing = Listing.objects.create(
            author=self.verified_user,
            title="Yangi uyga sherik",
            description="Barcha sharoitlar bor",
            city=self.city,
            district=self.district,
            price=2000000,
        )
        self.assertEqual(listing.moderation_status, Listing.ModerationStatus.APPROVED)
        self.assertIsNotNone(listing.moderated_at)

    def test_moderator_action_approve_and_reject(self):
        """Moderator e'lonni tasdiqlashi va rad etishi hamda audit log yozilishi."""
        listing = Listing.objects.create(
            author=self.regular_user,
            title="Ko'rib chiqilishi kerak bo'lgan e'lon",
            description="Tavsif",
            city=self.city,
            district=self.district,
            price=1000000,
        )
        self.assertEqual(listing.moderation_status, Listing.ModerationStatus.PENDING)

        # Tasdiqlash
        listing.moderation_status = Listing.ModerationStatus.APPROVED
        listing.moderated_by = self.moderator
        listing.moderated_at = timezone.now()
        listing.save()
        log_admin_action(self.moderator, "APPROVE_LISTING", listing, "Tasdiqlandi")

        listing.refresh_from_db()
        self.assertEqual(listing.moderation_status, Listing.ModerationStatus.APPROVED)
        self.assertEqual(listing.moderated_by, self.moderator)

        # Audit log tekshirish
        log_entry = AdminActionLog.objects.filter(target_id=listing.id, action="APPROVE_LISTING").first()
        self.assertIsNotNone(log_entry)
        self.assertEqual(log_entry.user, self.moderator)

        # Rad etish
        listing.moderation_status = Listing.ModerationStatus.REJECTED
        listing.rejection_reason = "Noto'g'ri narx va manzil"
        listing.save()
        log_admin_action(self.moderator, "REJECT_LISTING", listing, "Rad etildi")

        listing.refresh_from_db()
        self.assertEqual(listing.moderation_status, Listing.ModerationStatus.REJECTED)
        self.assertEqual(listing.rejection_reason, "Noto'g'ri narx va manzil")

    def test_blocked_user_cannot_login(self):
        """Bloklangan (is_active=False) foydalanuvchi tizimga kira olmasligi."""
        login_url = reverse('auth:login')

        # Dastlab muvaffaqiyatli kiradi
        res = self.client.post(login_url, {
            'email': self.regular_user.email,
            'password': 'StrongPassword123!',
        })
        self.assertEqual(res.status_code, status.HTTP_200_OK)

        # Bloklash
        self.regular_user.is_active = False
        self.regular_user.blocked_reason = "Qoidabuzarlik uchun"
        self.regular_user.blocked_at = timezone.now()
        self.regular_user.save()
        log_admin_action(self.superadmin, "BLOCK_USER", self.regular_user, "Bloklandi")

        # Endi kirish 401 qaytaradi
        res_blocked = self.client.post(login_url, {
            'email': self.regular_user.email,
            'password': 'StrongPassword123!',
        })
        self.assertEqual(res_blocked.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_three_reports_trigger_auto_pending(self):
        """E'longa 3 ta shikoyat tushganda u avtomatik ravishda pending holatiga o'tishi."""
        listing = Listing.objects.create(
            author=self.verified_user,  # Dastlab approved bo'ladi
            title="Zo'r xonadon",
            description="Tavsif",
            city=self.city,
            district=self.district,
            price=1200000,
        )
        self.assertEqual(listing.moderation_status, Listing.ModerationStatus.APPROVED)

        # 1-shikoyat
        user1 = User.objects.create_user(email="user1@example.com", password="Pass123!user", first_name="U1")
        Report.objects.create(reporter=user1, reported_listing=listing, reason="Shubhali e'lon")
        listing.refresh_from_db()
        self.assertEqual(listing.moderation_status, Listing.ModerationStatus.APPROVED)

        # 2-shikoyat
        user2 = User.objects.create_user(email="user2@example.com", password="Pass123!user", first_name="U2")
        Report.objects.create(reporter=user2, reported_listing=listing, reason="Rasm soxta")
        listing.refresh_from_db()
        self.assertEqual(listing.moderation_status, Listing.ModerationStatus.APPROVED)

        # 3-shikoyat -> Avtomatik PENDING bo'lishi kerak!
        user3 = User.objects.create_user(email="user3@example.com", password="Pass123!user", first_name="U3")
        Report.objects.create(reporter=user3, reported_listing=listing, reason="Firibgarlik gumoni")
        listing.refresh_from_db()
        self.assertEqual(
            listing.moderation_status,
            Listing.ModerationStatus.PENDING,
            "3 ta shikoyatdan keyin e'lon avtomatik PENDING holatiga o'tishi shart!"
        )

    def test_moderator_permissions_restricted(self):
        """Moderator sayt sozlamalari, guruhlar yoki foydalanuvchi qo'shish/o'chirish ruxsatiga ega emasligi."""
        # Moderator e'lonlarni o'zgartirish huquqiga ega
        self.assertTrue(self.moderator.has_perm('listings.change_listing'))
        self.assertTrue(self.moderator.has_perm('reports.change_report'))
        self.assertTrue(self.moderator.has_perm('users.view_user'))

        # Ammo auth.Group, auth.Permission, yoki user qo'shish huquqi YO'Q
        self.assertFalse(self.moderator.has_perm('auth.add_group'))
        self.assertFalse(self.moderator.has_perm('auth.change_group'))
        self.assertFalse(self.moderator.has_perm('auth.delete_group'))
        self.assertFalse(self.moderator.has_perm('users.add_user'))
        self.assertFalse(self.moderator.has_perm('users.delete_user'))

    def test_admin_stats_endpoint(self):
        """GET /api/v1/admin/stats/ endpointi faqat is_staff uchun ishlashi va to'g'ri raqamlar qaytarishi."""
        stats_url = reverse('admin_api:stats')

        # 1. Anonim foydalanuvchi
        anon_res = self.client.get(stats_url)
        self.assertEqual(anon_res.status_code, status.HTTP_401_UNAUTHORIZED)

        # 2. Oddiy foydalanuvchi (is_staff=False)
        self.client.force_authenticate(user=self.regular_user)
        user_res = self.client.get(stats_url)
        self.assertEqual(user_res.status_code, status.HTTP_403_FORBIDDEN)

        # 3. Moderator (is_staff=True)
        self.client.force_authenticate(user=self.moderator)
        mod_res = self.client.get(stats_url)
        self.assertEqual(mod_res.status_code, status.HTTP_200_OK)

        self.assertIn('total_users', mod_res.data)
        self.assertIn('active_listings', mod_res.data)
        self.assertIn('pending_listings', mod_res.data)
        self.assertIn('new_reports', mod_res.data)
        self.assertIn('last_7_days_listings', mod_res.data)
        self.assertIn('last_7_days_users', mod_res.data)
        self.assertIn('listings_by_city', mod_res.data)


class AdminPanelFeaturesTests(TestCase):
    """Admin serializer currency, pagination (limit/offset), va soft-delete testlari."""

    def setUp(self):
        self.client = APIClient()
        self.city = City.objects.create(name="Toshkent", slug="toshkent-test")
        self.district = District.objects.create(city=self.city, name="Chilonzor")
        self.admin_user = User.objects.create_superuser(
            email="paneladmin@sherik.uz",
            password="AdminPassword123!",
            first_name="PanelAdmin",
        )
        self.regular_user = User.objects.create_user(
            email="member@sherik.uz",
            password="MemberPassword123!",
            first_name="Member",
            is_verified=True,
        )

    def test_admin_listing_currency_included_valid(self):
        """1a (to'g'ri): AdminListingsView javobida currency maydoni (USD/UZS) qaytishi."""
        usd_listing = Listing.objects.create(
            author=self.regular_user,
            title="USD xona",
            description="Tavsif",
            city=self.city,
            price=250,
            currency=Listing.Currency.USD,
        )
        uzs_listing = Listing.objects.create(
            author=self.regular_user,
            title="UZS xona",
            description="Tavsif",
            city=self.city,
            price=1800000,
            currency=Listing.Currency.UZS,
        )

        self.client.force_authenticate(user=self.admin_user)
        res = self.client.get(reverse('admin_api:listings'), {'moderation_status': 'all'})
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        items_by_id = {item['id']: item for item in res.data['results']}
        self.assertEqual(items_by_id[usd_listing.id]['currency'], 'USD')
        self.assertEqual(items_by_id[uzs_listing.id]['currency'], 'UZS')
        self.assertIn('price', items_by_id[usd_listing.id])
        self.assertIn('title', items_by_id[usd_listing.id])

    def test_admin_listing_currency_default_and_permission_boundary(self):
        """1b (chegara): Default currency USD bo'lishi va oddiy foydalanuvchiga 403 berilishi."""
        listing = Listing.objects.create(
            author=self.regular_user,
            title="Default valyutali e'lon",
            description="Tavsif",
            city=self.city,
            price=300,
        )
        self.assertEqual(listing.currency, 'USD')

        # Oddiy user kirishi mumkin emas
        self.client.force_authenticate(user=self.regular_user)
        forbidden = self.client.get(reverse('admin_api:listings'))
        self.assertEqual(forbidden.status_code, status.HTTP_403_FORBIDDEN)

        # Admin ko'ra oladi va default currency='USD' qaytadi
        self.client.force_authenticate(user=self.admin_user)
        res = self.client.get(reverse('admin_api:listings'), {'moderation_status': 'all'})
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data['results'][0]['currency'], 'USD')

    def test_admin_lists_pagination_and_filters_valid(self):
        """2a (to'g'ri): Uchala admin ro'yxatida limit/offset={count, results} va backend qidiruv ishlashi."""
        Listing.objects.bulk_create([
            Listing(
                author=self.regular_user,
                title=f"Xona {i}",
                description="Tavsif",
                city=self.city,
                price=100 + i,
                moderation_status=Listing.ModerationStatus.APPROVED,
            )
            for i in range(25)
        ])
        User.objects.bulk_create([
            User(
                email=f"user_pag_{i}@sherik.uz",
                first_name=f"User{i}",
                is_verified=(i % 2 == 0),
                is_active=(i != 0),
            )
            for i in range(23)
        ])
        sample_listing = Listing.objects.first()
        Report.objects.bulk_create([
            Report(
                reporter=self.regular_user,
                reported_listing=sample_listing,
                reason=f"Shikoyat sababi {i}",
                status=Report.Status.NEW if i < 15 else Report.Status.RESOLVED,
            )
            for i in range(22)
        ])

        self.client.force_authenticate(user=self.admin_user)

        # Listings default limit=20 va offset=20
        l_page1 = self.client.get(reverse('admin_api:listings'), {'moderation_status': 'all'})
        l_page2 = self.client.get(reverse('admin_api:listings'), {'moderation_status': 'all', 'offset': 20})
        self.assertEqual(l_page1.data['count'], 25)
        self.assertEqual(len(l_page1.data['results']), 20)
        self.assertEqual(len(l_page2.data['results']), 5)
        self.assertTrue({x['id'] for x in l_page1.data['results']}.isdisjoint({x['id'] for x in l_page2.data['results']}))

        # Listings backend search
        l_search = self.client.get(reverse('admin_api:listings'), {'moderation_status': 'all', 'search': 'Xona 24'})
        self.assertEqual(l_search.data['count'], 1)
        self.assertEqual(l_search.data['results'][0]['title'], 'Xona 24')

        # Users default limit=20 + is_active=false filter
        u_page1 = self.client.get(reverse('admin_api:users'))
        self.assertEqual(u_page1.data['count'], 25)  # 23 + admin + regular
        self.assertEqual(len(u_page1.data['results']), 20)
        u_blocked = self.client.get(reverse('admin_api:users'), {'is_active': 'false'})
        self.assertEqual(u_blocked.data['count'], 1)

        # Reports default limit=20 + status filter
        r_page1 = self.client.get(reverse('admin_api:reports'))
        self.assertEqual(r_page1.data['count'], 22)
        self.assertEqual(len(r_page1.data['results']), 20)
        r_resolved = self.client.get(reverse('admin_api:reports'), {'status': 'resolved'})
        self.assertEqual(r_resolved.data['count'], 7)

    def test_admin_lists_pagination_boundaries(self):
        """2b (chegara): limit max=100, min=1, noto'g'ri qiymatlar va katta offset chegarasi."""
        Listing.objects.bulk_create([
            Listing(
                author=self.regular_user,
                title=f"Chegara {i}",
                description="Tavsif",
                city=self.city,
                price=200,
                moderation_status=Listing.ModerationStatus.APPROVED,
            )
            for i in range(105)
        ])

        self.client.force_authenticate(user=self.admin_user)

        # limit=500 -> max 100 ga cheklanadi
        res_max = self.client.get(reverse('admin_api:listings'), {'moderation_status': 'all', 'limit': 500})
        self.assertEqual(res_max.status_code, status.HTTP_200_OK)
        self.assertEqual(res_max.data['count'], 105)
        self.assertEqual(len(res_max.data['results']), 100)

        # limit=0 / manfiy -> min 1 ga cheklanadi, manfiy offset -> 0
        res_min = self.client.get(reverse('admin_api:users'), {'limit': -5, 'offset': -10})
        self.assertEqual(res_min.status_code, status.HTTP_200_OK)
        self.assertEqual(len(res_min.data['results']), 1)

        # Noto'g'ri string limit -> default 20, offset >= count -> bo'sh results
        res_bad = self.client.get(reverse('admin_api:listings'), {'moderation_status': 'all', 'limit': 'abc', 'offset': 999})
        self.assertEqual(res_bad.status_code, status.HTTP_200_OK)
        self.assertEqual(res_bad.data['count'], 105)
        self.assertEqual(res_bad.data['results'], [])

    def test_admin_soft_delete_and_deleted_filter_valid(self):
        """3a (to'g'ri): Admin DELETE soft-delete qiladi, ommaviy ro'yxatdan yashiradi va 'deleted' filtrida chiqadi."""
        listing = Listing.objects.create(
            author=self.regular_user,
            title="O'chiriladigan e'lon",
            description="Tavsif",
            city=self.city,
            price=400,
            moderation_status=Listing.ModerationStatus.APPROVED,
            status=Listing.Status.ACTIVE,
        )

        self.client.force_authenticate(user=self.admin_user)
        del_res = self.client.delete(reverse('admin_api:listing_delete', args=[listing.id]))
        self.assertEqual(del_res.status_code, status.HTTP_200_OK)
        self.assertIn('message', del_res.data)
        self.assertIsNotNone(del_res.data['deleted_at'])

        # Bazada saqlangan, deleted_at to'ldirilgan
        listing.refresh_from_db()
        self.assertIsNotNone(listing.deleted_at)
        self.assertEqual(listing.status, Listing.Status.CLOSED)

        # Ommaviy ro'yxatda va oddiy admin 'all' ro'yxatida chiqmaydi
        pub_res = self.client.get('/api/v1/listings/')
        self.assertEqual(pub_res.data['count'], 0)
        all_res = self.client.get(reverse('admin_api:listings'), {'moderation_status': 'all'})
        self.assertEqual(all_res.data['count'], 0)

        # Faqat 'deleted' filtrida ko'rinadi
        deleted_res = self.client.get(reverse('admin_api:listings'), {'moderation_status': 'deleted'})
        self.assertEqual(deleted_res.data['count'], 1)
        self.assertEqual(deleted_res.data['results'][0]['id'], listing.id)
        self.assertIsNotNone(deleted_res.data['results'][0]['deleted_at'])

    def test_admin_soft_delete_boundaries(self):
        """3b (chegara): Qayta soft-delete 400, yo'q e'lon 404, o'chirilgan e'lonni approve qilish 400."""
        listing = Listing.objects.create(
            author=self.regular_user,
            title="Chegara soft-delete",
            description="Tavsif",
            city=self.city,
            price=450,
        )

        # Oddiy user o'chira olmaydi
        self.client.force_authenticate(user=self.regular_user)
        self.assertEqual(
            self.client.delete(reverse('admin_api:listing_delete', args=[listing.id])).status_code,
            status.HTTP_403_FORBIDDEN,
        )

        self.client.force_authenticate(user=self.admin_user)
        # 1-marta o'chirish muvaffaqiyatli
        self.assertEqual(
            self.client.delete(reverse('admin_api:listing_delete', args=[listing.id])).status_code,
            status.HTTP_200_OK,
        )
        # 2-marta qayta o'chirish -> 400
        self.assertEqual(
            self.client.delete(reverse('admin_api:listing_delete', args=[listing.id])).status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        # O'chirilgan e'lonni tasdiqlab bo'lmaydi -> 400
        self.assertEqual(
            self.client.post(reverse('admin_api:listing_approve', args=[listing.id])).status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        # Mavjud bo'lmagan ID -> 404
        self.assertEqual(
            self.client.delete(reverse('admin_api:listing_delete', args=[999999])).status_code,
            status.HTTP_404_NOT_FOUND,
        )


class ImmediateJoinThread(threading.Thread):
    """Testlarda fon threadini poyga holatisiz darhol tugatish uchun yordamchi."""

    def start(self):
        super().start()
        self.join(timeout=2)


@override_settings(TELEGRAM_BOT_TOKEN="999999:test_bot_token")
class AdminTelegramNotificationTests(TestCase):
    """Admin amallaridan keyin muallifga Telegram bildirishnoma yuborish testlari."""

    def setUp(self):
        self.client = APIClient()
        self.city = City.objects.create(name="Toshkent", slug="toshkent-notify")
        self.admin_user = User.objects.create_superuser(
            email="notifyadmin@sherik.uz",
            password="AdminPassword123!",
            first_name="NotifyAdmin",
        )
        self.tg_user = User.objects.create_user(
            email="tg_555666777@sherik.uz",
            first_name="TelegramUser",
        )
        self.email_user = User.objects.create_user(
            email="plain@example.com",
            password="StrongPassword123!",
            first_name="EmailUser",
        )

    def test_approve_sends_telegram_notification_once_with_webapp_button(self):
        """Tasdiqlashda Bot API 1 marta chaqiriladi, parse_mode HTML va web_app tugma bo'ladi."""
        listing = Listing.objects.create(
            author=self.tg_user,
            title="Chilonzorda xona",
            description="Tavsif",
            city=self.city,
            price=200,
            moderation_status=Listing.ModerationStatus.PENDING,
        )
        mock_resp = MagicMock(ok=True, status_code=200, text='{"ok": true}')

        self.client.force_authenticate(user=self.admin_user)
        with patch('users.telegram_notify.threading.Thread', ImmediateJoinThread), \
             patch('users.telegram_notify.requests.post', return_value=mock_resp) as mock_post:
            with self.captureOnCommitCallbacks(execute=True):
                res = self.client.post(reverse('admin_api:listing_approve', args=[listing.id]))

        self.assertEqual(res.status_code, status.HTTP_200_OK)
        mock_post.assert_called_once()
        _, kwargs = mock_post.call_args
        self.assertEqual(kwargs['timeout'], 5)
        payload = kwargs['json']
        self.assertEqual(payload['chat_id'], 555666777)
        self.assertEqual(payload['parse_mode'], 'HTML')
        self.assertIn("E'loningiz tasdiqlandi va saytda ko'rinadi: Chilonzorda xona", payload['text'])
        btn = payload['reply_markup']['inline_keyboard'][0][0]
        self.assertIn('web_app', btn)
        self.assertTrue(btn['web_app']['url'].endswith(f"/listings/{listing.id}"))

    def test_bot_api_403_and_timeout_do_not_break_admin_action(self):
        """Bot API 403 yoki timeout qaytarganda ham tasdiqlash/bloklash amali muvaffaqiyatli bo'lishi."""
        listing = Listing.objects.create(
            author=self.tg_user,
            title="Xona 403",
            description="Tavsif",
            city=self.city,
            price=250,
            moderation_status=Listing.ModerationStatus.PENDING,
        )
        mock_403 = MagicMock(ok=False, status_code=403, text='Forbidden: bot was blocked by the user')

        self.client.force_authenticate(user=self.admin_user)
        with patch('users.telegram_notify.threading.Thread', ImmediateJoinThread), \
             patch('users.telegram_notify.requests.post', return_value=mock_403) as mock_post:
            with self.captureOnCommitCallbacks(execute=True):
                res = self.client.post(reverse('admin_api:listing_approve', args=[listing.id]))

        self.assertEqual(res.status_code, status.HTTP_200_OK)
        listing.refresh_from_db()
        self.assertEqual(listing.moderation_status, Listing.ModerationStatus.APPROVED)
        mock_post.assert_called_once()

        # Timeout ham bloklash amalini buzmasligi kerak
        with patch('users.telegram_notify.threading.Thread', ImmediateJoinThread), \
             patch('users.telegram_notify.requests.post', side_effect=requests.exceptions.Timeout("timeout")) as mock_timeout:
            with self.captureOnCommitCallbacks(execute=True):
                block_res = self.client.post(reverse('admin_api:user_toggle_block', args=[self.tg_user.id]))

        self.assertEqual(block_res.status_code, status.HTTP_200_OK)
        self.tg_user.refresh_from_db()
        self.assertFalse(self.tg_user.is_active)
        mock_timeout.assert_called_once()
        self.assertEqual(mock_timeout.call_args.kwargs['json']['text'], "Hisobingiz bloklandi.")

    def test_missing_telegram_id_skips_notification(self):
        """telegram_id bo'lmagan oddiy email foydalanuvchiga Bot API chaqirilmasligi."""
        listing = Listing.objects.create(
            author=self.email_user,
            title="Oddiy user e'loni",
            description="Tavsif",
            city=self.city,
            price=300,
            moderation_status=Listing.ModerationStatus.PENDING,
        )

        self.client.force_authenticate(user=self.admin_user)
        with patch('users.telegram_notify.threading.Thread', ImmediateJoinThread), \
             patch('users.telegram_notify.requests.post') as mock_post:
            with self.captureOnCommitCallbacks(execute=True):
                res_app = self.client.post(reverse('admin_api:listing_approve', args=[listing.id]))
                res_blk = self.client.post(reverse('admin_api:user_toggle_block', args=[self.email_user.id]))

        self.assertEqual(res_app.status_code, status.HTTP_200_OK)
        self.assertEqual(res_blk.status_code, status.HTTP_200_OK)
        mock_post.assert_not_called()

    def test_user_text_is_html_escaped_in_notifications_and_send_message(self):
        """Sarlavha, rad etish sababi va bevosita send_message matni HTML escape qilinishi."""
        from users.telegram_notify import send_message

        listing = Listing.objects.create(
            author=self.tg_user,
            title="<script>alert(1)</script> & <b>Xona</b>",
            description="Tavsif",
            city=self.city,
            price=350,
            moderation_status=Listing.ModerationStatus.PENDING,
        )
        mock_resp = MagicMock(ok=True, status_code=200, text='{"ok": true}')

        self.client.force_authenticate(user=self.admin_user)
        with patch('users.telegram_notify.threading.Thread', ImmediateJoinThread), \
             patch('users.telegram_notify.requests.post', return_value=mock_resp) as mock_post:
            with self.captureOnCommitCallbacks(execute=True):
                res = self.client.post(
                    reverse('admin_api:listing_reject', args=[listing.id]),
                    {'reason': 'Rasm <yomon> & noaniq'},
                    format='json',
                )

        self.assertEqual(res.status_code, status.HTTP_200_OK)
        sent_text = mock_post.call_args.kwargs['json']['text']
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt; &amp; &lt;b&gt;Xona&lt;/b&gt;", sent_text)
        self.assertIn("Sabab: Rasm &lt;yomon&gt; &amp; noaniq", sent_text)
        self.assertNotIn("<script>", sent_text)

        # Bevosita send_message ham HTML escape qiladi
        with patch('users.telegram_notify.requests.post', return_value=mock_resp) as mock_direct:
            ok = send_message(555666777, "Matn <i>teg</i> & belgi")
        self.assertTrue(ok)
        self.assertEqual(
            mock_direct.call_args.kwargs['json']['text'],
            "Matn &lt;i&gt;teg&lt;/i&gt; &amp; belgi",
        )


class AdminActionHistoryTests(TestCase):
    """AdminAction yozilishi va GET /api/v1/admin/actions/ endpoint testlari."""

    def setUp(self):
        self.client = APIClient()
        self.city = City.objects.create(name="Toshkent", slug="toshkent-actions")
        self.admin_user = User.objects.create_superuser(
            email="actionadmin@sherik.uz",
            password="AdminPassword123!",
            first_name="ActionAdmin",
        )
        self.second_admin = User.objects.create_user(
            email="mod2@sherik.uz",
            password="AdminPassword123!",
            first_name="SecondMod",
            is_staff=True,
        )
        self.regular_user = User.objects.create_user(
            email="user_act@example.com",
            password="StrongPassword123!",
            first_name="UserAct",
        )

    def test_every_admin_action_records_history_and_filters_work(self):
        """Har bir admin amalida AdminAction yaratiladi va admin/action/pagination filtrlari ishlaydi."""
        l1 = Listing.objects.create(
            author=self.regular_user,
            title="Tasdiqlash uchun",
            description="Tavsif",
            city=self.city,
            price=150,
            moderation_status=Listing.ModerationStatus.PENDING,
        )
        l2 = Listing.objects.create(
            author=self.regular_user,
            title="Rad va delete uchun",
            description="Tavsif",
            city=self.city,
            price=200,
            moderation_status=Listing.ModerationStatus.PENDING,
        )
        report = Report.objects.create(
            reporter=self.regular_user,
            reported_listing=l1,
            reason="Soxta ma'lumot",
        )

        self.client.force_authenticate(user=self.admin_user)

        # 1. Approve
        self.assertEqual(self.client.post(reverse('admin_api:listing_approve', args=[l1.id])).status_code, 200)
        # 2. Reject
        self.assertEqual(
            self.client.post(
                reverse('admin_api:listing_reject', args=[l2.id]),
                {'reason': 'Noto‘g‘ri narx'},
                format='json',
            ).status_code,
            200,
        )
        # 3. Delete
        self.assertEqual(self.client.delete(reverse('admin_api:listing_delete', args=[l2.id])).status_code, 200)
        # 4 & 5. Verify -> Unverify
        self.assertEqual(self.client.post(reverse('admin_api:user_toggle_verify', args=[self.regular_user.id])).status_code, 200)
        self.assertEqual(self.client.post(reverse('admin_api:user_toggle_verify', args=[self.regular_user.id])).status_code, 200)
        # 6 & 7. Block -> Unblock
        self.assertEqual(self.client.post(reverse('admin_api:user_toggle_block', args=[self.regular_user.id])).status_code, 200)
        self.assertEqual(self.client.post(reverse('admin_api:user_toggle_block', args=[self.regular_user.id])).status_code, 200)
        # 8. Report status (ikkinchi admin tomonidan)
        self.client.force_authenticate(user=self.second_admin)
        self.assertEqual(
            self.client.post(
                reverse('admin_api:report_update_status', args=[report.id]),
                {'status': 'resolved', 'admin_notes': 'Tekshirildi'},
                format='json',
            ).status_code,
            200,
        )

        expected_actions = {
            'approve', 'reject', 'delete', 'verify', 'unverify', 'block', 'unblock', 'report_status'
        }
        recorded = set(AdminAction.objects.values_list('action', flat=True))
        self.assertEqual(recorded, expected_actions)

        # Reject sababi saqlangan
        reject_entry = AdminAction.objects.get(action='reject')
        self.assertEqual(reject_entry.target_type, 'listing')
        self.assertEqual(reject_entry.target_id, l2.id)
        self.assertEqual(reject_entry.reason, 'Noto‘g‘ri narx')

        # GET /api/v1/admin/actions/ pagination va filtrlash
        self.client.force_authenticate(user=self.admin_user)
        actions_url = reverse('admin_api:actions')
        res_all = self.client.get(actions_url, {'limit': 5, 'offset': 0})
        self.assertEqual(res_all.status_code, 200)
        self.assertEqual(res_all.data['count'], 8)
        self.assertEqual(len(res_all.data['results']), 5)

        res_admin2 = self.client.get(actions_url, {'admin': str(self.second_admin.id)})
        self.assertEqual(res_admin2.data['count'], 1)
        self.assertEqual(res_admin2.data['results'][0]['action'], 'report_status')

        res_reject = self.client.get(actions_url, {'action': 'reject'})
        self.assertEqual(res_reject.data['count'], 1)
        self.assertEqual(res_reject.data['results'][0]['target_id'], l2.id)

    def test_actions_endpoint_forbidden_for_regular_and_anon_user(self):
        """Oddiy foydalanuvchi 403, anonim foydalanuvchi 401 olishi."""
        actions_url = reverse('admin_api:actions')

        anon_res = self.client.get(actions_url)
        self.assertEqual(anon_res.status_code, status.HTTP_401_UNAUTHORIZED)

        self.client.force_authenticate(user=self.regular_user)
        user_res = self.client.get(actions_url)
        self.assertEqual(user_res.status_code, status.HTTP_403_FORBIDDEN)


class ListingModerationRuleTests(TestCase):
    """Yangi e'lon yaratilganda moderation_status va moderated_at qoidalari testlari."""

    def setUp(self):
        self.client = APIClient()
        self.city = City.objects.create(name="Toshkent", slug="toshkent-mod")
        self.unverified_user = User.objects.create_user(
            email="unverified_rule@sherik.uz",
            password="StrongPassword123!",
            first_name="Unverified",
            is_verified=False,
        )
        self.verified_user = User.objects.create_user(
            email="verified_rule@sherik.uz",
            password="StrongPassword123!",
            first_name="Verified",
            is_verified=True,
        )

    def test_model_creation_moderation_rules(self):
        """Tasdiqlanmagan user e'loni pending (moderated_at=None), verified userniki approved va moderated_at to'la."""
        unverified_listing = Listing.objects.create(
            author=self.unverified_user,
            title="Oddiy user e'loni",
            description="Tavsif",
            city=self.city,
            price=200,
        )
        self.assertEqual(unverified_listing.moderation_status, Listing.ModerationStatus.PENDING)
        self.assertIsNone(unverified_listing.moderated_at)

        verified_listing = Listing.objects.create(
            author=self.verified_user,
            title="Verified user e'loni",
            description="Tavsif",
            city=self.city,
            price=300,
        )
        self.assertEqual(verified_listing.moderation_status, Listing.ModerationStatus.APPROVED)
        self.assertIsNotNone(verified_listing.moderated_at)

    def test_api_creation_moderation_rules(self):
        """API orqali yaratilgan e'lon ham unverified=pending / verified=approved+moderated_at qoidasiga amal qiladi."""
        create_url = reverse('listings:list_create')
        payload = {
            'title': "API orqali e'lon",
            'description': "Batafsil tavsif matni",
            'listing_type': 'have_room',
            'city_id': self.city.id,
            'price': 250,
            'capacity': 1,
            'gender_preference': 'any',
        }

        # 1. Tasdiqlanmagan user API orqali
        self.client.force_authenticate(user=self.unverified_user)
        res_unverified = self.client.post(create_url, payload)
        self.assertEqual(res_unverified.status_code, status.HTTP_201_CREATED)
        self.assertEqual(res_unverified.data['moderation_status'], Listing.ModerationStatus.PENDING)
        obj_unverified = Listing.objects.get(id=res_unverified.data['id'])
        self.assertEqual(obj_unverified.moderation_status, Listing.ModerationStatus.PENDING)
        self.assertIsNone(obj_unverified.moderated_at)

        # 2. Tasdiqlangan user API orqali
        self.client.force_authenticate(user=self.verified_user)
        res_verified = self.client.post(create_url, payload)
        self.assertEqual(res_verified.status_code, status.HTTP_201_CREATED)
        self.assertEqual(res_verified.data['moderation_status'], Listing.ModerationStatus.APPROVED)
        obj_verified = Listing.objects.get(id=res_verified.data['id'])
        self.assertEqual(obj_verified.moderation_status, Listing.ModerationStatus.APPROVED)
        self.assertIsNotNone(obj_verified.moderated_at)


class AdminAccessRecoveryTests(TestCase):
    """Admin superuser va @id_441 bloklanmasligi hamda faollashuvi testlari."""

    def test_ensure_default_admin_access_unblocks_existing_admin(self):
        admin_user = User.objects.create_user(
            email='admin@sherik.uz',
            password='OldPassword123!',
            first_name='Admin',
            is_active=False,
            is_staff=False,
            is_superuser=False,
        )
        from users.services import ensure_default_admin_access

        with patch.dict('os.environ', {'ADMIN_PASSWORD': 'SherikAdmin2026!Secure'}, clear=False):
            restored, created, used_env = ensure_default_admin_access()

        self.assertFalse(created)
        self.assertTrue(used_env)
        admin_user.refresh_from_db()
        self.assertEqual(restored.id, admin_user.id)
        self.assertTrue(admin_user.is_active)
        self.assertTrue(admin_user.is_staff)
        self.assertTrue(admin_user.is_superuser)
        self.assertTrue(admin_user.check_password('SherikAdmin2026!Secure'))

    def test_closed_test_access_rules_preserve_admin_and_promote_id441(self):
        from users.services import apply_closed_test_access_rules

        admin_user = User.objects.create_superuser(
            email='admin@sherik.uz',
            password='SherikAdmin2026!Secure',
            first_name='Admin',
            is_active=False,
        )
        owner_tg = User.objects.create_user(
            email='tg_999@sherik.uz',
            password='StrongPassword123!',
            first_name='Owner',
            telegram_username='@id_441',
            is_active=False,
        )
        other_user = User.objects.create_user(
            email='other@example.com',
            password='StrongPassword123!',
            first_name='Other',
            telegram_username='@someone_else',
            is_active=True,
        )

        stats = apply_closed_test_access_rules()
        admin_user.refresh_from_db()
        owner_tg.refresh_from_db()
        other_user.refresh_from_db()

        self.assertTrue(admin_user.is_active)
        self.assertTrue(owner_tg.is_active)
        self.assertTrue(owner_tg.is_staff)
        self.assertTrue(owner_tg.is_superuser)
        self.assertFalse(other_user.is_active)
        self.assertEqual(stats['kept'], 2)
        self.assertEqual(stats['blocked'], 1)


class DjangoAdminDashboardTests(TestCase):
    """Django Admin bosh sahifasi (kontrast, kartalar, 5 talik navbat, grafik, menyu, audit)."""

    def setUp(self):
        self.city = City.objects.create(name="Toshkent", slug="toshkent-dash")
        self.superuser = User.objects.create_superuser(
            email="dash_super@sherik.uz",
            password="AdminPassword123!",
            first_name="DashSuper",
        )
        self.verified_user = User.objects.create_user(
            email="verified_dash@example.com",
            password="StrongPassword123!",
            first_name="Verified",
            is_verified=True,
        )
        self.plain_user = User.objects.create_user(
            email="plain_dash@example.com",
            password="StrongPassword123!",
            first_name="Plain",
            is_verified=False,
        )
        self.readonly_staff = User.objects.create_user(
            email="readonly_staff@sherik.uz",
            password="AdminPassword123!",
            first_name="ReadOnly",
            is_staff=True,
        )

        # 6 ta kutilayotgan e'lon (oxirgi 5 tasi dashboardda ko'rinishi kerak)
        self.pending_listings = [
            Listing.objects.create(
                author=self.plain_user,
                title=f"Pending e'lon #{idx}",
                description="Batafsil tavsif",
                city=self.city,
                price=100 + idx,
                moderation_status=Listing.ModerationStatus.PENDING,
            )
            for idx in range(1, 7)
        ]
        self.active_listing = Listing.objects.create(
            author=self.verified_user,
            title="Faol tasdiqlangan e'lon",
            description="Batafsil tavsif",
            city=self.city,
            price=220,
            status=Listing.Status.ACTIVE,
            moderation_status=Listing.ModerationStatus.APPROVED,
        )
        self.reported_listing = Listing.objects.create(
            author=self.verified_user,
            title="Shikoyat qilingan e'lon",
            description="Batafsil tavsif",
            city=self.city,
            price=250,
            status=Listing.Status.ACTIVE,
            moderation_status=Listing.ModerationStatus.APPROVED,
        )

        # 6 ta yangi shikoyat (oxirgi 5 tasi dashboardda ko'rinishi kerak)
        self.reports = [
            Report.objects.create(
                reporter=self.plain_user,
                reported_listing=self.reported_listing,
                reason=f"Shikoyat sababi #{idx}",
                status=Report.Status.NEW,
            )
            for idx in range(1, 7)
        ]

    def test_dashboard_context_css_vars_chart_cards_and_grouped_menu(self):
        self.client.force_login(self.superuser)
        admin_url = reverse('admin:index')
        response = self.client.get(admin_url)
        self.assertEqual(response.status_code, 200)
        html = response.content.decode('utf-8')

        # 1. CSS variables ishlatilgan, CDN yo'q, lokal Chart.js ulangan
        self.assertIn('var(--body-fg)', html)
        self.assertIn('var(--darkened-bg)', html)
        self.assertIn('var(--border-color)', html)
        self.assertIn('admin/js/chart.umd.min.js', html)
        self.assertNotIn('cdn.jsdelivr.net', html)

        # 2 & 5. Foydalanuvchilar kartasida verified/total foizi bor, bloklangan xavf belgisi yo'q
        self.assertIn("Tasdiqlangan: 2 / 4 (50%)", html)
        self.assertNotIn("bloklangan", html)

        # 2. Har bir KPI karta linki haqiqiy filtrlangan admin ro'yxatiga o'tadi (xatosiz 200)
        for card in response.context['kpi_cards']:
            link_resp = self.client.get(card['url'], follow=True)
            self.assertEqual(link_resp.status_code, 200)
            self.assertNotIn('?e=1', link_resp.request['QUERY_STRING'])

        # 3. Har ikki navbat oxirgi 5 ta bilan cheklangan
        self.assertEqual(len(response.context['pending_items']), 5)
        self.assertEqual(len(response.context['new_report_items']), 5)

        # 4. 30 kunlik grafik ma'lumotlari mavjud
        chart_payload = response.context['chart_payload']
        self.assertEqual(len(chart_payload['labels']), 30)
        self.assertEqual(len(chart_payload['users']), 30)
        self.assertEqual(len(chart_payload['listings']), 30)
        self.assertGreaterEqual(sum(chart_payload['users']), 4)
        self.assertGreaterEqual(sum(chart_payload['listings']), 8)

        # 6. Menyu guruhlari
        group_names = [app['name'] for app in response.context['app_list']]
        self.assertEqual(group_names, ['Moderatsiya', 'Foydalanuvchilar', 'Boshqa'])

    def test_dashboard_quick_actions_delegate_and_write_audit_logs(self):
        from users.models import AdminActionLog

        self.client.force_login(self.superuser)
        admin_url = reverse('admin:index')

        target_approve = self.pending_listings[-1]
        target_reject = self.pending_listings[-2]
        report_hide = self.reports[-1]
        report_dismiss = self.reports[-2]

        r1 = self.client.post(admin_url, {'dashboard_action': 'approve_listing', 'target_id': target_approve.id})
        self.assertEqual(r1.status_code, 302)
        target_approve.refresh_from_db()
        self.assertEqual(target_approve.moderation_status, Listing.ModerationStatus.APPROVED)

        r2 = self.client.post(admin_url, {'dashboard_action': 'reject_listing', 'target_id': target_reject.id})
        self.assertEqual(r2.status_code, 302)
        target_reject.refresh_from_db()
        self.assertEqual(target_reject.moderation_status, Listing.ModerationStatus.REJECTED)

        r3 = self.client.post(admin_url, {'dashboard_action': 'approve_report', 'target_id': report_hide.id})
        self.assertEqual(r3.status_code, 302)
        report_hide.refresh_from_db()
        self.reported_listing.refresh_from_db()
        self.assertEqual(report_hide.status, Report.Status.RESOLVED)
        self.assertEqual(self.reported_listing.status, Listing.Status.CLOSED)

        r4 = self.client.post(admin_url, {'dashboard_action': 'reject_report', 'target_id': report_dismiss.id})
        self.assertEqual(r4.status_code, 302)
        report_dismiss.refresh_from_db()
        self.assertEqual(report_dismiss.status, Report.Status.DISMISSED)

        actions = set(AdminActionLog.objects.values_list('action', flat=True))
        self.assertTrue(
            {'APPROVE_LISTING', 'REJECT_LISTING', 'REPORT_RESOLVE_HIDE_LISTING', 'REPORT_DISMISS'}.issubset(actions)
        )

    def test_dashboard_quick_actions_enforce_change_permissions(self):
        self.client.force_login(self.readonly_staff)
        admin_url = reverse('admin:index')

        res = self.client.post(
            admin_url,
            {'dashboard_action': 'approve_listing', 'target_id': self.pending_listings[0].id},
        )
        self.assertEqual(res.status_code, 403)
        self.pending_listings[0].refresh_from_db()
        self.assertEqual(self.pending_listings[0].moderation_status, Listing.ModerationStatus.PENDING)






