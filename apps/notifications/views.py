from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from drf_spectacular.utils import extend_schema

from .models import Notification
from .serializers import NotificationSerializer


class NotificationViewSet(viewsets.ReadOnlyModelViewSet):
    """
    Foydalanuvchi o'ziga kelgan xabarlarni ko'radi.
    """
    queryset = Notification.objects.none()
    serializer_class = NotificationSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        # Faqat o'ziga tegishli xabarlarni qaytaradi
        return Notification.objects.filter(user=self.request.user)

    @extend_schema(summary="Barcha xabarlarni o'qildi deb belgilash")
    @action(detail=False, methods=['post'], url_path='mark-read')
    def mark_read(self, request):
        """
        Userdagi barcha 'o'qilmagan' xabarlarni 'o'qildi' (is_read=True) qilib qo'yadi.
        """
        unread_notifications = self.get_queryset().filter(is_read=False)
        count = unread_notifications.update(is_read=True)

        return Response({"message": f"{count} ta xabar o'qildi deb belgilandi."}, status=status.HTTP_200_OK)