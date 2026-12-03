"""
Fayl Yuklash Validatorlari

Rasm va fayl yuklash uchun xavfsizlik va validatsiya qoidalari.
"""

import os
import uuid
from django.core.exceptions import ValidationError
from django.utils.translation import gettext_lazy as _


# Maksimal hajmlar (baytda)
MAX_IMAGE_SIZE = 5 * 1024 * 1024  # 5 MB
MAX_FILE_SIZE = 10 * 1024 * 1024  # 10 MB

# Ruxsat etilgan rasm formatlari
ALLOWED_IMAGE_EXTENSIONS = {'jpg', 'jpeg', 'png', 'gif', 'webp'}
ALLOWED_IMAGE_MIMES = {
    'image/jpeg',
    'image/png',
    'image/gif',
    'image/webp',
}

# MIME type signatures (magic bytes) uchun tekshirish
MIME_SIGNATURES = {
    b'\xff\xd8\xff': 'image/jpeg',
    b'\x89PNG': 'image/png',
    b'GIF87a': 'image/gif',
    b'GIF89a': 'image/gif',
    b'RIFF': 'image/webp',  # RIFF + ... + WEBP
}


def validate_image_file(file):
    """
    Rasm faylini validatsiya qilish.
    
    Tekshiradigan narsalar:
    - Fayl hajmi (max 5 MB)
    - Fayl kengaytmasi (jpg, jpeg, png, gif, webp)
    - Fayl MIME type (magic bytes orqali)
    - Haqiqiy fayl turi va kengaytmasini moslik
    
    Args:
        file: Django UploadedFile object
    
    Raises:
        ValidationError: Agar validatsiya qilmasa
    """
    
    if not file:
        raise ValidationError(_("Fayl topilmadi."))
    
    # 1. BIRINCHI: Fayl hajmini tekshirish (agar katta bo'lsa, magic bytes tekshirishngi o'tkazib yuborish)
    if file.size > MAX_IMAGE_SIZE:
        max_size_mb = MAX_IMAGE_SIZE / (1024 * 1024)
        raise ValidationError(
            _("Fayl hajmi juda katta. Maksimal %(max_size)s MB ruxsat berilgan. "
              "Sizning fayl: %(current_size).1f MB") % {
                'max_size': int(max_size_mb),
                'current_size': file.size / (1024 * 1024)
            }
        )
    
    # 2. Fayl nomini tekshirish
    file_name = file.name.lower()
    if '.' not in file_name:
        raise ValidationError(_("Fayl nomi kengaytmasiz. Masalan: photo.jpg"))
    
    ext = file_name.split('.')[-1]
    if ext not in ALLOWED_IMAGE_EXTENSIONS:
        raise ValidationError(
            _("Fayl turi ruxsat berilmagan. Ruxsat berilgan turlar: %(allowed)s") % {
                'allowed': ', '.join(ALLOWED_IMAGE_EXTENSIONS)
            }
        )
    
    # 3. Fayl turi tekshirish (magic bytes)
    file.seek(0)
    file_header = file.read(12)  # Birinchi 12 bayt
    
    if not file_header:
        raise ValidationError(_("Fayl bo'sh yoki o'qib bo'lmaydi."))
    
    # Magic bytes bilan tekshirish
    mime_type = None
    for signature, detected_mime in MIME_SIGNATURES.items():
        if file_header.startswith(signature):
            mime_type = detected_mime
            break
    
    # WebP uchun alohida tekshirish (RIFF signature'dan keyin "WEBP" bo'lishi kerak)
    if file_header.startswith(b'RIFF') and len(file_header) >= 12 and file_header[8:12] == b'WEBP':
        mime_type = 'image/webp'
    
    if not mime_type:
        raise ValidationError(
            _("Fayl soxta yoki nomaqbul fayl turi. Rasm faylini yuklang (JPG, PNG, GIF, WebP).")
        )
    
    if mime_type not in ALLOWED_IMAGE_MIMES:
        raise ValidationError(
            _("Fayl MIME type ruxsat berilmagan: %(mime_type)s") % {
                'mime_type': mime_type
            }
        )
    
    # 4. Kengaytma va MIME type moslik tekshirish
    ext_to_mime = {
        'jpg': {'image/jpeg'},
        'jpeg': {'image/jpeg'},
        'png': {'image/png'},
        'gif': {'image/gif'},
        'webp': {'image/webp'},
    }
    
    if mime_type not in ext_to_mime.get(ext, set()):
        raise ValidationError(
            _("Fayl kengaytmasi (%(ext)s) va MIME type (%(mime_type)s) mos kelmaydi. "
              "Soxta fayl bo'lishi mumkin.") % {
                'ext': ext,
                'mime_type': mime_type
            }
        )
    
    # Fayl pointerini qayta 0'ga qo'yish (keyingi o'qish uchun)
    file.seek(0)


def generate_image_filename(original_file):
    """
    Rasm fayliga xavfsiz uuid nomi yaratish.
    
    Args:
        original_file: Django UploadedFile object yoki string nomi
    
    Returns:
        Yangi fayl nomi uuid bilan (masalan: "a1b2c3d4-e5f6-7a8b-9c0d-e1f2a3b4c5d6.jpg")
    """
    # Agar file object bo'lsa, .name atributini olish
    filename = getattr(original_file, 'name', original_file) if not isinstance(original_file, str) else original_file
    
    if not filename:
        return f"{uuid.uuid4()}.jpg"
    
    # Kengaytmasini olish
    ext = filename.split('.')[-1].lower() if '.' in filename else 'jpg'
    
    # Ruxsat etilgan kengaytma emasini tekshirish
    if ext not in ALLOWED_IMAGE_EXTENSIONS:
        ext = 'jpg'  # Default
    
    # Uuid bilan yangi nomi
    return f"{uuid.uuid4()}.{ext}"


def validate_generic_file(file, max_size=MAX_FILE_SIZE, allowed_extensions=None):
    """
    Umumiy fayl validatsiyasi (rasm emas).
    
    Args:
        file: Django UploadedFile object
        max_size: Maksimal fayl hajmi (bayt)
        allowed_extensions: Ruxsat etilgan kengaytmalar (kichik harfda)
    
    Raises:
        ValidationError: Agar validatsiya qilmasa
    """
    
    if not file:
        raise ValidationError(_("Fayl topilmadi."))
    
    # Fayl hajmini tekshirish
    if file.size > max_size:
        max_size_mb = max_size / (1024 * 1024)
        raise ValidationError(
            _("Fayl hajmi juda katta. Maksimal %(max_size).1f MB ruxsat berilgan.") % {
                'max_size': max_size_mb
            }
        )
    
    # Fayl nomini tekshirish
    file_name = file.name.lower()
    if '.' not in file_name:
        raise ValidationError(_("Fayl nomi kengaytmasiz."))
    
    ext = file_name.split('.')[-1]
    
    # Kengaytmasini tekshirish
    if allowed_extensions and ext not in allowed_extensions:
        raise ValidationError(
            _("Fayl turi ruxsat berilmagan. Ruxsat berilgan turlar: %(allowed)s") % {
                'allowed': ', '.join(allowed_extensions)
            }
        )
