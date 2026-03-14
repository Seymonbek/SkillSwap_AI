from rest_framework import viewsets, permissions
from rest_framework.response import Response
from drf_spectacular.utils import extend_schema, extend_schema_view
from .models import PlatformSettings
from .serializers import PlatformSettingsSerializer

@extend_schema_view(
    list=extend_schema(tags=['9. TIZIM: Sozlamalar']),
    retrieve=extend_schema(tags=['9. TIZIM: Sozlamalar']),
)
class PlatformSettingsViewSet(viewsets.ReadOnlyModelViewSet):
    """
    Tizim sozlamalarini (Komissiya, Narxlar) olish.
    """
    queryset = PlatformSettings.objects.all()
    serializer_class = PlatformSettingsSerializer
    permission_classes = [permissions.AllowAny] # Hamma ko'ra olsin

    def get_object(self):
        return PlatformSettings.load()

    def list(self, request, *args, **kwargs):
        try:
            import traceback
            # Doim bitta obyekt qaytaradi
            settings_obj = self.get_object()
            serializer = self.get_serializer(settings_obj)
            return Response(serializer.data)
        except Exception as e:
            import traceback
            return Response({"error": str(e), "traceback": traceback.format_exc()}, status=500)