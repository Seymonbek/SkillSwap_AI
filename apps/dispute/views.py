from rest_framework.generics import GenericAPIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import IsAuthenticated, IsAdminUser
from django.core.exceptions import ValidationError

from apps.freelance.models import Contract
from apps.dispute.models import Dispute
from .services import DisputeResolutionService
from .serializers import CreateDisputeSerializer, ResolveDisputeSerializer


class CreateDisputeAPIView(GenericAPIView):
    """
    3. USER: Nizo ochish (Mijoz yoki Frilanser).
    """
    permission_classes = [IsAuthenticated]
    serializer_class = CreateDisputeSerializer

    def post(self, request):
        serializer = CreateDisputeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        contract_id = serializer.validated_data['contract_id']
        reason = serializer.validated_data['reason']

        # Tekshiramiz: User shu shartnomaga aloqadormi?
        try:
            contract = Contract.objects.get(id=contract_id)
            if request.user not in [contract.client, contract.freelancer]:
                return Response({"error": "Siz bu shartnoma ishtirokchisi emassiz!"}, status=status.HTTP_403_FORBIDDEN)

            # Dispute yaratamiz
            dispute = Dispute.objects.create(
                contract=contract,
                initiator=request.user,
                reason=reason,
                status='OPEN'
            )

            # Shartnoma statusini o'zgartiramiz
            contract.status = 'IN_DISPUTE'  # Modeldagi choices ga qo'shib qo'yish kerak
            contract.save()

            return Response({"success": True, "dispute_id": dispute.id}, status=status.HTTP_201_CREATED)

        except Contract.DoesNotExist:
            return Response({"error": "Shartnoma topilmadi"}, status=status.HTTP_404_NOT_FOUND)


class AdminResolveDisputeAPIView(GenericAPIView):
    """
    4. ADMIN: Hukm chiqarish (Eng muhim joyi).
    Faqat Admin kira oladi!
    """
    permission_classes = [IsAdminUser]  # 🔥 XAVFSIZLIK: Faqat staff userlar
    serializer_class = ResolveDisputeSerializer

    def post(self, request):
        serializer = ResolveDisputeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            dispute = DisputeResolutionService.resolve_dispute(
                dispute_id=serializer.validated_data['dispute_id'],
                resolution_type=serializer.validated_data['resolution'],
                refund_amount=serializer.validated_data.get('refund_amount'),
                release_amount=serializer.validated_data.get('release_amount')
            )

            return Response({
                "success": True,
                "message": "Nizo hal qilindi va mablag' taqsimlandi.",
                "resolution": dispute.resolution
            }, status=status.HTTP_200_OK)

        except ValidationError as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)