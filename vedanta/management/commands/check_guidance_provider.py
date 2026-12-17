"""Explicit live verification using a bundled demo image, never user records."""
import json
import os
from pathlib import Path
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = 'Validate Gemini configuration; --live also tests a bundled image and structured guidance.'

    def add_arguments(self, parser):
        parser.add_argument('--live', action='store_true')

    def handle(self, *args, **options):
        from vedanta.gemini_client import configuration, GeminiError
        try:
            config = configuration()
        except GeminiError as error:
            raise CommandError(error.code) from None
        result = {'key_configured': True, 'model': config.model, 'timeout_seconds': config.timeout,
                  'max_attempts': config.attempts, 'live_test': bool(options['live'])}
        if options['live']:
            import cv2
            from vedanta.ai_engine import get_image_guidance
            image = cv2.imread(str(Path(__file__).resolve().parents[3] / 'static/home_page_img_examples/tomato.jpg'))
            if image is None:
                raise CommandError('Bundled test image unavailable')
            guidance, source, error = get_image_guidance(image, [], 'Inconclusive', 'Tomato')
            fields = ('scientific_name', 'severity', 'symptoms', 'causes', 'organic_treatment',
                      'chemical_treatment', 'fertilizer', 'prevention', 'application_guide')
            result.update(source=source, error=error, fields_present={name: name in guidance for name in fields},
                          application_guide_generated=bool(guidance.get('application_guide')))
            self.stdout.write(json.dumps(result))
            if error or source != 'gemini_vision':
                raise CommandError('Live guidance verification failed: ' + str(error))
        else:
            self.stdout.write(json.dumps(result))
