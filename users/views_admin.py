from datetime import timedelta
from django.db import transaction
from django.utils import timezone
from django.db.models import Count, Q
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import permissions, status, serializers
from drf_spectacular.utils import extend_schema, OpenApiResponse

from users.models import User, City, District, AdminAction
from users.telegram_notify import (
    notify_listing_approved,
    notify_listing_rejected,
    notify_user_blocked,
)
from listings.models import Listing
from reports.models import Report


class AdminListingSerializer(serializers.ModelSerializer):
    city_name = serializers.CharField(source='city.name', read_only=True)
    district_name = serializers.CharField(source='district.name', read_only=True)
    author_name = serializers.SerializerMethodField()
    author_phone = serializers.CharField(source='author.phone_number', read_only=True)
    author_email = serializers.CharField(source='author.email', read_only=True)
    author_verified = serializers.BooleanField(source='author.is_verified', read_only=True)
    main_photo = serializers.SerializerMethodField()

    class Meta:
        model = Listing
        fields = [
            'id',
            'title',
            'price',
            'currency',
            'listing_type',
            'gender_preference',
            'capacity',
            'total_residents',
            'rooms_count',
            'floor',
            'total_floors',
            'city_name',
            'district_name',
            'address_line',
            'status',
            'moderation_status',
            'rejection_reason',
            'created_at',
            'updated_at',
            'deleted_at',
            'author_id',
            'author_name',
            'author_phone',
            'author_email',
            'author_verified',
            'main_photo',
        ]

    def get_author_name(self, obj):
        return f"{obj.author.first_name} {obj.author.last_name or ''}".strip() or "Noma'lum"

    def get_main_photo(self, obj):
        photos = list(obj.photos.all())
        if not photos:
            return None
        main = next((p for p in photos if p.is_main), photos[0])
        request = self.context.get('request')
        if request and main.image:
            return request.build_absolute_uri(main.image.url)
        return main.image.url if main.image else None


class AdminUserSerializer(serializers.ModelSerializer):
    full_name = serializers.SerializerMethodField()
    city_name = serializers.CharField(source='city.name', read_only=True)
    listings_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = User
        fields = [
            'id',
            'email',
            'phone_number',
            'first_name',
            'last_name',
            'full_name',
            'role',
            'is_verified',
            'is_active',
            'is_staff',
            'is_superuser',
            'city_name',
            'date_joined',
            'listings_count',
        ]

    def get_full_name(self, obj):
        return f"{obj.first_name} {obj.last_name or ''}".strip() or obj.email


class AdminReportSerializer(serializers.ModelSerializer):
    reporter_name = serializers.SerializerMethodField()
    reporter_email = serializers.CharField(source='reporter.email', read_only=True)
    reported_listing_title = serializers.CharField(source='reported_listing.title', read_only=True)
    reported_user_name = serializers.SerializerMethodField()
    description = serializers.SerializerMethodField()
    admin_notes = serializers.CharField(source='moderator_notes', read_only=True)

    class Meta:
        model = Report
        fields = [
            'id',
            'reason',
            'description',
            'status',
            'admin_notes',
            'created_at',
            'reporter_id',
            'reporter_name',
            'reporter_email',
            'reported_listing_id',
            'reported_listing_title',
            'reported_user_id',
            'reported_user_name',
        ]

    def get_description(self, obj):
        return ""

    def get_reporter_name(self, obj):
        if not obj.reporter:
            return "Anonim"
        return f"{obj.reporter.first_name} {obj.reporter.last_name or ''}".strip()

    def get_reported_user_name(self, obj):
        if not obj.reported_user:
            return None
        return f"{obj.reported_user.first_name} {obj.reported_user.last_name or ''}".strip()


class AdminActionSerializer(serializers.ModelSerializer):
    admin_name = serializers.SerializerMethodField()
    admin_email = serializers.CharField(source='admin.email', read_only=True, allow_null=True)
    action_display = serializers.CharField(source='get_action_display', read_only=True)

    class Meta:
        model = AdminAction
        fields = [
            'id',
            'admin',
            'admin_name',
            'admin_email',
            'action',
            'action_display',
            'target_type',
            'target_id',
            'reason',
            'created_at',
        ]

    def get_admin_name(self, obj):
        if not obj.admin:
            return "Noma'lum"
        return f"{obj.admin.first_name} {obj.admin.last_name or ''}".strip() or obj.admin.email


