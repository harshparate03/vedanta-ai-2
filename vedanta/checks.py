from django.core.checks import Warning, register
from .gemini_client import GeminiError, configuration


@register()
def guidance_configuration_check(app_configs, **kwargs):
    try:
        configuration()
    except GeminiError as error:
        return [Warning(
            'Care guidance configuration: ' + error.code + '. YOLO diagnosis remains available.',
            hint='Set GEMINI_API_KEY and a valid GEMINI_MODEL in server environment variables; never commit credentials.',
            id='vedanta.W001',
        )]
    return []
