from django.apps import AppConfig
class UsersConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.users'

    def ready(self):
        # Dastur ishga tushganda signallarni o'qib oladi
        import apps.users.signals