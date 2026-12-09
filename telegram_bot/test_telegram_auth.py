"""
Telegram Bot Authentication Tests

Telegram bot'ning test rejimi va foydalanuvchi ruxsat tekshiruvi uchun testlar.
"""

import os
import unittest
from unittest.mock import Mock, patch
from telebot import types

# Bot'ning is_allowed_user funksiyasini test qilish uchun
# Avval import qilishimiz kerak, lekin bot'ni mock qilamiz


class TestTelegramTestMode(unittest.TestCase):
    """Telegram bot test rejimi va ruxsat tekshiruvi."""
    
    def setUp(self):
        """Test setup: environment'ni sozla."""
        # Asl environment'ni saqla
        self.original_test_mode = os.environ.get('TELEGRAM_TEST_MODE')
        self.original_test_id = os.environ.get('TELEGRAM_TEST_ID')
    
    def tearDown(self):
        """Test cleanup: environment'ni qayta sozla."""
        if self.original_test_mode is not None:
            os.environ['TELEGRAM_TEST_MODE'] = self.original_test_mode
        else:
            os.environ.pop('TELEGRAM_TEST_MODE', None)
        
        if self.original_test_id is not None:
            os.environ['TELEGRAM_TEST_ID'] = self.original_test_id
        else:
            os.environ.pop('TELEGRAM_TEST_ID', None)
    
    def _get_is_allowed_user_function(self):
        """is_allowed_user funksiyasini olish (import'dan keyin)."""
        # Har safar import qilamiz (yangi settings'lar bilan)
        import importlib
        import sys
        
        if 'telegram_bot.bot' in sys.modules:
            importlib.reload(sys.modules['telegram_bot.bot'])
        
        from telegram_bot.bot import is_allowed_user
        return is_allowed_user
    
    def test_production_mode_allows_all_users(self):
        """Production rejimida (TEST_MODE=False) barcha foydalanuvchilar ruxsatli."""
        os.environ['TELEGRAM_TEST_MODE'] = 'False'
        
        is_allowed_user = self._get_is_allowed_user_function()
        
        # Har qanday username ruxsatli
        user1 = Mock(username='test_user')
        user2 = Mock(username='another_user')
        user3 = Mock(username='id_441')
        
        self.assertTrue(is_allowed_user(user1))
        self.assertTrue(is_allowed_user(user2))
        self.assertTrue(is_allowed_user(user3))
    
    def test_test_mode_only_allows_test_id(self):
        """Test rejimida (TEST_MODE=True) faqat TELEGRAM_TEST_ID ruxsatli."""
        os.environ['TELEGRAM_TEST_MODE'] = 'True'
        os.environ['TELEGRAM_TEST_ID'] = 'id_441'
        
        is_allowed_user = self._get_is_allowed_user_function()
        
        # Faqat test ID ruxsatli
        test_user = Mock(username='id_441')
        other_user = Mock(username='other_user')
        
        self.assertTrue(is_allowed_user(test_user))
        self.assertFalse(is_allowed_user(other_user))
    
    def test_test_mode_username_case_insensitive(self):
        """Username tekshiruvi case-insensitive bo'lishi kerak."""
        os.environ['TELEGRAM_TEST_MODE'] = 'True'
        os.environ['TELEGRAM_TEST_ID'] = 'id_441'
        
        is_allowed_user = self._get_is_allowed_user_function()
        
        # Turli case'lar
        user_lower = Mock(username='id_441')
        user_upper = Mock(username='ID_441')
        user_at_prefix = Mock(username='@id_441')
        user_at_upper = Mock(username='@ID_441')
        
        self.assertTrue(is_allowed_user(user_lower))
        self.assertTrue(is_allowed_user(user_upper))
        self.assertTrue(is_allowed_user(user_at_prefix))
        self.assertTrue(is_allowed_user(user_at_upper))
    
    def test_test_mode_with_custom_test_id(self):
        """Test rejimida custom TELEGRAM_TEST_ID'ni ishlatish."""
        os.environ['TELEGRAM_TEST_MODE'] = 'True'
        os.environ['TELEGRAM_TEST_ID'] = 'my_test_user'
        
        is_allowed_user = self._get_is_allowed_user_function()
        
        allowed_user = Mock(username='my_test_user')
        disallowed_user = Mock(username='id_441')
        
        self.assertTrue(is_allowed_user(allowed_user))
        self.assertFalse(is_allowed_user(disallowed_user))
    
    def test_username_with_at_symbol(self):
        """Username @ symbol bilan kirilsa tekshirish."""
        os.environ['TELEGRAM_TEST_MODE'] = 'True'
        os.environ['TELEGRAM_TEST_ID'] = '@id_441'
        
        is_allowed_user = self._get_is_allowed_user_function()
        
        user = Mock(username='id_441')
        self.assertTrue(is_allowed_user(user))
    
    def test_missing_username_attribute(self):
        """Username atributti yo'q bo'lsa tekshirish."""
        os.environ['TELEGRAM_TEST_MODE'] = 'True'
        os.environ['TELEGRAM_TEST_ID'] = 'id_441'
        
        is_allowed_user = self._get_is_allowed_user_function()
        
        user = Mock(spec=[])  # Username atributti yo'q
        self.assertFalse(is_allowed_user(user))
    
    def test_default_test_id_when_env_not_set(self):
        """TELEGRAM_TEST_ID'ni set qilmasa default 'id_441' ishlatiladi."""
        os.environ['TELEGRAM_TEST_MODE'] = 'True'
        os.environ.pop('TELEGRAM_TEST_ID', None)  # Remove if exists
        
        is_allowed_user = self._get_is_allowed_user_function()
        
        allowed_user = Mock(username='id_441')
        disallowed_user = Mock(username='other_user')
        
        self.assertTrue(is_allowed_user(allowed_user))
        self.assertFalse(is_allowed_user(disallowed_user))

    def test_default_mode_allows_all_users_when_env_not_set(self):
        """TELEGRAM_TEST_MODE o'rnatilmasa default barcha foydalanuvchilar ruxsatli."""
        os.environ.pop('TELEGRAM_TEST_MODE', None)
        is_allowed_user = self._get_is_allowed_user_function()

        self.assertTrue(is_allowed_user(Mock(username='ordinary_user')))
        self.assertTrue(is_allowed_user(Mock(username='')))
        self.assertTrue(is_allowed_user(Mock(spec=[])))
        self.assertTrue(is_allowed_user(Mock(username='id_441')))

    def test_main_menu_keyboard_and_command_handlers_enabled(self):
        """Bot asosiy menyusida bot ichidagi e'lon joylash va ko'rish tugmalari bor, buyruqlar bloklanmagan."""
        os.environ.pop('TELEGRAM_TEST_MODE', None)
        import importlib
        import sys

        if 'telegram_bot.bot' in sys.modules:
            importlib.reload(sys.modules['telegram_bot.bot'])

        from telegram_bot import bot as tg_bot

        markup = tg_bot.get_main_menu_keyboard()
        buttons = [btn for row in markup.keyboard for btn in row]
        callbacks = {btn.callback_data for btn in buttons if btn.callback_data}
        webapps = [btn.web_app.url for btn in buttons if btn.web_app]

        self.assertIn('btn_new_listing', callbacks)
        self.assertIn('btn_browse_listings', callbacks)
        self.assertIn('btn_my_listings', callbacks)
        self.assertIn('btn_help', callbacks)
        self.assertTrue(webapps)

        handler_names = [h['function'].__name__ for h in tg_bot.bot.message_handlers]
        self.assertIn('start_new_listing', handler_names)
        self.assertIn('handle_browse_listings', handler_names)
        self.assertIn('handle_help', handler_names)
        self.assertIn('handle_fallback_message', handler_names)
        self.assertGreater(
            handler_names.index('handle_fallback_message'),
            handler_names.index('start_new_listing'),
        )

    def test_have_room_wizard_collects_rooms_and_floors(self):
        """have_room turi uchun xonalar soni, qavat va bino qavatliligi saqlanadi."""
        import importlib
        import sys

        if 'telegram_bot.bot' in sys.modules:
            importlib.reload(sys.modules['telegram_bot.bot'])

        from telegram_bot import bot as tg_bot

        user = Mock(id=555001, first_name='Test', last_name='', username='test_user')
        draft = tg_bot.init_user_draft(user)
        draft['listing_type'] = 'have_room'
        draft['capacity'] = 1

        with patch.object(tg_bot.bot, 'edit_message_text'), patch.object(tg_bot.bot, 'send_message'):
            tg_bot.handle_residents_choice(Mock(from_user=user, data='wiz_tot_3', id='c1', message=Mock(chat=Mock(id=555001), message_id=10)))
            tg_bot.handle_rooms_choice(Mock(from_user=user, data='wiz_rooms_3', id='c2', message=Mock(chat=Mock(id=555001), message_id=10)))
            tg_bot.handle_floor_choice(Mock(from_user=user, data='wiz_floor_4', id='c3', message=Mock(chat=Mock(id=555001), message_id=10)))
            tg_bot.handle_total_floors_choice(Mock(from_user=user, data='wiz_tfloors_9', id='c4', message=Mock(chat=Mock(id=555001), message_id=10)))

        self.assertEqual(tg_bot.user_drafts[555001]['total_residents'], 3)
        self.assertEqual(tg_bot.user_drafts[555001]['rooms_count'], 3)
        self.assertEqual(tg_bot.user_drafts[555001]['floor'], 4)
        self.assertEqual(tg_bot.user_drafts[555001]['total_floors'], 9)
        tg_bot.user_drafts.pop(555001, None)


if __name__ == '__main__':
    unittest.main()
