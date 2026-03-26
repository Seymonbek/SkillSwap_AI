import uuid

from django.utils.deprecation import MiddlewareMixin

from .models import AuditLog
from .request_context import reset_request_id, set_request_id


class RequestIDMiddleware(MiddlewareMixin):
    """
    Har bir request uchun kuzatuv identifikatori yaratadi yoki qabul qiladi.
    """
    header_name = 'HTTP_X_REQUEST_ID'
    response_header = 'X-Request-ID'

    def process_request(self, request):
        request_id = request.META.get(self.header_name) or str(uuid.uuid4())
        request.request_id = request_id
        set_request_id(request_id)

    def process_response(self, request, response):
        request_id = getattr(request, 'request_id', None)
        if request_id:
            response[self.response_header] = request_id

        reset_request_id()

        return response

class AuditLogMiddleware(MiddlewareMixin):
    """
    Har bir muhim so'rovni (POST, PUT, DELETE) avtomatik ravishda AuditLog ga yozib boradi.
    """
    def process_response(self, request, response):
        # Faqat muvaffaqiyatli so'rovlarni yozamiz (200-299)
        if not (200 <= response.status_code < 300):
            return response

        # Faqat o'zgartirish kiritadigan metodlarni yozamiz
        if request.method not in ['POST', 'PUT', 'PATCH', 'DELETE']:
            return response

        auth_sensitive_paths = {
            '/api/v1/auth/users/reset_password/',
            '/api/v1/auth/users/reset_password_confirm/',
            '/api/v1/auth/users/set_password/',
        }

        # Odatda authenticated userlar uchun, lekin ayrim auth endpointlar anon bo'lishi mumkin.
        if not request.user.is_authenticated and request.path not in auth_sensitive_paths:
            return response

        # IP manzilni aniqlash
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            ip = x_forwarded_for.split(',')[0]
        else:
            ip = request.META.get('REMOTE_ADDR')

        # Qaysi model o'zgarganini URL dan taxmin qilamiz
        # Masalan: /api/v1/jobs/123/ -> Job
        path_parts = request.path.strip('/').split('/')
        target_model = path_parts[-2] if len(path_parts) > 1 else 'Unknown'
        target_id = path_parts[-1] if len(path_parts) > 0 else None

        action_map = {
            'POST': 'CREATE',
            'PUT': 'UPDATE',
            'PATCH': 'UPDATE',
            'DELETE': 'DELETE'
        }

        AuditLog.objects.create(
            actor=request.user if request.user.is_authenticated else None,
            action=action_map.get(request.method, 'UNKNOWN'),
            target_model=target_model,
            target_id=target_id,
            ip_address=ip,
            user_agent=request.META.get('HTTP_USER_AGENT', ''),
            details={
                'path': request.path,
                'method': request.method,
                'status_code': response.status_code,
                'request_id': getattr(request, 'request_id', None),
            }
        )

        return response
