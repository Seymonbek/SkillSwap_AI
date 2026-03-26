import google.genai as genai
from django.conf import settings
import numpy as np
import logging

logger = logging.getLogger(__name__)

class VectorService:
    """
    Matnni vektorga (embedding) aylantirish xizmati.
    Bu qidiruvni "aqlli" qilish uchun kerak.
    """

    @staticmethod
    def get_embedding(text):
        """
        Matnni vektorga aylantiradi.
        """
        if not text:
            return None

        try:
            client = genai.Client(api_key=settings.GEMINI_API_KEY)
            result = client.models.embed_content(
                model="models/text-embedding-004",
                contents=text,
            )
            return result.embeddings[0].values
        except Exception:
            logger.warning("Embedding generation failed.", exc_info=True)
            return None

    @staticmethod
    def cosine_similarity(vec1, vec2):
        """
        Ikki vektor orasidagi o'xshashlikni hisoblaydi.
        1.0 = Bir xil
        0.0 = Umuman boshqa
        """
        if not vec1 or not vec2:
            return 0.0
        
        vec1 = np.array(vec1)
        vec2 = np.array(vec2)
        
        return np.dot(vec1, vec2) / (np.linalg.norm(vec1) * np.linalg.norm(vec2))
