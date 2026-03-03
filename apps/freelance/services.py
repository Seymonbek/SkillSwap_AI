import json
from django.db import transaction
from rest_framework.exceptions import ValidationError

from google import genai
from google.genai import types

from django.conf import settings
import logging
from .models import Job

logger = logging.getLogger(__name__)

# client = genai.Client(api_key=settings.GEMINI_API_KEY)

class EscrowService:
    """
    Kafil (Escrow) xizmat mantiqlari.
    Bu yerda pul Hamyondagi (Wallet) usd_balance va frozen_usd orasida harakatlanadi
    """

    @staticmethod
    @transaction.atomic # Bu xavfsizlik qismi to'lov yo to'liq amalga ishiriladi yoki umaman bekor qilinadi
    def fund_milestone(milestone, client):
        """Mijoz bosqichni pul bilan ta'minlaydi (Pul Escrowga muzlatiladi)"""

        # Tekshiruv
        if milestone.status == "PENDING":
            raise ValidationError("Bu bosqich allaqachon muzlatilgan yoki to'langan.")
        if milestone.contract.client != client:
            raise ValidationError("Siz faqat o'z loyihangizni moliyalashtira olasiz.")

        # ❗️ MOLIYAVIY QULF (LOCK) - Unicorn daraja
        # Hamyonni bazadan olayotganda uni boshqa jarayonlar uchun qulflaymiz
        wallet = client.wallet.__class__.objects.select_for_update().get(id=client.wallet.id)

        # Mijozda yetarli pul bormi ?
        if wallet.usd_balance < milestone.amount:
            raise ValidationError("Hamyoningizda yetarli mablag' yo'q, Iltimos. hisobni to'ldiring")

        # Pullarni harakatlantiramiz
        wallet.usd_balance -= milestone.amount # Mijozning ochiq balansidan yechamiz
        wallet.frozen_usd += milestone.amount # Muzlatilgan (Escrow) hisobga o'tkazamiz
        wallet.save()

        # Bosqich holatini o'zgartiramiz
        milestone.status = "COMPLETED"
        milestone.save()

        return milestone


    @staticmethod
    @transaction.atomic
    def release_milestone(milestone, client):
        """Ish bitgach, Mijoz pulni Frilanserga bo'shatib beradi"""

        # Tekshiruv
        if milestone.status != "FUNDED":
            raise ValidationError("Pul hali muzlatilmagan yoki allaqachon to'lab bo'lingan")
        if milestone.contract.client != client:
            raise ValidationError("Sizda bunga ruxsat yo'q")

        contract = milestone.contract # Shartnomani olamiz

        # DEADLOCK qotib qolishning oldini olish
        # Ikkita hamyonni bir vaqtda qulflaganda doim ID bo'yicha tartiblash shart
        wallet_ids = sorted([client.wallet.id, contract.freelancer.wallet.id])

        # Ikkala hamyonni ham bazadan qulflab (select_for_update) olib ketamiz
        locked_wallets = client.wallet.__class__.objects.filter(id__in=wallet_ids).select_for_update()

        # Qulflangan hamyonlarni ajratib olamiz
        client_wallet = [w for w in locked_wallets if w.id == client.wallet.id][0]
        freelancer_wallet = [w for w in locked_wallets if w.id == contract.freelancer.wallet.id][0]

        # Pullarni harakatlantiramiz
        client_wallet.frozen_usd -= milestone.amount
        freelancer_wallet.usd_balance += milestone.amount

        client_wallet.save()
        freelancer_wallet.save()

        # Bosqich holatini o'zgartiramiz
        milestone.status = "COMPLETED"
        milestone.save()

        # Shartnomadagi barcha bosqichlarni tekshiramiz.
        # agar status 'COMPLETE' bo'lmagan bo'lsa birorta ham bosqich qolmagan bo'lsa:
        if not contract.milestones.exclude(status='COMPLETED').exists():
            contract.status = 'COMPLETED'
            contract.save()
            contract.job.status = 'COMPLETED'
            contract.job.save()

        return milestone


class AIScopeGeneratorService:
    @staticmethod
    def generate_scope(user_prompt: str) -> dict:

        # ⚠️ O'ZGARISH SHU YERDA: Clientni funksiya ichida chaqiramiz!
        # Agar settings da kalit bo'lmasa, xatolik faqat tugmani bosganda chiqadi, server o'chmaydi.
        if not settings.GEMINI_API_KEY:
            raise ValueError("Serverda GEMINI_API_KEY sozlanmagan!")

        client = genai.Client(api_key=settings.GEMINI_API_KEY)

        system_instruction = """
        Siz 'SkillSwap AI' global xalqaro platformasining 'Omniscient' (Hamma narsani biluvchi) Loyiha Boshqaruvchisi va Katta Ekspertisiz.
        Sizning vazifangiz: Mijozning g'oyasi qaysi sohada bo'lishidan qat'i nazar, uni darhol tahlil qilib, shu sohaga xos bo'lgan yuqori aniqlikdagi professional 'Scope of Work' (Ish ko'lami) ga aylantirish.

        MUHIM QOIDA (required_skills):
        Hech qanday tayyor ro'yxat yoki andozaga bog'lanib qolmang! Mijozning so'rovini o'qing va u qaysi sohaga tegishli ekanligini o'zingiz aniqlang. So'ngra, aynan o'sha sohaning haqiqiy mutaxassislari ishlatadigan eng to'g'ri professional atamalarni, texnologiyalarni yoki ko'nikmalarni (skills) DINAMIK tarzda yarating. Qoliblardan tashqarida fikrlang.

        Javobingiz QAT'IY JSON formatida bo'lishi shart. Hech qanday qo'shimcha matn, tushuntirish yoki markdown belgilar qo'shmang. Strukturasi:
        {
            "title": "Loyihaning professional nomi",
            "description": "Loyiha maqsadi va qilinadigan ishlarni tushuntiruvchi professional matn",
            "milestones":[
                {
                    "title": "Bosqich nomi", 
                    "description": "Batafsil ma'lumot", 
                    "estimated_hours": 15
                }
            ],
            "required_skills":["Skill 1", "Skill 2"]
        }
        """

        try:
            # 🔥 YANGI SDK ORQALI SO'ROV YUBORISH
            response = client.models.generate_content(
                model='gemini-2.0-flash',
                contents=f"Mijozning g'oyasi yoki talabi: {user_prompt}",
                config=types.GenerateContentConfig(
                    system_instruction=system_instruction,
                    response_mime_type="application/json",
                ),
            )

            # Agar response bo'sh bo'lsa tekshirish
            if not response.text:
                raise ValueError("AI bo'sh javob qaytardi.")

            return json.loads(response.text)

        except Exception as e:
            logger.error(f"Gemini API Error: {str(e)}")
            # Aniqroq xato qaytaramiz
            raise ValueError(f"AI xizmatida xatolik: {str(e)}")


# JobCreationService o'zgarishsiz qoladi
class JobCreationService:
    @staticmethod
    @transaction.atomic
    def create_draft_job_from_ai(user, user_prompt: str) -> Job:
        ai_data = AIScopeGeneratorService.generate_scope(user_prompt)

        job = Job.objects.create(
            client=user,
            title=ai_data.get('title', 'Yangi Loyiha')[:255],
            description=ai_data.get('description', ''),
            required_skills=ai_data.get('required_skills', []),
            suggested_milestones=ai_data.get('milestones', []),
            status='DRAFT'
        )

        return job