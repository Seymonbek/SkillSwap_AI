from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from drf_spectacular.utils import extend_schema, extend_schema_view

from .models import Notification
from .serializers import NotificationSerializer


@extend_schema_view(
    list=extend_schema(tags=['9. BILDIRISHNOMALAR']),
    retrieve=extend_schema(tags=['9. BILDIRISHNOMALAR']),
)
class NotificationViewSet(viewsets.ReadOnlyModelViewSet):
    """
    Foydalanuvchi o'ziga kelgan xabarlarni ko'radi.
    """
    queryset = Notification.objects.none()
    serializer_class = NotificationSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        # 🐛 FIX: 'user' emas, 'recipient' — chunki modelda 'recipient' deb nomlangan
        return Notification.objects.filter(recipient=self.request.user)

    @extend_schema(summary="O'qilmagan xabarlar sonini olish", tags=['9. BILDIRISHNOMALAR'])
    @action(detail=False, methods=['get'], url_path='unread-count')
    def unread_count(self, request):
        """
        Frontendda qo'ng'iroqcha (🔔) ustidagi raqam uchun.
        """
        count = self.get_queryset().filter(is_read=False).count()
        return Response({"unread_count": count}, status=status.HTTP_200_OK)

    @extend_schema(summary="Barcha xabarlarni o'qildi deb belgilash", tags=['9. BILDIRISHNOMALAR'])
    @action(detail=False, methods=['post'], url_path='mark-all-read')
    def mark_all_read(self, request):
        """
        Userdagi barcha 'o'qilmagan' xabarlarni 'o'qildi' (is_read=True) qilib qo'yadi.
        """
        unread_notifications = self.get_queryset().filter(is_read=False)
        count = unread_notifications.update(is_read=True)
        return Response({"message": f"{count} ta xabar o'qildi deb belgilandi."}, status=status.HTTP_200_OK)

    @extend_schema(summary="Bitta xabarni o'qildi deb belgilash", tags=['9. BILDIRISHNOMALAR'])
    @action(detail=True, methods=['post'], url_path='mark-read')
    def mark_single_read(self, request, pk=None):
        """
        Bitta aniq xabarni o'qildi deb belgilaydi.
        """
        try:
            notification = self.get_queryset().get(pk=pk)
            notification.is_read = True
            notification.save(update_fields=['is_read'])
            return Response({"message": "Xabar o'qildi deb belgilandi."}, status=status.HTTP_200_OK)
        except Notification.DoesNotExist:
            return Response({"error": "Xabar topilmadi."}, status=status.HTTP_404_NOT_FOUND)