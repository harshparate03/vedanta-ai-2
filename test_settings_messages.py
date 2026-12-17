"""Settings confirmations stay with the form that was submitted."""
from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from vedanta.models import UserPreferences


@override_settings(PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'])
class SettingsMessageTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user('settings-grower', password='Initial!73')
        self.client.force_login(self.user)

    def card(self, response, section):
        return response.content.decode().split(f'id="{section}"', 1)[1].split('</section>', 1)[0]

    def test_privacy_confirmation_is_only_in_privacy_card_for_both_choices(self):
        for retain in (False, True):
            with self.subTest(retain=retain):
                data = {'action': 'privacy', **({'retain_images': 'on'} if retain else {})}
                response = self.client.post('/user/settings/', data, follow=True)
                self.assertEqual(response.redirect_chain, [('/user/settings/#privacy', 302)])
                message = 'Scan saving preference saved.'
                self.assertContains(response, message, count=1)
                self.assertIn(message, self.card(response, 'privacy'))
                self.assertNotIn(message, self.card(response, 'change-password'))
                self.assertEqual(UserPreferences.objects.get(user=self.user).retain_images, retain)
                self.user.refresh_from_db()
                self.assertTrue(self.user.check_password('Initial!73'))

    def test_password_confirmation_is_only_in_password_card(self):
        response = self.client.post('/user/settings/', {'old_password': 'Initial!73',
            'new_password1': 'Birch!734Quartz', 'new_password2': 'Birch!734Quartz'}, follow=True)
        self.assertEqual(response.redirect_chain, [('/user/settings/#change-password', 302)])
        message = 'Your password has been updated successfully.'
        self.assertContains(response, message, count=1)
        self.assertIn(message, self.card(response, 'change-password'))
        self.assertNotIn(message, self.card(response, 'privacy'))
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password('Birch!734Quartz'))
