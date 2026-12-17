"""Suppress unavailable local artifacts without exposing storage paths."""
import re
from pathlib import Path
from django import template
from django.conf import settings
from vedanta.private_uploads import image_path

register = template.Library()


@register.filter
def available_scan_image(value):
    if not isinstance(value, str):
        return ''
    if re.fullmatch(r'data:image/(?:jpeg|png|webp);base64,[A-Za-z0-9+/=]+', value):
        return value
    try:
        if value.startswith('/scan-images/'):
            return value if image_path(value).is_file() else ''
        if value.startswith('/static/images/'):
            base = (Path(settings.BASE_DIR) / 'static/images').resolve()
            path = (Path(settings.BASE_DIR) / value.lstrip('/')).resolve()
            return value if path.is_relative_to(base) and path.is_file() else ''
    except (ValueError, OSError):
        pass
    return ''
