from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated, AllowAny
from drf_spectacular.utils import extend_schema

from .models import SubscriptionPlan, UserSubscription
from .serializers import SubscriptionPlanSerializer, UserSubscriptionSerializer, BuySubscriptionSerializer
from .services import SubscriptionService

class SubscriptionViewSet(viewsets.ReadOnlyModelViewSet):
    """
    GET /api/v1/subscriptions/ -> Barcha tariflarni ko'rish
    POST /api/v1/subscriptions/buy/ -> Sotib olish
    """

    queryset = SubscriptionPlan.objects.filter(is_active=True)
    serializer_class = SubscriptionPlanSerializer
    permission_classes = [AllowAny] # Tariflarni ko'rish uchun login shart emas

    @extend_schema(
        summary="Obuna sotib olish",
        request=BuySubscriptionSerializer,
        responses={200: UserSubscriptionSerializer}
    )
    @action(detail=False, methods=['post'], permission_classes=[IsAuthenticated], url_path='buy')

    def buy(self, request):
        serializer = BuySubscriptionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            subscription = SubscriptionService.purchase_subscription(
                user=request.user,
                plan_slug=serializer.validated_data['plan_slug']
            )
            return Response(
                UserSubscriptionSerializer(subscription).data,
                status=status.HTTP_200_OK
            )
        except Exception as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=False, methods=['get'], permission_classes=[IsAuthenticated], url_path='my-subscription')
    def my_subscription(self, request):
        """Mening hozirgi obunam"""
        sub = UserSubscription.objects.filter(user=request.user, is_active=True).first()
        if not sub:
            return Response({"message": "Sizda faol obuna yo'q"}, status=404)
        return Response(UserSubscriptionSerializer(sub).data)