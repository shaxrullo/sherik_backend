from django.utils import timezone


def apply_listing_moderation(author, current_status=None, moderated_at=None):
    """Yangi e'lon uchun boshlang'ich moderatsiya holati va vaqtini aniqlaydi."""
    from listings.models import Listing

    if author and (getattr(author, 'is_verified', False) or getattr(author, 'is_staff', False)):
        if current_status in (None, Listing.ModerationStatus.PENDING):
            return Listing.ModerationStatus.APPROVED, moderated_at or timezone.now()
        return current_status, moderated_at

    return current_status or Listing.ModerationStatus.PENDING, moderated_at


def get_public_listings_queryset():
    """Ommaviy ko'rinadigan faol, tasdiqlangan va o'chirilmagan e'lonlar querysetini qaytaradi."""
    from listings.models import Listing

    return (
        Listing.objects.filter(
            status=Listing.Status.ACTIVE,
            moderation_status=Listing.ModerationStatus.APPROVED,
            author__is_active=True,
            deleted_at__isnull=True,
        )
        .select_related('author', 'city', 'district')
        .prefetch_related('photos')
        .order_by('-created_at')
    )


def get_user_listings_queryset(user):
    """Foydalanuvchining o'chirilmagan o'z e'lonlari querysetini qaytaradi."""
    from listings.models import Listing

    return (
        Listing.objects.filter(author=user, deleted_at__isnull=True)
        .select_related('author', 'city', 'district')
        .prefetch_related('photos')
        .order_by('-created_at')
    )


def soft_delete_listing(listing):
    """E'lonni soft-delete qiladi (deleted_at belgilaydi va statusni yopadi)."""
    from listings.models import Listing

    if listing.deleted_at is not None:
        return listing
    listing.deleted_at = timezone.now()
    listing.status = Listing.Status.CLOSED
    listing.save(update_fields=['deleted_at', 'status', 'updated_at'])
    return listing

