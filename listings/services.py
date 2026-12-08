from django.utils import timezone


def apply_listing_moderation(author, current_status=None, moderated_at=None):
    """Yangi e'lon uchun boshlang'ich moderatsiya holati va vaqtini aniqlaydi."""
    from listings.models import Listing

    if author and (getattr(author, 'is_verified', False) or getattr(author, 'is_staff', False)):
        if current_status in (None, Listing.ModerationStatus.PENDING):
            return Listing.ModerationStatus.APPROVED, moderated_at or timezone.now()
        return current_status, moderated_at

    return current_status or Listing.ModerationStatus.PENDING, moderated_at