# --- HELPERS ---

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

def paginate_queryset(qs, request, default_limit=20, max_limit=100):
    """So'rov parametrlaridan limit/offset ajratib querysetni sahifalaydi."""
    try:
        limit = int(request.query_params.get('limit', default_limit))
    except (TypeError, ValueError):
        limit = default_limit
    limit = max(1, min(limit, max_limit))

    try:
        offset = int(request.query_params.get('offset', 0))
    except (TypeError, ValueError):
        offset = 0
    offset = max(0, offset)

    total = qs.count()
    items = qs[offset:offset + limit]
    return total, items


# --- VIEWS ---

@extend_schema(tags=['Admin Moderatsiya'], summary="Platforma statistikasi")
class AdminStatsView(APIView):
    permission_classes = [permissions.IsAdminUser]

    def get(self, request):
        now = timezone.now()
        seven_days_ago = now - timedelta(days=7)
        not_deleted = Listing.objects.filter(deleted_at__isnull=True)

        listings_by_city = list(
            not_deleted.values('city__name')
            .annotate(count=Count('id'))
            .order_by('-count')
        )

        return Response({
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
        })


@extend_schema(tags=['Admin Moderatsiya'], summary="E'lonlar ro'yxati (Moderatsiya uchun)")
class AdminListingsView(APIView):
    permission_classes = [permissions.IsAdminUser]

    def get(self, request):
        qs = (
            Listing.objects.all()
            .select_related('city', 'district', 'author')
            .prefetch_related('photos')
            .order_by('-created_at')
        )

        mod_status = request.query_params.get('moderation_status', '').strip()
        deleted_param = request.query_params.get('deleted', '').strip().lower()

        if mod_status == 'deleted' or deleted_param == 'true':
            qs = qs.filter(deleted_at__isnull=False)
        else:
            qs = qs.filter(deleted_at__isnull=True)
            if mod_status and mod_status != 'all':
                qs = qs.filter(moderation_status=mod_status)

        search = (request.query_params.get('search') or '').strip()
        if search:
            qs = qs.filter(
                Q(title__icontains=search)
                | Q(author__first_name__icontains=search)
                | Q(author__email__icontains=search)
                | Q(author__phone_number__icontains=search)
            )

        total, items = paginate_queryset(qs, request)
        serializer = AdminListingSerializer(items, many=True, context={'request': request})
        return Response({
            'count': total,
            'results': serializer.data,
        })


@extend_schema(tags=['Admin Moderatsiya'], summary="E'lonni tasdiqlash (Approve)")
class AdminListingApproveView(APIView):
    permission_classes = [permissions.IsAdminUser]

    def post(self, request, pk):
        try:
            listing = Listing.objects.select_related('author').get(pk=pk)
        except Listing.DoesNotExist:
            return Response({'error': "E'lon topilmadi"}, status=status.HTTP_404_NOT_FOUND)

        if listing.deleted_at is not None:
            return Response({'error': "O'chirilgan e'lonni tasdiqlab bo'lmaydi"}, status=status.HTTP_400_BAD_REQUEST)

        with transaction.atomic():
            listing.moderation_status = Listing.ModerationStatus.APPROVED
            listing.status = Listing.Status.ACTIVE
            listing.rejection_reason = ''
            listing.save(update_fields=['moderation_status', 'status', 'rejection_reason', 'updated_at'])
            record_admin_action(request.user, AdminAction.ActionType.APPROVE, 'listing', listing.id)
            notify_listing_approved(listing)

        return Response({
            'message': "E'lon muvaffaqiyatli tasdiqlandi",
            'listing': AdminListingSerializer(listing, context={'request': request}).data,
        })


