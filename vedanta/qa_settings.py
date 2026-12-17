"""Explicitly isolated verification settings. Never use this module for hosting."""
import os

# Set before settings reads .env. An empty process value blocks the Neon URL.
os.environ['DATABASE_URL'] = ''
os.environ['DB_ENGINE'] = os.environ.get('QA_DB_ENGINE', 'sqlite3')
os.environ['DB_HOST'] = '127.0.0.1'
os.environ['DB_NAME'] = os.environ.get('QA_DB_NAME', 'plant_disease_db')
os.environ['DJANGO_DEBUG'] = '1'
os.environ['DJANGO_ALLOWED_HOSTS'] = 'localhost,127.0.0.1,testserver'
os.environ['TRUST_HTTPS_PROXY'] = '0'
os.environ['SERVE_STATIC_FILES'] = '0'
os.environ['RENDER_EXTERNAL_HOSTNAME'] = ''

from .settings import *  # noqa: E402,F403

if DATABASES['default']['ENGINE'] == 'django.db.backends.sqlite3':
    DATABASES['default']['NAME'] = ':memory:'
else:
    assert DATABASES['default']['HOST'] == '127.0.0.1'
    DATABASES['default']['TEST'] = {'NAME': 'test_vedanta_regression'}
EMAIL_BACKEND = 'django.core.mail.backends.locmem.EmailBackend'
