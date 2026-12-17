"""Isolated regressions for account protection, probes and model initialization."""
import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import Mock, patch

from django.contrib.auth import get_user_model
from django.db import OperationalError
from django.test import Client, SimpleTestCase, TestCase, override_settings
from django.utils import timezone
from datetime import timedelta

from vedanta import ai_engine
from vedanta.recovery_models import RecoveryRateLimit


@override_settings(PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'])
class LoginProtectionTests(TestCase):
    def test_user_and_admin_routes_share_attempt_limit(self):
        for index in range(10):
            path = '/login/' if index % 2 else '/admin-login/'
            self.assertEqual(self.client.post(path, {'email': 'unknown@example.invalid', 'password': 'bad'}).status_code, 401)
        for path in ('/login/', '/admin-login/'):
            blocked = self.client.post(path, {'email': 'unknown@example.invalid', 'password': 'bad'})
            self.assertEqual(blocked.status_code, 429)
            self.assertEqual(blocked['Retry-After'], '900')
        self.assertFalse(any('unknown@example.invalid' in key for key in RecoveryRateLimit.objects.values_list('key', flat=True)))

    def test_ip_limit_covers_rotating_account_names_and_expires(self):
        for index in range(30):
            self.assertEqual(self.client.post('/login/', {'email': f'unknown{index}@example.invalid', 'password': 'bad'}).status_code, 401)
        self.assertEqual(self.client.post('/login/', {'email': 'other@example.invalid', 'password': 'bad'}).status_code, 429)
        RecoveryRateLimit.objects.update(expires_at=timezone.now() - timedelta(seconds=1))
        self.assertEqual(self.client.post('/login/', {'email': 'other@example.invalid', 'password': 'bad'}).status_code, 401)

    def test_different_ip_can_authenticate_and_remember_me_still_works(self):
        user = get_user_model().objects.create_user('grower@example.invalid', email='grower@example.invalid', password='Birch!734Quartz')
        for _ in range(10):
            self.client.post('/login/', {'email': user.email, 'password': 'bad'})
        response = Client().post('/login/', {'email': user.email, 'password': 'Birch!734Quartz', 'remember': 'on'}, REMOTE_ADDR='192.0.2.2')
        self.assertEqual(response.status_code, 302)
        self.assertIsNotNone(response.cookies['vedanta_user']['max-age'])


class HealthTests(TestCase):
    def test_health_probe_does_not_load_model_or_read_platform_settings(self):
        with patch.object(ai_engine, 'get_all_ai_models') as models, self.assertNumQueries(1):
            response = self.client.get('/health/')
        models.assert_not_called()
        self.assertEqual(response.json(), {'status': 'ok'})
        self.assertIn('no-store', response['Cache-Control'])
        self.assertEqual(self.client.post('/health/').status_code, 405)

    def test_database_failure_returns_no_internal_details(self):
        with patch('vedanta.health.connection.cursor', side_effect=OperationalError('private connection details')):
            response = self.client.get('/health/')
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json(), {'status': 'unavailable'})


class ModelInitializationTests(SimpleTestCase):
    def test_backend_load_failure_is_not_an_inconclusive_diagnosis(self):
        with patch.dict(os.environ, {'VEDANTA_INFERENCE_BACKEND': 'pytorch'}), patch.object(
                ai_engine, '_LOADED_MODELS_CACHE', None), patch.object(
                ai_engine, 'discover_model_files', return_value=['plant_disease_best.pt']), patch.object(
                ai_engine, 'YOLO', side_effect=ImportError('missing backend')):
            with self.assertRaisesRegex(RuntimeError, 'No inference models'):
                ai_engine.get_all_ai_models()
        self.assertIsNone(ai_engine._LOADED_MODELS_CACHE)

    def test_concurrent_initial_scans_share_one_detector(self):
        barrier = threading.Barrier(4)
        detector = object()
        def construct(*args):
            time.sleep(0.03)
            return detector
        def load():
            barrier.wait(timeout=5)
            return ai_engine.get_all_ai_models()
        with patch.dict(os.environ, {'VEDANTA_INFERENCE_BACKEND': 'onnx'}), patch.object(
                ai_engine, '_LOADED_MODELS_CACHE', None), patch('vedanta.onnx_detector.ONNXDetector', side_effect=construct) as factory:
            with ThreadPoolExecutor(max_workers=4) as pool:
                results = list(pool.map(lambda _: load(), range(4)))
        factory.assert_called_once()
        self.assertTrue(all(value is results[0] for value in results))
        self.assertIs(results[0][0]['model'], detector)