@extend_schema(tags=['Admin Moderatsiya'], summary="E'lonni rad etish (Reject)")
class AdminListingRejectView(APIView):
    permission_classes = [permissions.IsAdminUser]

    def post(self, request, pk):
        try:
            listing = Listing.objects.select_related('author').get(pk=pk)
        except Listing.DoesNotExist:
            return Response({'error': "E'lon topilmadi"}, status=status.HTTP_404_NOT_FOUND)

        if listing.deleted_at is not None:
            return Response({'error': "O'chirilgan e'lonni rad etib bo'lmaydi"}, status=status.HTTP_400_BAD_REQUEST)

        reason = request.data.get('reason', '').strip()
        with transaction.atomic():
            listing.moderation_status = Listing.ModerationStatus.REJECTED
            listing.rejection_reason = reason
            listing.save(update_fields=['moderation_status', 'rejection_reason', 'updated_at'])
            record_admin_action(request.user, AdminAction.ActionType.REJECT, 'listing', listing.id, reason=reason)
            notify_listing_rejected(listing, reason)

        return Response({
            'message': "E'lon rad etildi",
            'listing': AdminListingSerializer(listing, context={'request': request}).data,
        })


@extend_schema(tags=['Admin Moderatsiya'], summary="E'lonni soft-delete qilish")
class AdminListingDeleteView(APIView):
    permission_classes = [permissions.IsAdminUser]

    def delete(self, request, pk):
        try:
            listing = Listing.objects.get(pk=pk)
        except Listing.DoesNotExist:
            return Response({'error': "E'lon topilmadi"}, status=status.HTTP_404_NOT_FOUND)

        if listing.deleted_at is not None:
            return Response({'error': "E'lon allaqachon o'chirilgan"}, status=status.HTTP_400_BAD_REQUEST)

        with transaction.atomic():
            listing.deleted_at = timezone.now()
            listing.status = Listing.Status.CLOSED
            listing.save(update_fields=['deleted_at', 'status', 'updated_at'])
            record_admin_action(request.user, AdminAction.ActionType.DELETE, 'listing', listing.id)
        return Response({
            'message': "E'lon muvaffaqiyatli o'chirildi",
            'deleted_at': listing.deleted_at,
        })


@extend_schema(tags=['Admin Moderatsiya'], summary="Foydalanuvchilar ro'yxati")
class AdminUsersView(APIView):
    permission_classes = [permissions.IsAdminUser]

    def get(self, request):
        qs = (
            User.objects.all()
            .annotate(listings_count=Count('listings', filter=Q(listings__deleted_at__isnull=True)))
            .select_related('city')
            .order_by('-date_joined')
        )

        search = (request.query_params.get('search') or '').strip()
        if search:
            qs = qs.filter(
                Q(first_name__icontains=search)
                | Q(last_name__icontains=search)
                | Q(email__icontains=search)
                | Q(phone_number__icontains=search)
            )

        is_verified = request.query_params.get('is_verified')
        if is_verified is not None and is_verified != '':
            qs = qs.filter(is_verified=is_verified.lower() == 'true')

        is_active = request.query_params.get('is_active')
        if is_active is not None and is_active != '':
            qs = qs.filter(is_active=is_active.lower() == 'true')

        total, items = paginate_queryset(qs, request)
        serializer = AdminUserSerializer(items, many=True)
        return Response({
            'count': total,
            'results': serializer.data,
        })


@extend_schema(tags=['Admin Moderatsiya'], summary="Foydalanuvchi tasdiqlanganlik holatini o'zgartirish")
class AdminUserToggleVerifyView(APIView):
    permission_classes = [permissions.IsAdminUser]

    def post(self, request, pk):
        try:
            user = User.objects.get(pk=pk)
        except User.DoesNotExist:
            return Response({'error': "Foydalanuvchi topilmadi"}, status=status.HTTP_404_NOT_FOUND)

        with transaction.atomic():
            user.is_verified = not user.is_verified
            user.save(update_fields=['is_verified'])
            action_type = AdminAction.ActionType.VERIFY if user.is_verified else AdminAction.ActionType.UNVERIFY
            record_admin_action(request.user, action_type, 'user', user.id)

        return Response({
            'message': f"Foydalanuvchi {'tasdiqlandi' if user.is_verified else 'tasdiqlanmagan holatga o‘tkazildi'}",
            'is_verified': user.is_verified,
        })


