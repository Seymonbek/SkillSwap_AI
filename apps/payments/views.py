from django.core.exceptions import ValidationError
from rest_framework import viewsets, status
from rest_framework.generics import GenericAPIView
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated, AllowAny
from django.conf import settings
from django.views.decorators.csrf import csrf_exempt
from django.http import HttpResponse
from drf_spectacular.utils import extend_schema, OpenApiParameter, OpenApiExample # <--- YANGI IMPORT
import stripe

from .services import PaymentService, EscrowService
from .serializers import (
    BuyTokenSerializer, CreatePaymentIntentSerializer, ContractActionSerializer,
    CreatePayoutRequestSerializer, PayoutRequestSerializer
)
from apps.common.models import AuditLog
from .models import PayoutRequest, PaymentTransaction


# 1. TOKEN SOTIB OLISH (TokenShop)
class PaymentViewSet(viewsets.GenericViewSet):
    queryset = PaymentTransaction.objects.none()
    permission_classes = [IsAuthenticated]
    serializer_class = BuyTokenSerializer

    @extend_schema(
        summary="Token sotib olish",
        description="Foydalanuvchi hisobidagi USD balans evaziga Time Token sotib oladi.",
        request=BuyTokenSerializer,
        responses={200: BuyTokenSerializer}
    )
    @action(detail=False, methods=['post'], url_path='buy-tokens')
    def buy_tokens(self, request):
        serializer = BuyTokenSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            # 1 ta token narxi masalan $5
            PRICE_PER_TOKEN = 5.00

            updated_wallet = PaymentService.buy_time_tokens(
                user=request.user,
                token_amount=serializer.validated_data["token_amount"],
                price_per_token=PRICE_PER_TOKEN
            )

            AuditLog.objects.create(
                actor=request.user,
                action='SENSITIVE',
                target_model='Wallet',
                target_id=str(updated_wallet.id),
                ip_address=request.META.get('REMOTE_ADDR'),
                user_agent=request.META.get('HTTP_USER_AGENT'),
                details={
                    'event': 'buy_tokens',
                    'token_amount': serializer.validated_data["token_amount"],
                    'price_per_token': str(PRICE_PER_TOKEN),
                    'request_id': getattr(request, 'request_id', None),
                }
            )

            return Response({
                "status": "success",
                "message": "Tokenlar muvaffaqiyatli sotib olindi",
                "data": {
                    "time_tokens": updated_wallet.time_tokens,
                    "usd_balance": updated_wallet.usd_balance
                }
            }, status=status.HTTP_200_OK)

        except Exception as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)

    @extend_schema(
        summary="Payout so'rovi yaratish",
        request=CreatePayoutRequestSerializer,
        responses={201: PayoutRequestSerializer}
    )
    @action(detail=False, methods=['post'], url_path='payouts')
    def create_payout(self, request):
        serializer = CreatePayoutRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        payout = PaymentService.create_payout_request(
            user=request.user,
            amount=serializer.validated_data['amount'],
            method=serializer.validated_data['method'],
            details=serializer.validated_data['details'],
        )

        AuditLog.objects.create(
            actor=request.user,
            action='SENSITIVE',
            target_model='PayoutRequest',
            target_id=str(payout.id),
            ip_address=request.META.get('REMOTE_ADDR'),
            user_agent=request.META.get('HTTP_USER_AGENT'),
            details={
                'event': 'payout_requested',
                'amount': str(payout.amount),
                'method': payout.method,
                'request_id': getattr(request, 'request_id', None),
            }
        )

        return Response(PayoutRequestSerializer(payout).data, status=status.HTTP_201_CREATED)

    @extend_schema(
        summary="Mening payout so'rovlarim",
        responses={200: PayoutRequestSerializer(many=True)}
    )
    @action(detail=False, methods=['get'], url_path='my-payouts')
    def my_payouts(self, request):
        queryset = PayoutRequest.objects.filter(user=request.user).order_by('-created_at')
        return Response(PayoutRequestSerializer(queryset, many=True).data)


