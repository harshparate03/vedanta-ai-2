"""Opt-in actual provider/ONNX flow using synthetic accounts and SQLite memory.

Run with the ONNX development environment. No mail is sent, and no production
records or persistent scan images are used. --live authorizes provider calls.
"""
import argparse
import json
import os
from pathlib import Path
import sys
import tempfile
import uuid

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--live', action='store_true', required=True)
args = parser.parse_args()
os.environ.update(DJANGO_SETTINGS_MODULE='vedanta.qa_settings', QA_DB_ENGINE='sqlite3',
                  VEDANTA_INFERENCE_BACKEND='onnx', GUIDANCE_TRANSLATION_ENABLED='1')
import django
django.setup()
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.db import connection
from django.test import Client, override_settings
from vedanta.models import DetectionResult, DetectionSession, Feedback, Treatment

assert connection.vendor == 'sqlite' and connection.settings_dict['NAME'] == ':memory:'
checks = {}


def check(name, success):
    checks[name] = 'PASS' if success else 'FAIL'
    if not success:
        raise AssertionError(name)


try:
    call_command('migrate', verbosity=0, interactive=False)
    with tempfile.TemporaryDirectory() as folder, override_settings(
            BASE_DIR=Path(folder), PRIVATE_UPLOAD_ROOT=Path(folder) / 'uploads'):
        client = Client()
        email = 'release-' + uuid.uuid4().hex + '@example.invalid'
        password = 'Birch!734Quartz'
        check('registration', client.post('/register/', dict(name='Synthetic Grower', email=email,
              password=password, confirm_password=password, terms='on')).status_code == 302)
        client.post('/logout/')
        check('login', client.post('/login/', dict(email=email, password=password, remember='on')).status_code == 302)
        image = SimpleUploadedFile('tomato.jpg', (root / 'static/home_page_img_examples/tomato.jpg').read_bytes(), content_type='image/jpeg')
        scan = client.post('/user/detect/', {'leaf_image': image}, HTTP_X_REQUESTED_WITH='XMLHttpRequest')
        check('actual_onnx_upload', scan.status_code == 200 and scan.json().get('success'))
        scan_id = scan.json()['session_id']
        guidance = client.post(f'/user/result/{scan_id}/guidance/')
        check('actual_gemini_guidance', guidance.status_code == 200 and guidance.json().get('status') == 'gemini_vision')
        stored = DetectionResult.objects.get(session_id=scan_id)
        check('care_persisted', bool(Treatment.objects.get(result=stored).response_json.get('application_guide')))
        check('result_page', client.get(f'/user/result/?session_id={scan_id}').status_code == 200)
        for language in ('en', 'hi', 'gu'):
            client.cookies['vedanta_language'] = language
            pdf = client.get(f'/user/reports/scan/{scan_id}/download/')
            check('pdf_' + language, pdf.status_code == 200 and pdf.content.startswith(b'%PDF-'))
        client.cookies['vedanta_language'] = 'en'
        for page in ('history', 'reports', 'profile', 'settings', 'videos'):
            check('page_' + page, client.get(f'/user/{page}/').status_code == 200)
        feedback = client.post('/user/feedback/', dict(session_id=scan_id, rating=5, topic='detection', comments='Synthetic verification', is_accurate='on'))
        check('feedback', feedback.status_code == 302 and Feedback.objects.count() == 1)
        check('cleanup', client.post('/user/delete-account/').status_code == 302
              and not get_user_model().objects.filter(email=email).exists() and not DetectionSession.objects.exists())
except Exception as error:
    # Only fixed check names / exception types, never raw provider or user data.
    print(json.dumps({'checks': checks, 'error_type': type(error).__name__}))
    raise SystemExit(1) from None
print(json.dumps({'database': 'SQLite memory', 'checks': checks, 'production_data_modified': False}))
