from rest_framework_simplejwt.authentication import JWTAuthentication
from drf_spectacular.extensions import OpenApiAuthenticationExtension
from apps.users.tasks import update_user_activity_and_streak


class ActivityTrackingJWTAuthentication(JWTAuthentication):
    def authenticate(self, request):
        result = super().authenticate(request)

        if result is not None:
            user, token = result

            # Faollikni request oqimini bloklamasdan orqa fonda yangilaymiz.
            update_user_activity_and_streak.delay(user.id)

        return result


# Swagger qulfchasi uchun:
class CustomJWTScheme(OpenApiAuthenticationExtension):
    target_class = 'apps.common.authentication.ActivityTrackingJWTAuthentication'
    name = 'jwtAuth'

    def get_security_definition(self, auto_schema):
        return {
            'type': 'http',
            'scheme': 'bearer',
            'bearerFormat': 'JWT',
        }