@extend_schema(tags=['Admin Moderatsiya'], summary="Foydalanuvchini bloklash / ochish")
class AdminUserToggleBlockView(APIView):
    permission_classes = [permissions.IsAdminUser]

    def post(self, request, pk):
        try:
            user = User.objects.get(pk=pk)
        except User.DoesNotExist:
            return Response({'error': "Foydalanuvchi topilmadi"}, status=status.HTTP_404_NOT_FOUND)

        if user.is_superuser:
            return Response({'error': "Superadminga ta'sir o'tkazib bo'lmaydi"}, status=status.HTTP_400_BAD_REQUEST)

        with transaction.atomic():
            user.is_active = not user.is_active
            user.save(update_fields=['is_active'])
            action_type = AdminAction.ActionType.UNBLOCK if user.is_active else AdminAction.ActionType.BLOCK
            record_admin_action(request.user, action_type, 'user', user.id)
            if not user.is_active:
                notify_user_blocked(user)

        return Response({
            'message': f"Foydalanuvchi {'faollashtirildi' if user.is_active else 'bloklandi'}",
            'is_active': user.is_active,
        })


@extend_schema(tags=['Admin Moderatsiya'], summary="Shikoyatlar ro'yxati")
class AdminReportsView(APIView):
    permission_classes = [permissions.IsAdminUser]

    def get(self, request):
        qs = (
            Report.objects.all()
            .select_related('reporter', 'reported_listing', 'reported_user')
            .order_by('-created_at')
        )

        rep_status = (request.query_params.get('status') or '').strip()
        if rep_status and rep_status != 'all':
            qs = qs.filter(status=rep_status)

        search = (request.query_params.get('search') or '').strip()
        if search:
            qs = qs.filter(
                Q(reason__icontains=search)
                | Q(moderator_notes__icontains=search)
                | Q(reporter__first_name__icontains=search)
                | Q(reporter__email__icontains=search)
                | Q(reported_listing__title__icontains=search)
            )

        total, items = paginate_queryset(qs, request)
        serializer = AdminReportSerializer(items, many=True)
        return Response({
            'count': total,
            'results': serializer.data,
        })


@extend_schema(tags=['Admin Moderatsiya'], summary="Shikoyat holatini o'zgartirish")
class AdminReportUpdateStatusView(APIView):
    permission_classes = [permissions.IsAdminUser]

    def post(self, request, pk):
        try:
            report = Report.objects.get(pk=pk)
        except Report.DoesNotExist:
            return Response({'error': "Shikoyat topilmadi"}, status=status.HTTP_404_NOT_FOUND)

        new_status = request.data.get('status')
        if new_status not in [Report.Status.NEW, Report.Status.IN_REVIEW, Report.Status.RESOLVED, Report.Status.DISMISSED]:
            return Response({'error': "Noto'g'ri status"}, status=status.HTTP_400_BAD_REQUEST)

        with transaction.atomic():
            report.status = new_status
            if 'admin_notes' in request.data:
                report.moderator_notes = request.data['admin_notes']
            report.save(update_fields=['status', 'moderator_notes'])
            notes = request.data.get('admin_notes') or ''
            reason_text = f"{new_status}: {notes}" if notes else new_status
            record_admin_action(request.user, AdminAction.ActionType.REPORT_STATUS, 'report', report.id, reason=reason_text)

        return Response({
            'message': "Shikoyat holati yangilandi",
            'report': AdminReportSerializer(report).data,
        })


@extend_schema(tags=['Admin Moderatsiya'], summary="Admin amallari tarixi")
class AdminActionsView(APIView):
    permission_classes = [permissions.IsAdminUser]

    def get(self, request):
        qs = AdminAction.objects.all().select_related('admin').order_by('-created_at')

        admin_param = (request.query_params.get('admin') or '').strip()
        if admin_param:
            if admin_param.isdigit():
                qs = qs.filter(admin_id=int(admin_param))
            else:
                qs = qs.filter(
                    Q(admin__email__icontains=admin_param)
                    | Q(admin__first_name__icontains=admin_param)
                    | Q(admin__last_name__icontains=admin_param)
                )

        action_param = (request.query_params.get('action') or '').strip()
        if action_param and action_param != 'all':
            qs = qs.filter(action=action_param)

        total, items = paginate_queryset(qs, request)
        serializer = AdminActionSerializer(items, many=True)
        return Response({
            'count': total,
            'results': serializer.data,
        })