# 2. PUL KIRITISH (Deposit)
class CreatePaymentIntentView(GenericAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = CreatePaymentIntentSerializer # <--- Buni qo'shdik, endi xato bermaydi

    @extend_schema(
        summary="Stripe To'lov sessiyasini yaratish",
        description="Karta ma'lumotlarini kiritishdan oldin serverdan 'client_secret' olish kerak.",
        request=CreatePaymentIntentSerializer,
        responses={
            200: {"type": "object", "properties": {"client_secret": {"type": "string"}}}
        }
    )
    def post(self, request):
        serializer = CreatePaymentIntentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            amount = serializer.validated_data['amount']
            client_secret = PaymentService.create_stripe_payment_intent(
                user=request.user,
                amount_usd=float(amount),
                description=f"SkillSwap hisobni to'ldirish: {amount}$"
            )
            AuditLog.objects.create(
                actor=request.user,
                action='SENSITIVE',
                target_model='PaymentIntent',
                ip_address=request.META.get('REMOTE_ADDR'),
                user_agent=request.META.get('HTTP_USER_AGENT'),
                details={
                    'event': 'create_payment_intent',
                    'amount': str(amount),
                    'request_id': getattr(request, 'request_id', None),
                }
            )
            return Response({"client_secret": client_secret}, status=status.HTTP_200_OK)
        except Exception as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)


# 3. WEBHOOK (Tizim qulog'i)
@extend_schema(exclude=True) # <--- Bu API hujjatlarda ko'rinmasligi kerak, chunki buni faqat Stripe chaqiradi
@csrf_exempt
@api_view(['POST'])
@permission_classes([AllowAny])
def stripe_webhook(request):
    payload = request.body
    sig_header = request.META.get('HTTP_STRIPE_SIGNATURE')
    event = None

    try:
        event = stripe.Webhook.construct_event(
            payload, sig_header, settings.STRIPE_WEBHOOK_SECRET
        )
    except ValueError:
        return HttpResponse(status=400)
    except stripe.error.SignatureVerificationError:
        return HttpResponse(status=400)

    if event['type'] == 'payment_intent.succeeded':
        payment_intent = event['data']['object']
        stripe_id = payment_intent['id']
        PaymentService.confirm_payment(provider_transaction_id=stripe_id)

    return HttpResponse(status=200)


class FundContractAPIView(GenericAPIView):
    """
    1. MIJOZ: Ishni boshlash va pulni MUZLATISH.
    """
    permission_classes = [IsAuthenticated]
    serializer_class = ContractActionSerializer

    def post(self, request):
        serializer = ContractActionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        contract_id = serializer.validated_data['contract_id']

        try:
            # Servisni chaqiramiz (U hamma tekshiruvni o'zi qiladi: pul bormi, egasimi...)
            contract = EscrowService.fund_contract(contract_id, request.user)
            AuditLog.objects.create(
                actor=request.user,
                action='SENSITIVE',
                target_model='Contract',
                target_id=str(contract.id),
                ip_address=request.META.get('REMOTE_ADDR'),
                user_agent=request.META.get('HTTP_USER_AGENT'),
                details={'event': 'fund_contract', 'request_id': getattr(request, 'request_id', None)}
            )

            return Response({
                "success": True,
                "message": f"Shartnoma #{contract.id} aktivlashtirildi. Mablag' muzlatildi.",
                "status": contract.status
            }, status=status.HTTP_200_OK)

        except ValidationError as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            return Response({"error": "Tizim xatoligi: " + str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class ApproveWorkAPIView(GenericAPIView):
    """
    2. MIJOZ: Ishni qabul qilish va pulni FRILANSERGA O'TKAZISH.
    """
    permission_classes = [IsAuthenticated]
    serializer_class = ContractActionSerializer

    def post(self, request):
        serializer = ContractActionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        contract_id = serializer.validated_data['contract_id']

        try:
            contract = EscrowService.release_payment(contract_id, approved_by=request.user)
            AuditLog.objects.create(
                actor=request.user,
                action='SENSITIVE',
                target_model='Contract',
                target_id=str(contract.id),
                ip_address=request.META.get('REMOTE_ADDR'),
                user_agent=request.META.get('HTTP_USER_AGENT'),
                details={'event': 'approve_work', 'request_id': getattr(request, 'request_id', None)}
            )

            return Response({
                "success": True,
                "message": "Ish qabul qilindi. To'lov frilanserga o'tkazildi.",
                "status": contract.status
            }, status=status.HTTP_200_OK)

        except ValidationError as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)
