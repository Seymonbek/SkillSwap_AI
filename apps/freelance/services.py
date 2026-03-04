import json
from django.db import transaction
from rest_framework.exceptions import ValidationError

from google import genai
from google.genai import types

from django.conf import settings
import logging
from .models import Job

logger = logging.getLogger(__name__)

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


class AIResumeService:
    """
    🔥 YANGI: CV Tahlilchisi.
    Foydalanuvchi CV sini o'qib, unga maslahat beradi.
    """
    @staticmethod
    def analyze_resume(resume_text: str) -> dict:
        if not settings.GEMINI_API_KEY:
            raise ValueError("Serverda GEMINI_API_KEY sozlanmagan!")

        client = genai.Client(api_key=settings.GEMINI_API_KEY)

        system_instruction = """
        Siz professional HR menejeri va Karyera Maslahatchisisiz.
        Vazifangiz: Berilgan CV matnini tahlil qilish va uni yaxshilash bo'yicha aniq, amaliy maslahatlar berish.
        
        Javobingiz QAT'IY JSON formatida bo'lishi shart:
        {
            "score": 85, (0-100 oraliqda baho)
            "strengths": ["Kuchli tomon 1", "Kuchli tomon 2"],
            "weaknesses": ["Zaif tomon 1", "Zaif tomon 2"],
            "suggestions": ["Maslahat 1", "Maslahat 2"],
            "predicted_role": "Python Backend Developer" (CV ga mos keladigan kasb)
        }
        """

        try:
            response = client.models.generate_content(
                model='gemini-2.0-flash',
                contents=f"CV Matni: {resume_text}",
                config=types.GenerateContentConfig(
                    system_instruction=system_instruction,
                    response_mime_type="application/json",
                ),
            )
            return json.loads(response.text)
        except Exception as e:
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