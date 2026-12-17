"""BUG-014 provider, retry and preservation regressions; no live APIs."""
import io
import json
import os
import ssl
import tempfile
import time
from pathlib import Path
from unittest.mock import Mock, patch
from urllib.error import HTTPError, URLError

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'vedanta.qa_settings')
import django
django.setup()
import numpy as np
from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, TestCase, override_settings
from django.utils import translation
from vedanta import ai_engine
from vedanta.checks import guidance_configuration_check
from vedanta.gemini_client import configuration, generate_content, GeminiError
from vedanta.models import DetectionSession, DetectionResult, PlantSpecies, Disease, Treatment


def response(body):
    return io.BytesIO(json.dumps(body).encode())


def provider_error(code, details=None, retry_after=None):
    headers = {'Retry-After': str(retry_after)} if retry_after is not None else {}
    body = {'error': {'status': 'UNAVAILABLE', 'message': 'private provider diagnostic', 'details': details or []}}
    return HTTPError('https://generativelanguage.googleapis.com', code, 'provider error', headers, response(body))


class GeminiTransportTests(SimpleTestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, {'GEMINI_API_KEY': 'private-test-key',
            'GEMINI_MODEL': 'gemini-3.5-flash-lite', 'GEMINI_MAX_ATTEMPTS': '3', 'GEMINI_TIMEOUT_SECONDS': '12'}))

    def test_config_is_validated_without_exposing_secret(self):
        self.assertNotIn('private-test-key', repr(configuration()))
        for variable, value, expected in [('GEMINI_API_KEY', '', 'missing_api_key'),
                ('GEMINI_MODEL', 'bad/model?key=secret', 'invalid_configuration'),
                ('GEMINI_TIMEOUT_SECONDS', 'nan', 'invalid_configuration'),
                ('GEMINI_MAX_ATTEMPTS', '9', 'invalid_configuration')]:
            with self.subTest(variable=variable), patch.dict(os.environ, {variable: value}):
                with self.assertRaises(GeminiError) as error:
                    configuration()
                self.assertEqual(error.exception.code, expected)
                self.assertNotIn('private-test-key', str(guidance_configuration_check(None)))

    def test_model_prefix_is_normalized(self):
        with patch.dict(os.environ, {'GEMINI_MODEL': 'models/gemini-3.5-flash-lite'}):
            self.assertEqual(configuration().model, 'gemini-3.5-flash-lite')

    def test_permanent_http_errors_are_not_retried(self):
        for status, expected in [(400, 'bad_request'), (401, 'invalid_api_key'), (403, 'access_denied'), (404, 'model_unavailable')]:
            with self.subTest(status=status):
                opener, sleep = Mock(side_effect=provider_error(status)), Mock()
                with self.assertRaises(GeminiError) as error:
                    generate_content({}, opener=opener, sleep=sleep)
                self.assertEqual(error.exception.code, expected)
                self.assertEqual(opener.call_count, 1)
                sleep.assert_not_called()

    def test_google_invalid_key_error_can_use_http400(self):
        details = [{'@type': 'type.googleapis.com/google.rpc.ErrorInfo', 'reason': 'API_KEY_INVALID'}]
        with self.assertRaises(GeminiError) as error:
            generate_content({}, opener=Mock(side_effect=provider_error(400, details)), sleep=Mock())
        self.assertEqual(error.exception.code, 'invalid_api_key')

    def test_expired_credentials_are_not_retried(self):
        details = [{'@type': 'type.googleapis.com/google.rpc.ErrorInfo', 'reason': 'API_KEY_EXPIRED'}]
        opener, sleep = Mock(side_effect=provider_error(400, details)), Mock()
        with self.assertRaises(GeminiError) as error:
            generate_content({}, opener=opener, sleep=sleep)
        self.assertEqual(error.exception.code, 'invalid_api_key')
        opener.assert_called_once()
        sleep.assert_not_called()

    def test_transient_http_errors_retry_and_recover(self):
        for status in [408, 429, 500, 502, 503, 504]:
            with self.subTest(status=status):
                opener = Mock(side_effect=[provider_error(status), response({'candidates': []})])
                sleep = Mock()
                self.assertEqual(generate_content({}, opener=opener, sleep=sleep), {'candidates': []})
                self.assertEqual(opener.call_count, 2)
                sleep.assert_called_once_with(1)

    def test_exhaustion_uses_bounded_exponential_backoff(self):
        opener = Mock(side_effect=[provider_error(503) for _ in range(3)])
        sleep = Mock()
        with self.assertRaises(GeminiError) as error:
            generate_content({}, opener=opener, sleep=sleep)
        self.assertEqual(error.exception.attempts, 3)
        self.assertEqual([call.args[0] for call in sleep.call_args_list], [1, 2])

    def test_retry_after_and_hard_quota_do_not_hammer_provider(self):
        quota = [{'@type': 'type.googleapis.com/google.rpc.QuotaFailure',
                  'violations': [{'quotaId': 'GenerateRequestsPerDayPerProject', 'quotaValue': '0'}]}]
        for error in [provider_error(429, retry_after=120), provider_error(429, quota)]:
            opener, sleep = Mock(side_effect=error), Mock()
            with self.assertRaises(GeminiError):
                generate_content({}, opener=opener, sleep=sleep)
            self.assertEqual(opener.call_count, 1)
            sleep.assert_not_called()

    def test_network_failure_recovers_but_tls_failure_is_not_retried(self):
        opener = Mock(side_effect=[URLError('temporary network failure'), response({})])
        self.assertEqual(generate_content({}, opener=opener, sleep=Mock()), {})
        opener = Mock(side_effect=URLError(ssl.SSLCertVerificationError('untrusted')))
        with self.assertRaises(GeminiError) as error:
            generate_content({}, opener=opener, sleep=Mock())
        self.assertEqual(error.exception.code, 'tls_verification_failed')
        self.assertEqual(opener.call_count, 1)

    def test_total_request_deadline_is_bounded(self):
        opener = Mock(side_effect=provider_error(503))
        sleep = Mock()
        with self.assertRaises(GeminiError):
            generate_content({}, opener=opener, sleep=sleep, clock=Mock(side_effect=[0, 0, 39]))
        sleep.assert_not_called()
        self.assertLessEqual(opener.call_args.kwargs['timeout'], 20)

    def test_application_guide_schema_and_validated_provider_fields(self):
        guidance = dict(scientific_name='Unknown condition', severity='Unknown', category='Inconclusive',
            symptoms=[], causes=[], prevention=[], organic_treatment='No disease-specific advice available.',
            chemical_treatment='Do not apply chemicals without diagnosis.', fertilizer='Assess soil needs.',
            application_guide='Seek local assessment before treatment.')
        opener = Mock(return_value=response({'candidates': [{'finishReason': 'STOP', 'content': {
            'parts': [{'text': json.dumps({**guidance, 'disease_name': 'Untrusted replacement'})}]}}]}))
        with patch.object(ai_engine, 'urlopen', opener):
            generated, source, error = ai_engine.get_image_guidance(np.zeros((20, 20, 3), dtype=np.uint8), [], 'Inconclusive', 'Tomato')
        self.assertEqual(source, 'gemini_vision')
        self.assertIsNone(error)
        self.assertEqual(generated['disease_name'], 'Inconclusive')
        self.assertEqual(generated['application_guide'], guidance['application_guide'])
        payload = json.loads(opener.call_args.args[0].data)
        self.assertIn('application_guide', payload['generationConfig']['responseSchema']['required'])

    def test_error_logging_never_exposes_key_or_provider_body(self):
        with patch.object(ai_engine, 'urlopen', side_effect=provider_error(401)), self.assertLogs('vedanta.ai_engine', 'WARNING') as logs:
            data, source, code = ai_engine.get_image_guidance(np.zeros((20, 20, 3), dtype=np.uint8), [], 'Known label', 'Tomato')
        self.assertEqual(code, 'invalid_api_key')
        self.assertEqual(data['disease_name'], 'Known label')
        self.assertEqual(data['symptoms'], [])
        self.assertNotIn('private-test-key', str(logs.output))
        self.assertNotIn('private provider diagnostic', str(logs.output))

    def test_malformed_or_truncated_response_is_not_invented(self):
        for body in [{}, {'candidates': []}, {'candidates': [None]},
                     {'candidates': [{'content': {'parts': [None]}}]},
                     {'candidates': [{'content': {'parts': ['invalid']}}]},
                     {'candidates': [{'finishReason': 'MAX_TOKENS'}]}]:
            with patch.object(ai_engine, 'urlopen', return_value=response(body)):
                data, source, error = ai_engine.get_image_guidance(np.zeros((20, 20, 3), dtype=np.uint8), [], 'Known label', 'Tomato')
            self.assertEqual((source, error), ('unavailable', 'invalid_response'))
            self.assertEqual(data['symptoms'], [])

    def test_synchronous_private_analysis_carries_application_guide(self):
        from PIL import Image
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'leaf.jpg'
            Image.new('RGB', (30, 30)).save(path)
            guidance = ai_engine.unavailable_guidance('Inconclusive', 'Crop')
            guidance['application_guide'] = 'Provider application instructions'
            with patch.object(ai_engine, 'get_all_ai_models', return_value=[]), patch.object(
                    ai_engine, 'get_image_guidance', return_value=(guidance, 'gemini_vision', None)):
                result = ai_engine.analyze_plant_leaf_image(path, artifact_dir=folder)
            self.assertEqual(result['application_guide'], guidance['application_guide'])


