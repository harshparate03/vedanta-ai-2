from django.apps import AppConfig


class VedantaConfig(AppConfig):
    name = 'vedanta'
    default_auto_field = 'django.db.models.BigAutoField'

    def ready(self):
        from . import checks  # noqa: F401
