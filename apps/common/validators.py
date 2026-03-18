import magic
from django.core.exceptions import ValidationError
from django.core.validators import FileExtensionValidator
from django.utils.translation import gettext_lazy as _

# 🔥 FAYL HAJMI CHEKLASH (50MB)
MAX_FILE_SIZE_MB = 50
MAX_FILE_SIZE_BYTES = MAX_FILE_SIZE_MB * 1024 * 1024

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


def validate_file_size(file):
    """
    Fayl hajmini tekshiradi.
    Maksimal hajm: 50MB
    """
    if file.size > MAX_FILE_SIZE_BYTES:
        raise ValidationError(
            f"Fayl hajmi {MAX_FILE_SIZE_MB}MB dan oshmasligi kerak. "
            f"Sizning faylingiz: {file.size / (1024 * 1024):.1f}MB"
        )