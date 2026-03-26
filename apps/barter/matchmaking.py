"""
🔵 AI MATCHMAKING SERVICE
"Men Python bilaman, Dizayn o'rganmoqchiman" → AI sizga mos sherikni topadi.

Gemini Embedding API orqali foydalanuvchi profillarini vektor sifatida taqqoslaydi.
"""
from django.conf import settings
from apps.users.models import User
from apps.search.services import VectorService


class AIMatchmakingService:
    """
    Foydalanuvchiga mos sheriklar topib beradi.
    Ish prinsipi:
    1. User o'zi bilgan va o'rganmoqchi bo'lgan skilllarni yozadi
    2. Biz bu so'rovni vektorga aylantiramiz
    3. Barcha boshqa userlarning embedding(vektor)larini solishtiramiz
    4. Eng mos kelganlarni qaytaramiz
    """

    @staticmethod
    def find_matches(user, skills_i_have: str, skills_i_want: str, limit: int = 10) -> list:
        """
        Args:
            user: So'rov yuborgan foydalanuvchi
            skills_i_have: "Python, Django, REST API"
            skills_i_want: "Dizayn, Figma, UI/UX"
            limit: Nechta natija qaytarish

        Returns:
            List[dict] — mos sheriklar ro'yxati
        """
        # 1. Search query tuzamiz
        search_text = f"Biladi: {skills_i_want}. O'rganmoqchi: {skills_i_have}."
        # Teskari qidiruv: men o'rganmoqchi bo'lgan narsani BILUVCHI odamlarni topish

        # 2. So'rovni vektorga aylantiramiz
        query_vector = VectorService.get_embedding(search_text)
        if not query_vector:
            return []

        # 3. Barcha faol foydalanuvchilarni olamiz (o'zidan tashqari)
        candidates = User.objects.filter(
            is_active=True,
            embedding__isnull=False
        ).exclude(id=user.id)

        # 4. O'xshashlikni hisoblaymiz
        matches = []
        for candidate in candidates:
            if candidate.embedding:
                score = VectorService.cosine_similarity(query_vector, candidate.embedding)
                if score > 0.4:  # 40% dan ortiq o'xshash
                    matches.append({
                        'user_id': str(candidate.id),
                        'email': candidate.email,
                        'first_name': candidate.first_name,
                        'last_name': candidate.last_name,
                        'bio': candidate.bio or '',
                        'barter_rating': float(candidate.barter_rating),
                        'match_score': round(float(score) * 100, 1),  # Foizda
                    })

        # 5. Eng yuqori score bo'yicha saralaymiz
        matches.sort(key=lambda x: x['match_score'], reverse=True)
        return matches[:limit]

    @staticmethod
    def update_user_embedding(user):
        """
        Foydalanuvchi profilini vektorga aylantirib saqlaydi.
        Bu qidiruv uchun zarur (ro'yxatdan o'tganda yoki profil yangilanganda chaqiriladi).
        """
        # Profil ma'lumotlarini bitta matnda yig'amiz
        profile_text = " ".join(filter(None, [
            user.first_name,
            user.last_name,
            user.bio or '',
            user.email,
            "Biladi: " + ", ".join(user.skills_offered) if user.skills_offered else '',
            "O'rganmoqchi: " + ", ".join(user.skills_wanted) if user.skills_wanted else ''
        ]))

        if not profile_text.strip():
            return

        embedding = VectorService.get_embedding(profile_text)
        if embedding:
            user.embedding = embedding
            user.save(update_fields=['embedding'])
