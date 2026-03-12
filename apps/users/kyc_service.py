import logging
import base64
from django.conf import settings
from .models import KYC

logger = logging.getLogger(__name__)


class KYCVerificationService:
    """
    Gemini AI orqali KYC hujjatlarni avtomatik tekshirish.
    1. Hujjat rasmini tahlil qilish (haqiqiy hujjatmi?)
    2. Selfie va hujjat rasmini solishtirish (bir odammi?)
    3. Avtomatik qaror: APPROVED yoki REJECTED
    """

    @staticmethod
    def verify_kyc(kyc_instance: KYC) -> dict:
        """
        KYC hujjatni Gemini AI orqali tekshirish.
        Returns: {"status": "APPROVED"/"REJECTED", "reason": "..."}
        """
        try:
            from google import genai

            api_key = getattr(settings, 'GEMINI_API_KEY', None)
            if not api_key:
                logger.warning("GEMINI_API_KEY sozlanmagan. KYC qo'lda tekshiriladi.")
                return {
                    "status": "PENDING",
                    "reason": "AI xizmati sozlanmagan. Admin qo'lda tekshiradi."
                }

            client = genai.Client(api_key=api_key)

            # Rasmlarni o'qish
            document_image = kyc_instance.document_photo
            selfie_image = kyc_instance.selfie_photo

            if not document_image or not selfie_image:
                return {
                    "status": "REJECTED",
                    "reason": "Hujjat rasmi yoki selfie yuklanmagan."
                }

            # Rasmlarni base64 ga aylantirish
            document_image.seek(0)
            doc_bytes = document_image.read()
            doc_b64 = base64.b64encode(doc_bytes).decode('utf-8')

            selfie_image.seek(0)
            selfie_bytes = selfie_image.read()
            selfie_b64 = base64.b64encode(selfie_bytes).decode('utf-8')

            # Gemini ga so'rov
            prompt = """
Sen KYC (Know Your Customer) tekshiruv tizimining AI yordamchisisan.
Senga 2 ta rasm berilgan:
1. BIRINCHI RASM: Shaxsni tasdiqlovchi hujjat (pasport, ID karta yoki haydovchilik guvohnomasi)
2. IKKINCHI RASM: Foydalanuvchining selfie rasmi

Sening vazifang:
1. Birinchi rasm haqiqiy shaxsni tasdiqlovchi hujjatmi? (soxta, fotoshop, yoki ekrandan tushirilgan emas)
2. Ikkinchi rasmdagi odam birinchi rasmdagi hujjatdagi odamga o'xshaydimi?
3. Hujjat o'qib bo'larlimi? (loyqa, qiyshaygan emas)

Javobingni FAQAT quyidagi JSON formatda ber, boshqa hech narsa yozma:
{
    "is_document_valid": true/false,
    "is_face_match": true/false,
    "is_readable": true/false,
    "confidence_score": 0-100,
    "decision": "APPROVED" yoki "REJECTED",
    "reason": "Qisqacha sabab (o'zbek tilida)"
}
"""

            # Gemini API ga multimodal so'rov
            response = client.models.generate_content(
                model="gemini-2.0-flash",
                contents=[
                    prompt,
                    {
                        "inline_data": {
                            "mime_type": "image/jpeg",
                            "data": doc_b64
                        }
                    },
                    {
                        "inline_data": {
                            "mime_type": "image/jpeg",
                            "data": selfie_b64
                        }
                    }
                ]
            )

            # Javobni parse qilish
            result_text = response.text.strip()

            # JSON ni ajratib olish
            import json
            # Gemini ba'zan ```json ... ``` qilib qaytaradi
            if '```json' in result_text:
                result_text = result_text.split('```json')[1].split('```')[0].strip()
            elif '```' in result_text:
                result_text = result_text.split('```')[1].split('```')[0].strip()

            result = json.loads(result_text)

            decision = result.get('decision', 'REJECTED')
            reason = result.get('reason', 'AI tekshiruv natijasi noaniq.')
            confidence = result.get('confidence_score', 0)

            # Agar confidence score 70 dan past bo'lsa, PENDING qilamiz (admin tekshiradi)
            if confidence < 70 and decision == 'APPROVED':
                decision = 'PENDING'
                reason = f"AI ishonch darajasi past ({confidence}%). Admin tekshiradi."

            return {
                "status": decision,
                "reason": reason,
                "confidence_score": confidence,
                "details": result
            }

        except Exception as e:
            logger.error(f"KYC AI tekshiruvda xatolik: {e}")
            return {
                "status": "PENDING",
                "reason": f"AI tekshiruvda xatolik yuz berdi. Admin qo'lda tekshiradi. ({str(e)[:100]})"
            }

    @staticmethod
    def process_kyc(kyc_instance: KYC) -> KYC:
        """
        KYC ni tekshirib, bazada yangilaydi.
        """
        result = KYCVerificationService.verify_kyc(kyc_instance)

        kyc_instance.status = result['status']
        if result['status'] == 'REJECTED':
            kyc_instance.rejection_reason = result['reason']

        kyc_instance.save(update_fields=['status', 'rejection_reason'])

        # Agar APPROVED bo'lsa, User modelida ham belgilaymiz
        if result['status'] == 'APPROVED':
            user = kyc_instance.user
            user.is_kyc_verified = True
            user.save(update_fields=['is_kyc_verified'])

            # Bildirishnoma yuborish
            from apps.notifications.services import NotificationService
            NotificationService.send_notification(
                user=user,
                title="KYC tasdiqlandi! ✅",
                message="Sizning shaxsingiz muvaffaqiyatli tasdiqlandi. Endi barcha xizmatlarga kirish mumkin.",
                notification_type='SYSTEM'
            )
        elif result['status'] == 'REJECTED':
            from apps.notifications.services import NotificationService
            NotificationService.send_notification(
                user=kyc_instance.user,
                title="KYC rad etildi ❌",
                message=f"Sabab: {result['reason']}. Iltimos, yangi hujjat yuklang.",
                notification_type='SYSTEM'
            )

        return kyc_instance
