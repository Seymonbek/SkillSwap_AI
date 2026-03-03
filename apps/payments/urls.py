from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import PaymentViewSet, CreatePaymentIntentView, stripe_webhook, FundContractAPIView, ApproveWorkAPIView

router = DefaultRouter()
# /api/v1/payments/buy-tokens/ uchun
router.register(r'', PaymentViewSet, basename='payments')

urlpatterns = [
    # Router ichidagi yo'llar
    path('', include(router.urls)),

    # Pul kiritish uchun (Deposit)
    path('create-payment-intent/', CreatePaymentIntentView.as_view(), name='create-payment-intent'),

    # Webhook
    path('webhooks/stripe/', stripe_webhook, name='stripe-webhook'),

    path('escrow/fund/', FundContractAPIView.as_view(), name='escrow-fund'),
    path('escrow/release/', ApproveWorkAPIView.as_view(), name='escrow-release'),
]