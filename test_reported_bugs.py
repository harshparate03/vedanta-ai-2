"""Regression coverage for the eleven reported defects; isolated DBs only."""
import importlib
import os
import subprocess
import sys
from pathlib import Path

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'vedanta.qa_settings')
import django
django.setup()
from django.contrib.auth import get_user_model
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.db.migrations.recorder import MigrationRecorder
from django.test import Client, SimpleTestCase, TestCase, override_settings
from django.utils import translation
from vedanta import reports


@override_settings(PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'])
class RegistrationRegressionTests(TestCase):
    def data(self, **overrides):
        data = dict(name='Leaf Grower', email='qa@example.com', password='Blue!7xy',
                    confirm_password='Blue!7xy', terms='on')
        data.update(overrides)
        return data

    def test_bug001_invalid_email_is_400_without_account(self):
        for email in ['invalid', 'a@', '@example.com', 'a' * 151 + '@example.com']:
            with self.subTest(email=email):
                response = self.client.post('/register/', self.data(email=email))
                self.assertEqual(response.status_code, 400)
        self.assertFalse(get_user_model().objects.exists())

    def test_bug002_consent_must_be_explicit(self):
        for value in ['', 'off', 'false', 'true']:
            self.assertEqual(self.client.post('/register/', self.data(terms=value)).status_code, 400)
        self.assertFalse(get_user_model().objects.exists())
        self.assertEqual(self.client.post('/register/', self.data()).status_code, 302)

    def test_bug005_missing_mismatched_and_weak_passwords(self):
        for overrides in [dict(confirm_password=''), dict(confirm_password='Different!72'),
                          dict(password='weak', confirm_password='weak')]:
            self.assertEqual(self.client.post('/register/', self.data(**overrides)).status_code, 400)
        self.assertFalse(get_user_model().objects.exists())

    def test_bug004_login_session_expiry_tracks_remember_checkbox(self):
        user = get_user_model().objects.create_user('qa@example.com', email='qa@example.com', password='Blue!7xy')
        for remembered in [False, True]:
            self.client.logout()
            data = dict(email=user.email, password='Blue!7xy')
            if remembered:
                data['remember'] = 'on'
            response = self.client.post('/login/', data)
            self.assertEqual(response.status_code, 302)
            self.assertEqual(self.client.session.get_expire_at_browser_close(), not remembered)
            self.assertEqual(bool(response.cookies['sessionid']['max-age']), remembered)
            self.assertEqual(bool(response.cookies['vedanta_user']['max-age']), remembered)

    def test_bug003_invalid_scan_ids_never_raise_500(self):
        self.client.force_login(get_user_model().objects.create_user('scan-owner'))
        for value in ['abc', '-1', '0', '1.5', '999999999999999999999999999', '١']:
            with self.subTest(value=value):
                self.assertEqual(self.client.get('/user/result/', {'session_id': value}).status_code, 404)

    def test_bug008_logout_requires_post_and_csrf_for_user_and_admin(self):
        for staff in [False, True]:
            user = get_user_model().objects.create_user('logout-' + str(staff), is_staff=staff)
            for path in ['/logout/', '/admin/logout/']:
                client = Client(enforce_csrf_checks=True)
                client.force_login(user)
                self.assertEqual(client.get(path).status_code, 405)
                self.assertIn('_auth_user_id', client.session)
                self.assertEqual(client.post(path).status_code, 403)
                # Both login pages render a real CSRF token.
                token_client = Client(enforce_csrf_checks=True)
                token_client.get('/login/')
                token = token_client.cookies['csrftoken'].value
                client.cookies['csrftoken'] = token
                self.assertEqual(client.post(path, {'csrfmiddlewaretoken': token}).status_code, 302)
                self.assertNotIn('_auth_user_id', client.session)

    def test_bug009_already_applied_original_has_no_forward_operations(self):
        recorder = MigrationRecorder(connection)
        original = '0014_remove_adminnotificationreceipt_user_and_more'
        replacement = '0014_sqlite_safe_notification_cleanup'
        recorder.record_applied('vedanta', original)
        recorder.record_unapplied('vedanta', replacement)
        executor = MigrationExecutor(connection)
        self.assertEqual(executor.migration_plan(executor.loader.graph.leaf_nodes()), [])


class PolicyAndPDFRegressions(TestCase):
    def payload(self, text):
        return {'data': dict(disease_name='Leaf spot', species='Tomato', scientific_name='Unknown',
                             confidence_score=80, affected_percentage=10, severity='Unknown'),
                'sections': [('1. Symptoms', [text])], 'image_path': None, 'videos': []}

    def test_bug006_policy_links_resolve_in_three_languages(self):
        for language in ['en', 'hi', 'gu']:
            self.client.cookies['vedanta_language'] = language
            registration = self.client.get('/register/')
            self.assertContains(registration, 'href="/terms/"')
            self.assertContains(registration, 'href="/privacy/"')
            for path in ['/terms/', '/privacy/']:
                response = self.client.get(path)
                self.assertEqual(response.status_code, 200)
                if language != 'en':
                    from vedanta.interface_translations import TEXT
                    key = 'Terms' if path == '/terms/' else 'Privacy policy'
                    self.assertContains(response, TEXT[key][0 if language == 'hi' else 1])

    @override_settings(REPORT_PDF_FONT='')
    def test_bug007_and_bug010_portable_unicode_pdf_and_text_extraction(self):
        import pymupdf
        texts = {'en': 'office affinity efficient flower',
                 'hi': 'पत्तियों पर धब्बे दिखाई देते हैं।',
                 'gu': 'પાંદડા પર ડાઘ દેખાય છે.'}
        for language, text in texts.items():
            with self.subTest(language=language), translation.override(language):
                data = reports.build_pdf(self.payload(text))
                self.assertTrue(data.startswith(b'%PDF-'))
                with pymupdf.open(stream=data, filetype='pdf') as pdf:
                    extracted = ''.join(page.get_text() for page in pdf)
                    self.assertIn(text, extracted)
                    self.assertNotIn('\ufffd', extracted)
                    self.assertNotIn('\ufb03', extracted)
                    self.assertGreater(len(pdf[0].get_pixmap().samples), 1000)

    def test_bug009_fresh_sqlite_migration_chain(self):
        env = os.environ.copy()
        env.update(DJANGO_SETTINGS_MODULE='vedanta.qa_settings', QA_DB_ENGINE='sqlite3')
        result = subprocess.run([sys.executable, 'manage.py', 'migrate', '--noinput'],
                                env=env, capture_output=True, text=True, timeout=90)
        self.assertEqual(result.returncode, 0, result.stderr[-2000:])

    def test_bug010_multipage_indic_text_is_not_duplicated_or_lost(self):
        import pymupdf
        import re
        sentence = 'पत्तियों पर धब्बे दिखाई देते हैं।'
        text = ' '.join([sentence] * 180)
        data = reports.build_pdf(self.payload(text))
        with pymupdf.open(stream=data, filetype='pdf') as pdf:
            self.assertGreater(len(pdf), 1)
            extracted = re.sub(r'\s+', ' ', ' '.join(page.get_text() for page in pdf))
            self.assertEqual(extracted.count('पत्तियों'), 180)
            self.assertEqual(extracted.count('धब्बे'), 180)

    def test_bug011_private_scan_documentation_matches_response_only_behavior(self):
        readme = Path('README.md').read_text(encoding='utf-8')
        self.assertIn('New images, scan results, treatments and reports are not saved', readme)
        self.assertNotIn('diagnosis and AI treatment remain available', readme)
        self.assertContains(self.client.get('/privacy/'), 'current response only')

    def test_bug008_navigation_has_post_forms_without_logout_links(self):
        for path in Path('templates/components').glob('*.html'):
            source = path.read_text(encoding='utf-8')
            self.assertNotIn('href="/logout/"', source, str(path))
            self.assertNotIn('href="/admin/logout/"', source, str(path))
