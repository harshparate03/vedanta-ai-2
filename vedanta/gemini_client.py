"""Bounded Gemini transport. Never log credentials, prompts, images or raw errors."""
from dataclasses import dataclass, field
from email.utils import parsedate_to_datetime
from datetime import datetime, timezone
import json
import math
import os
import re
import ssl
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request

DEFAULT_MODEL = 'gemini-3.5-flash-lite'
TRANSIENT_STATUS = {408, 429, 500, 502, 503, 504}


class GeminiError(Exception):
    def __init__(self, code, *, status=None, retry_after=0, attempts=0):
        super().__init__(code)
        self.code, self.status = code, status
        self.retry_after, self.attempts = retry_after, attempts


@dataclass(frozen=True)
class GeminiConfig:
    key: str = field(repr=False)
    model: str
    timeout: float = 12
    attempts: int = 3
    max_delay: float = 4
    budget: float = 40


def configuration():
    key = os.environ.get('GEMINI_API_KEY', '').strip()
    if not key:
        raise GeminiError('missing_api_key')
    if any(char.isspace() or not char.isascii() for char in key):
        raise GeminiError('invalid_configuration')
    model = os.environ.get('GEMINI_MODEL', DEFAULT_MODEL).strip()
    if model.startswith('models/'):
        model = model[7:]
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]{0,127}', model):
        raise GeminiError('invalid_configuration')
    try:
        timeout = float(os.environ.get('GEMINI_TIMEOUT_SECONDS', '12'))
        attempts = int(os.environ.get('GEMINI_MAX_ATTEMPTS', '3'))
        if not math.isfinite(timeout) or not 1 <= timeout <= 20 or not 1 <= attempts <= 3:
            raise ValueError()
    except ValueError:
        raise GeminiError('invalid_configuration') from None
    return GeminiConfig(key, model, timeout=timeout, attempts=attempts)


def _error_details(error):
    """Inspect only standardized metadata; raw provider messages never escape."""
    retry_after = 0
    value = error.headers.get('Retry-After', '') if error.headers else ''
    try:
        retry_after = float(value)
    except (TypeError, ValueError):
        try:
            retry_after = (parsedate_to_datetime(value) - datetime.now(timezone.utc)).total_seconds()
        except (ValueError, TypeError, OverflowError):
            pass
    quota_exhausted = False
    reason = ''
    try:
        payload = json.loads(error.read(16384))
        details = payload.get('error', {}).get('details', [])
        for detail in details if isinstance(details, list) else []:
            if not isinstance(detail, dict):
                continue
            if str(detail.get('@type', '')).endswith('ErrorInfo'):
                reason = detail.get('reason', '')
            if str(detail.get('@type', '')).endswith('RetryInfo'):
                delay = detail.get('retryDelay', '')
                if re.fullmatch(r'\d+(?:\.\d+)?s', str(delay)):
                    retry_after = max(retry_after, float(delay[:-1]))
            if str(detail.get('@type', '')).endswith('QuotaFailure'):
                for violation in detail.get('violations', []):
                    # Daily/zero quota cannot recover within this HTTP request.
                    identity = str(violation.get('quotaId', '')).lower()
                    if 'perday' in identity or 'per_day' in identity or str(violation.get('quotaValue')) == '0':
                        quota_exhausted = True
    except (ValueError, AttributeError, TypeError, OSError):
        pass
    if not math.isfinite(retry_after):
        retry_after = 0
    safe_reason = reason if reason in ('API_KEY_INVALID', 'API_KEY_EXPIRED', 'SERVICE_DISABLED') else ''
    return max(0, min(86400, math.ceil(retry_after))), quota_exhausted, safe_reason


def generate_content(payload, *, opener, sleep=time.sleep, clock=time.monotonic):
    config = configuration()
    request = Request(
        'https://generativelanguage.googleapis.com/v1beta/models/' + config.model + ':generateContent',
        data=json.dumps(payload).encode('utf-8'),
        headers={'X-goog-api-key': config.key, 'Content-Type': 'application/json',
                 'User-Agent': 'Vedanta/1.0', 'Accept': 'application/json'},
    )
    started = clock()
    for attempt in range(config.attempts):
        remaining = config.budget - (clock() - started)
        if remaining < 1:
            raise GeminiError('connection_or_timeout', attempts=attempt)
        try:
            with opener(request, timeout=min(config.timeout, remaining)) as response:
                body = json.load(response)
            if not isinstance(body, dict):
                raise GeminiError('invalid_response', attempts=attempt + 1)
            return body
        except HTTPError as error:
            status = error.code
            retry_after, quota, reason = _error_details(error)
            error.close()
            code = {400: 'bad_request', 401: 'invalid_api_key', 403: 'access_denied',
                    404: 'model_unavailable', 429: 'rate_limited'}.get(status, f'gemini_http_{status}')
            if quota:
                code = 'quota_exhausted'
            if reason in ('API_KEY_INVALID', 'API_KEY_EXPIRED'):
                code = 'invalid_api_key'
            elif reason == 'SERVICE_DISABLED':
                code = 'access_denied'
            failure = GeminiError(code, status=status, retry_after=retry_after, attempts=attempt + 1)
            retryable = status in TRANSIENT_STATUS and not quota
        except ssl.SSLCertVerificationError:
            raise GeminiError('tls_verification_failed', attempts=attempt + 1) from None
        except (URLError, TimeoutError, OSError) as error:
            if isinstance(getattr(error, 'reason', None), ssl.SSLCertVerificationError):
                raise GeminiError('tls_verification_failed', attempts=attempt + 1) from None
            failure = GeminiError('connection_or_timeout', attempts=attempt + 1)
            retryable = True
        except (ValueError, TypeError):
            raise GeminiError('invalid_response', attempts=attempt + 1) from None
        delay = max(2 ** attempt, failure.retry_after)
        # Respect a long Retry-After by returning a cooldown, not sleeping past
        # the request budget or retrying earlier than the provider requested.
        if (not retryable or attempt + 1 >= config.attempts or delay > config.max_delay
                or config.budget - (clock() - started) <= delay + 1):
            raise failure
        sleep(delay)
    raise GeminiError('connection_or_timeout')
