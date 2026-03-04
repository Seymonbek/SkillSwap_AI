from django.utils.deprecation import MiddlewareMixin
from .models import AuditLog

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

        # Faqat ro'yxatdan o'tgan userlar uchun
        if not request.user.is_authenticated:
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
            actor=request.user,
            action=action_map.get(request.method, 'UNKNOWN'),
            target_model=target_model,
            target_id=target_id,
            ip_address=ip,
            user_agent=request.META.get('HTTP_USER_AGENT', ''),
            details={'path': request.path, 'method': request.method}
        )

        return response