CITIES_DATA = {
    "Toshkent": ["Yunusobod", "Chilonzor", "Yakkasaroy", "Mirzo Ulug'bek", "Shayxontohur",
                 "Uchtepa", "Olmazor", "Bektemir", "Sergeli", "Yangihayot", "Mirobod", "Hamza"],
    "Samarqand": ["Samarqand shahri", "Urgut", "Bulungur", "Kattaqo'rg'on", "Narpay", "Paxtachi", "Payariq", "Pastdarg'om"],
    "Buxoro": ["Buxoro shahri", "G'ijduvon", "Kogon", "Qorovulbozor", "Romitan", "Shofirkon", "Vobkent"],
    "Andijon": ["Andijon shahri", "Asaka", "Baliqchi", "Bo'z", "Jalaquduq", "Marhamat", "Oltinkul", "Paxtaobod", "Qo'rg'ontepa", "Shahrixon", "Xo'jaobod"],
    "Namangan": ["Namangan shahri", "Chortoq", "Chust", "Kosonsoy", "Mingbuloq", "Norin", "Pop", "To'raqo'rg'on", "Uchqo'rg'on", "Uychi", "Yangiqo'rg'on"],
    "Farg'ona": ["Farg'ona shahri", "Beshariq", "Bog'dod", "Buvayda", "Dang'ara", "Furqat", "Qo'shtepa", "Quva", "Rishton", "So'x", "Toshloq", "Uchko'prik", "Yozyovon"],
    "Qashqadaryo": ["Qarshi", "Chiroqchi", "Dehqonobod", "G'uzor", "Kamashi", "Kasbi", "Kitob", "Koson", "Mirishkor", "Muborak", "Nishon", "Shahrisabz"],
    "Surxondaryo": ["Termiz", "Angor", "Bandixon", "Boysun", "Denov", "Jarqo'rg'on", "Qiziriq", "Qumqo'rg'on", "Muzrabot", "Oltinsoy", "Sariosiyo", "Sherobod", "Uzun"],
    "Xorazm": ["Urganch", "Bog'ot", "Gurlan", "Xonqa", "Xiva", "Hazorasp", "Shovot", "Tuproqqal'a", "Yangiariq", "Yangibozor"],
    "Jizzax": ["Jizzax shahri", "Arnasoy", "Baxmal", "Do'stlik", "Forish", "G'allaorol", "Mirzacho'l", "Paxtakor", "Sharof Rashidov", "Yangiobod", "Zafarobod"],
    "Sirdaryo": ["Guliston", "Boyovut", "Mirzaobod", "Oqoltin", "Sardoba", "Sayxunobod", "Shirin", "Xovos"],
    "Navoiy": ["Navoiy shahri", "Karmana", "Konimex", "Navbahor", "Nurota", "Tomdi", "Uchquduq", "Xatirchi", "Zarafshon"],
    "Qoraqalpog'iston": ["Nukus", "Amudaryo", "Beruniy", "Chimboy", "Ellikkala", "Kegeyli", "Mo'ynoq", "Nukus tumani", "Qanliko'l", "Qo'ng'irot", "Shumanay", "Taxtako'pir", "To'rtko'l", "Xo'jayli"],
}


class AdminSeedCitiesView(APIView):
    """Shaharlar va tumanlarni bazaga qo'shadi (faqat superuser)."""
    permission_classes = [permissions.IsAdminUser]

    def post(self, request):
        if not request.user.is_superuser:
            return Response({'error': "Faqat superuser"}, status=status.HTTP_403_FORBIDDEN)

        created_cities = 0
        created_districts = 0
        city_list = []

        for city_name, districts in CITIES_DATA.items():
            city, city_created = City.objects.get_or_create(name=city_name)
            if city_created:
                created_cities += 1
            for district_name in districts:
                _, dist_created = District.objects.get_or_create(city=city, name=district_name)
                if dist_created:
                    created_districts += 1
            city_list.append({'id': city.id, 'name': city.name})

        return Response({
            'message': f"{created_cities} ta yangi shahar, {created_districts} ta tuman qo'shildi.",
            'total_cities': City.objects.count(),
            'total_districts': District.objects.count(),
            'cities': city_list,
        })
