from datetime import timedelta
from django.db import transaction
from django.db.models import Count
from django.utils import timezone

from listings.models import Listing
from reports.models import Report
from users.models import AdminAction, User
from users.telegram_notify import (
    notify_listing_approved,
    notify_listing_rejected,
    notify_user_blocked,
)


def record_admin_action(admin_user, action: str, target_type: str, target_id: int, reason: str | None = None):
    """Har bir admin amalini AdminAction jadvaliga yozadi."""
    clean_reason = reason.strip() if isinstance(reason, str) else reason
    if clean_reason == "":
        clean_reason = None
    return AdminAction.objects.create(
        admin=admin_user if getattr(admin_user, 'is_authenticated', False) else None,
        action=action,
        target_type=target_type,
        target_id=target_id,
        reason=clean_reason,
    )


def get_admin_platform_stats() -> dict:
    """Platforma statistikasi va moderatsiya sonlarini qaytaradi."""
    now = timezone.now()
    seven_days_ago = now - timedelta(days=7)
    not_deleted = Listing.objects.filter(deleted_at__isnull=True)

    listings_by_city = list(
        not_deleted.values('city__name')
        .annotate(count=Count('id'))
        .order_by('-count')
    )

    return {
        'total_users': User.objects.count(),
        'verified_users': User.objects.filter(is_verified=True).count(),
        'blocked_users': User.objects.filter(is_active=False).count(),
        'active_listings': not_deleted.filter(
            status=Listing.Status.ACTIVE,
            moderation_status=Listing.ModerationStatus.APPROVED,
        ).count(),
        'pending_listings': not_deleted.filter(
            moderation_status=Listing.ModerationStatus.PENDING,
        ).count(),
        'rejected_listings': not_deleted.filter(
            moderation_status=Listing.ModerationStatus.REJECTED,
        ).count(),
        'deleted_listings': Listing.objects.filter(deleted_at__isnull=False).count(),
        'new_reports': Report.objects.filter(status=Report.Status.NEW).count(),
        'in_review_reports': Report.objects.filter(status=Report.Status.IN_REVIEW).count(),
        'last_7_days_listings': not_deleted.filter(created_at__gte=seven_days_ago).count(),
        'last_7_days_users': User.objects.filter(date_joined__gte=seven_days_ago).count(),
        'listings_by_city': listings_by_city,
    }


def approve_listing_as_admin(admin_user, pk: int):
    """E'lonni admin nomidan tasdiqlaydi, audit yozadi va muallifga xabar yuboradi."""
    try:
        listing = Listing.objects.select_related('author').get(pk=pk)
    except Listing.DoesNotExist:
        return None, ("E'lon topilmadi", 404)

    if listing.deleted_at is not None:
        return None, ("O'chirilgan e'lonni tasdiqlab bo'lmaydi", 400)

    with transaction.atomic():
        listing.moderation_status = Listing.ModerationStatus.APPROVED
        listing.status = Listing.Status.ACTIVE
        listing.rejection_reason = ''
        listing.moderated_at = timezone.now()
        listing.save(update_fields=['moderation_status', 'status', 'rejection_reason', 'moderated_at', 'updated_at'])
        record_admin_action(admin_user, AdminAction.ActionType.APPROVE, 'listing', listing.id)
        notify_listing_approved(listing)

    return listing, None


def reject_listing_as_admin(admin_user, pk: int, reason: str = ''):
    """E'lonni admin nomidan rad etadi, audit yozadi va muallifga xabar yuboradi."""
    try:
        listing = Listing.objects.select_related('author').get(pk=pk)
    except Listing.DoesNotExist:
        return None, ("E'lon topilmadi", 404)

    if listing.deleted_at is not None:
        return None, ("O'chirilgan e'lonni rad etib bo'lmaydi", 400)

    clean_reason = (reason or '').strip()
    with transaction.atomic():
        listing.moderation_status = Listing.ModerationStatus.REJECTED
        listing.rejection_reason = clean_reason
        listing.moderated_at = timezone.now()
        listing.save(update_fields=['moderation_status', 'rejection_reason', 'moderated_at', 'updated_at'])
        record_admin_action(admin_user, AdminAction.ActionType.REJECT, 'listing', listing.id, reason=clean_reason)
        notify_listing_rejected(listing, clean_reason)

    return listing, None


def delete_listing_as_admin(admin_user, pk: int):
    """E'lonni admin nomidan soft-delete qiladi va audit yozadi."""
    try:
        listing = Listing.objects.get(pk=pk)
    except Listing.DoesNotExist:
        return None, ("E'lon topilmadi", 404)

    if listing.deleted_at is not None:
        return None, ("E'lon allaqachon o'chirilgan", 400)

    with transaction.atomic():
        listing.deleted_at = timezone.now()
        listing.status = Listing.Status.CLOSED
        listing.save(update_fields=['deleted_at', 'status', 'updated_at'])
        record_admin_action(admin_user, AdminAction.ActionType.DELETE, 'listing', listing.id)

    return listing, None


def toggle_user_verify_as_admin(admin_user, pk: int):
    """Foydalanuvchi ishonch belgisini (is_verified) almashtiradi va audit yozadi."""
    try:
        user = User.objects.get(pk=pk)
    except User.DoesNotExist:
        return None, ("Foydalanuvchi topilmadi", 404)

    with transaction.atomic():
        user.is_verified = not user.is_verified
        user.save(update_fields=['is_verified'])
        action_type = AdminAction.ActionType.VERIFY if user.is_verified else AdminAction.ActionType.UNVERIFY
        record_admin_action(admin_user, action_type, 'user', user.id)

    return user, None


def toggle_user_block_as_admin(admin_user, pk: int):
    """Foydalanuvchini bloklaydi yoki blokdan chiqaradi, audit yozadi."""
    try:
        user = User.objects.get(pk=pk)
    except User.DoesNotExist:
        return None, ("Foydalanuvchi topilmadi", 404)

    if user.is_superuser:
        return None, ("Superadminga ta'sir o'tkazib bo'lmaydi", 400)

    with transaction.atomic():
        user.is_active = not user.is_active
        user.save(update_fields=['is_active'])
        action_type = AdminAction.ActionType.UNBLOCK if user.is_active else AdminAction.ActionType.BLOCK
        record_admin_action(admin_user, action_type, 'user', user.id)
        if not user.is_active:
            notify_user_blocked(user)

    return user, None


def update_report_status_as_admin(admin_user, pk: int, new_status: str, admin_notes: str | None = None):
    """Shikoyat holatini yangilaydi va audit yozadi."""
    try:
        report = Report.objects.get(pk=pk)
    except Report.DoesNotExist:
        return None, ("Shikoyat topilmadi", 404)

    valid_statuses = [
        Report.Status.NEW,
        Report.Status.IN_REVIEW,
        Report.Status.RESOLVED,
        Report.Status.DISMISSED,
    ]
    if new_status not in valid_statuses:
        return None, ("Noto'g'ri status", 400)

    with transaction.atomic():
        report.status = new_status
        update_fields = ['status', 'moderator_notes']
        if admin_notes is not None:
            report.moderator_notes = admin_notes
        if getattr(admin_user, 'is_authenticated', False):
            report.reviewed_by = admin_user
            update_fields.append('reviewed_by')
        report.save(update_fields=update_fields)
        notes = admin_notes or ''
        reason_text = f"{new_status}: {notes}" if notes else new_status
        record_admin_action(admin_user, AdminAction.ActionType.REPORT_STATUS, 'report', report.id, reason=reason_text)

    return report, None