@override_settings(PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'])
class SavedGuidanceRetryTests(TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.enterContext(override_settings(PRIVATE_UPLOAD_ROOT=Path(self.temp.name)))
        self.user = get_user_model().objects.create_user('guidance-owner')
        self.client.force_login(self.user)
        species = PlantSpecies.objects.create(common_name='Tomato')
        self.disease = Disease.objects.create(species=species, disease_name='Leaf spot', symptoms='')
        scan = DetectionSession.objects.create(user=self.user, image_path='/scan-images/annotated/sample.png')
        data = {'disease_name': 'Leaf spot', 'species': 'Tomato', 'guidance_source': 'pending',
                'original_image_path': '/scan-images/original/sample.png', 'annotated_image_path': scan.image_path,
                'bounding_boxes': [], 'confidence_score': 81.5, 'affected_percentage': 12}
        self.result = DetectionResult.objects.create(session=scan, disease=self.disease, confidence_score=81.5,
                                                    affected_percentage=12, analysis_json=data)
        from PIL import Image
        path = Path(self.temp.name) / 'original/sample.png'
        path.parent.mkdir()
        Image.new('RGB', (30, 30), (20, 100, 30)).save(path)
        self.url = f'/user/result/{scan.pk}/guidance/'

    def test_reload_restores_remaining_cooldown(self):
        self.result.analysis_json.update(guidance_source='unavailable', guidance_next_attempt_at=1120)
        self.result.save(update_fields=['analysis_json'])
        with patch('vedanta.views.time.time', return_value=1000):
            page = self.client.get(f'/user/result/?session_id={self.result.session_id}')
        self.assertEqual(page.context['guidance_retry_after'], 120)
        self.assertContains(page, 'guidanceRetryAfter')

    def test_fractional_remaining_cooldown_cannot_call_provider_early(self):
        self.result.analysis_json.update(guidance_source='unavailable', guidance_next_attempt_at=1000.5)
        self.result.save(update_fields=['analysis_json'])
        with patch('vedanta.views.time.time', return_value=1000), patch('vedanta.views.get_image_guidance') as provider:
            response = self.client.post(self.url)
        self.assertEqual(response.status_code, 429)
        self.assertEqual(response.json()['retry_after'], 1)
        provider.assert_not_called()

    def test_temporary_failure_preserves_diagnosis_then_retry_saves_care(self):
        fallback = ai_engine.unavailable_guidance('Leaf spot', 'Tomato')
        with patch('vedanta.views.get_image_guidance', return_value=(fallback, 'unavailable', 'gemini_http_503')):
            failed = self.client.post(self.url)
        self.assertEqual(failed.status_code, 200)
        self.result.refresh_from_db()
        self.assertEqual(self.result.confidence_score, 81.5)
        self.assertEqual(self.result.disease_id, self.disease.pk)
        self.assertEqual(self.result.analysis_json['bounding_boxes'], [])
        self.assertFalse(Treatment.objects.exists())
        with patch('vedanta.views.get_image_guidance') as provider:
            self.assertEqual(self.client.post(self.url).status_code, 429)
        provider.assert_not_called()
        data = self.result.analysis_json
        data['guidance_next_attempt_at'] = 0
        self.result.save(update_fields=['analysis_json'])
        guidance = {**fallback, 'application_guide': 'Provider application instructions', 'organic_treatment': 'Provider advice', 'severity': 'Low'}
        with patch('vedanta.views.get_image_guidance', return_value=(guidance, 'gemini_vision', None)):
            success = self.client.post(self.url)
        self.assertEqual(success.status_code, 200)
        self.assertIn('Provider application instructions', success.json()['html'])
        self.assertEqual(Treatment.objects.get(result=self.result).response_json['application_guide'], guidance['application_guide'])
        with patch('vedanta.views.get_image_guidance') as provider:
            self.assertEqual(self.client.post(self.url).status_code, 200)
        provider.assert_not_called()
        self.assertEqual(Treatment.objects.count(), 1)

    def test_missing_original_does_not_call_provider_or_offer_retry(self):
        (Path(self.temp.name) / 'original/sample.png').unlink()
        with patch('vedanta.views.get_image_guidance') as provider:
            response = self.client.post(self.url)
        provider.assert_not_called()
        self.assertEqual(response.status_code, 200)
        self.assertNotIn('data-retry-guidance', response.json()['html'])
        self.result.refresh_from_db()
        self.assertEqual(self.result.analysis_json['guidance_error'], 'image_unavailable')

    def test_missing_history_images_use_placeholder_without_changing_records(self):
        response = self.client.get('/user/history/')
        self.assertContains(response, '/static/images/leaf-placeholder.svg')
        self.assertNotContains(response, 'src="/scan-images/annotated/sample.png"')
        self.result.session.refresh_from_db()
        self.assertEqual(self.result.session.image_path, '/scan-images/annotated/sample.png')

    def test_error_notices_follow_selected_language(self):
        from vedanta.templatetags.ui_language import guidance_error_message
        from vedanta.interface_translations import TEXT
        key = 'The care guidance provider is temporarily busy. Please retry shortly.'
        for language, index in [('hi', 0), ('gu', 1)]:
            with translation.override(language):
                self.assertEqual(guidance_error_message('gemini_http_503'), TEXT[key][index])
