import os
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'vedanta.qa_settings')
import django
django.setup()
from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from vedanta.interface_translations import TEXT


@override_settings(PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'])
class RegistrationFeedbackTests(TestCase):
    def data(self, **changes):
        data = dict(name='Leaf Grower', email='registration-qa@example.com', password='Blue!7xy',
                    confirm_password='Blue!7xy', terms='on')
        data.update(changes)
        return data

    def test_bug012_and_bug013_specific_feedback_in_all_languages(self):
        for language, index in [('en', None), ('hi', 0), ('gu', 1)]:
            with self.subTest(language=language):
                self.client.cookies['vedanta_language'] = language
                page = self.client.get('/register/')
                for message in ['Passwords do not match.', 'Please enter a valid email address.']:
                    self.assertContains(page, message if index is None else TEXT[message][index])
                mismatch = self.client.post('/register/', self.data(confirm_password='Different!'))
                email = self.client.post('/register/', self.data(email='not-an-email'))
                self.assertContains(mismatch, 'Passwords do not match.' if index is None else TEXT['Passwords do not match.'][index], status_code=400)
                self.assertContains(email, 'Please enter a valid email address.' if index is None else TEXT['Please enter a valid email address.'][index], status_code=400)
                self.assertFalse(get_user_model().objects.exists())

    def test_oversized_name_is_rejected_before_creating_account(self):
        for name in ['A' * 151, 'Leaf ' + 'B' * 151]:
            with self.subTest(part_length=151):
                self.assertEqual(self.client.post('/register/', self.data(name=name)).status_code, 400)
                self.assertFalse(get_user_model().objects.exists())

    def test_name_parts_at_database_limit_are_accepted(self):
        response = self.client.post('/register/', self.data(name='A' * 150 + ' ' + 'B' * 150))
        self.assertEqual(response.status_code, 302)
        user = get_user_model().objects.get()
        self.assertEqual((len(user.first_name), len(user.last_name)), (150, 150))

    def test_profile_name_limits_preserve_existing_account(self):
        from vedanta.regions import DEFAULT_GROWING_REGION
        user = get_user_model().objects.create_user('profile@example.com', email='profile@example.com', first_name='Leaf')
        self.client.force_login(user)
        response = self.client.post('/user/profile/', {'first_name': 'A' * 151, 'last_name': 'Grower',
            'email': user.email, 'region': DEFAULT_GROWING_REGION})
        self.assertEqual(response.status_code, 400)
        user.refresh_from_db()
        self.assertEqual(user.first_name, 'Leaf')
