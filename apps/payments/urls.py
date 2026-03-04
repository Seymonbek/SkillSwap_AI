from django.urls import path, include
from rest_framework.routers import SimpleRouter
from .views import PaymentViewSet, CreatePaymentIntentView, stripe_webhook, FundContractAPIView, ApproveWorkAPIView

router = SimpleRouter()
# /api/v1/payments/buy-tokens/ uchun
router.register(r'', PaymentViewSet, basename='payments')

urlpatterns = [
    # Pul kiritish uchun (Deposit)
    path('create-payment-intent/', CreatePaymentIntentView.as_view(), name='create-payment-intent'),

    # Webhook
    path('webhooks/stripe/', stripe_webhook, name='stripe-webhook'),

    path('escrow/fund/', FundContractAPIView.as_view(), name='escrow-fund'),
    path('escrow/release/', ApproveWorkAPIView.as_view(), name='escrow-release'),

    path('', include(router.urls)),
]