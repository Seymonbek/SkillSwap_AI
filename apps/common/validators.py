import magic
from django.core.exceptions import ValidationError

def validate_file_type(file):
    """
    Faylning haqiqiy turini (MIME type) tekshiradi.
    Faqat rasm va PDF ruxsat etiladi.
    """
    valid_mime_types = [
        'image/jpeg',
        'image/png',
        'image/gif',
        'application/pdf'
    ]
    
    # Faylning boshidan 1024 bayt o'qib, turini aniqlaymiz
    file_mime_type = magic.from_buffer(file.read(1024), mime=True)
    
    # Fayl kursorini boshiga qaytaramiz (keyinchalik o'qish uchun)
    file.seek(0)
    
    if file_mime_type not in valid_mime_types:
        raise ValidationError(f"Fayl turi ruxsat etilmagan: {file_mime_type}. Faqat Rasm va PDF yuklang.")