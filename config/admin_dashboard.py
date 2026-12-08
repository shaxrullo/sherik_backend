from datetime import timedelta
from django.core.exceptions import PermissionDenied
from django.db.models import Count
from django.db.models.functions import TruncDate
from django.http import HttpResponseRedirect
from django.urls import reverse
from django.utils import timezone


GROUP_SPEC = (
    ('Moderatsiya', 'listings', (('listings', 'listing'), ('reports', 'report'))),
    ('Foydalanuvchilar', 'users', (('users', 'user'),)),
)
OTHER_PRIORITY = (('auth', 'group'), ('favorites', 'favorite'), ('listings', 'listingphoto'))


def _calc_7d_delta(queryset, date_field: str, now) -> dict:
    """Oxirgi 7 kunni undan oldingi 7 kun bilan solishtiradi."""
    seven_days_ago = now - timedelta(days=7)
    fourteen_days_ago = now - timedelta(days=14)

    last_7 = queryset.filter(**{f'{date_field}__gte': seven_days_ago}).count()
    prev_7 = queryset.filter(
        **{f'{date_field}__gte': fourteen_days_ago, f'{date_field}__lt': seven_days_ago}
    ).count()
    diff = last_7 - prev_7

    if diff > 0:
        return {'last_7': last_7, 'diff': diff, 'label': f'+{diff}', 'tone': 'up'}
    if diff < 0:
        return {'last_7': last_7, 'diff': diff, 'label': str(diff), 'tone': 'down'}
    return {'last_7': last_7, 'diff': 0, 'label': '0', 'tone': 'flat'}


def _build_30d_chart(now) -> dict:
    """Oxirgi 30 kun uchun kunlik foydalanuvchi va e'lonlar statistikasi."""
    from listings.models import Listing
    from users.models import User

    today = timezone.localdate(now)
    days = [today - timedelta(days=offset) for offset in range(29, -1, -1)]
    start_dt = now - timedelta(days=30)

    user_rows = (
        User.objects.filter(date_joined__gte=start_dt)
        .annotate(day=TruncDate('date_joined'))
        .values('day')
        .annotate(total=Count('id'))
    )
    listing_rows = (
        Listing.objects.filter(created_at__gte=start_dt, deleted_at__isnull=True)
        .annotate(day=TruncDate('created_at'))
        .values('day')
        .annotate(total=Count('id'))
    )

    users_by_day = {row['day']: row['total'] for row in user_rows if row['day']}
    listings_by_day = {row['day']: row['total'] for row in listing_rows if row['day']}

    return {
        'labels': [d.strftime('%d.%m') for d in days],
        'users': [users_by_day.get(d, 0) for d in days],
        'listings': [listings_by_day.get(d, 0) for d in days],
    }


def build_grouped_app_list(raw_apps: list[dict]) -> list[dict]:
    """Admin menyusini Moderatsiya, Foydalanuvchilar va qisqartirilgan Boshqa guruhlariga ajratadi."""
    model_map = {}
    app_urls = {}

    for app in raw_apps:
        app_label = app.get('app_label', '')
        app_urls[app_label] = app.get('app_url', '')
        for model in app.get('models', []):
            obj_name = (model.get('object_name') or '').lower()
            model_map[(app_label, obj_name)] = model

    used_keys = set()
    grouped = []

    for title, url_app_label, items in GROUP_SPEC:
        models = []
        for key in items:
            if key in model_map:
                models.append(model_map[key])
                used_keys.add(key)
        if models:
            grouped.append({
                'name': title,
                'app_label': url_app_label,
                'app_url': app_urls.get(url_app_label) or next(iter(app_urls.values()), ''),
                'has_module_perms': True,
                'is_collapsed': False,
                'models': models,
            })

    other_models = []
    for key in OTHER_PRIORITY:
        if key in model_map:
            other_models.append(model_map[key])
            used_keys.add(key)

    for key, model in model_map.items():
        if key not in used_keys:
            other_models.append(model)

    if other_models:
        fallback_url = (
            app_urls.get('auth')
            or app_urls.get('favorites')
            or next(iter(app_urls.values()), '')
        )
        grouped.append({
            'name': 'Boshqa',
            'app_label': 'other',
            'app_url': fallback_url,
            'has_module_perms': True,
            'is_collapsed': True,
            'models': other_models,
        })

    return grouped


def _handle_dashboard_action(request, admin_site):
    """Dashboard tugmalari orqali mavjud ModelAdmin actionlarni bajaradi."""
    from listings.models import Listing
    from reports.models import Report

    action_name = request.POST.get('dashboard_action')
    if not action_name:
        return None

    try:
        target_id = int(request.POST.get('target_id', ''))
    except (TypeError, ValueError):
        return HttpResponseRedirect(request.get_full_path())

    listing_admin = admin_site._registry.get(Listing)
    report_admin = admin_site._registry.get(Report)

    if action_name in ('approve_listing', 'reject_listing'):
        listing = Listing.objects.filter(pk=target_id, deleted_at__isnull=True).first()
        if not listing or not listing_admin:
            return HttpResponseRedirect(request.get_full_path())
        if not listing_admin.has_change_permission(request, listing):
            raise PermissionDenied
        queryset = Listing.objects.filter(pk=listing.pk)
        if action_name == 'approve_listing':
            listing_admin.approve_listings(request, queryset)
        else:
            listing_admin.reject_listings(request, queryset)
        return HttpResponseRedirect(request.get_full_path())

    if action_name in ('approve_report', 'reject_report'):
        report = Report.objects.select_related('reported_listing', 'reported_user').filter(pk=target_id).first()
        if not report or not report_admin:
            return HttpResponseRedirect(request.get_full_path())
        if not report_admin.has_change_permission(request, report):
            raise PermissionDenied
        queryset = Report.objects.filter(pk=report.pk)
        if action_name == 'reject_report':
            report_admin.dismiss_reports(request, queryset)
        elif report.reported_listing_id:
            report_admin.hide_reported_listing(request, queryset)
        elif report.reported_user_id:
            report_admin.block_reported_user(request, queryset)
        else:
            report_admin.mark_in_review(request, queryset)
        return HttpResponseRedirect(request.get_full_path())

    return None


def build_dashboard_context(request, admin_site) -> dict:
    """Admin bosh sahifasi uchun KPI kartalar, navbatlar va 30 kunlik grafik ma'lumotlari."""
    from listings.models import Listing
    from reports.models import Report
    from users.models import User

    now = timezone.now()
    seven_days_ago = now - timedelta(days=7)

    total_users = User.objects.count()
    verified_users = User.objects.filter(is_verified=True).count()
    verified_percent = round((verified_users * 100) / total_users) if total_users else 0

    non_deleted_listings = Listing.objects.filter(deleted_at__isnull=True)
    active_listings_qs = non_deleted_listings.filter(
        status=Listing.Status.ACTIVE,
        moderation_status=Listing.ModerationStatus.APPROVED,
    )
    pending_listings_qs = non_deleted_listings.filter(
        moderation_status=Listing.ModerationStatus.PENDING,
    )
    new_reports_qs = Report.objects.filter(status=Report.Status.NEW)

    users_delta = _calc_7d_delta(User.objects.all(), 'date_joined', now)
    pending_delta = _calc_7d_delta(pending_listings_qs, 'created_at', now)
    active_delta = _calc_7d_delta(active_listings_qs, 'created_at', now)
    reports_delta = _calc_7d_delta(new_reports_qs, 'created_at', now)

    users_url = reverse('admin:users_user_changelist')
    listings_url = reverse('admin:listings_listing_changelist')
    reports_url = reverse('admin:reports_report_changelist')

    kpi_cards = [
        {
            'title': 'Foydalanuvchilar',
            'value': total_users,
            'subtitle': f"Tasdiqlangan: {verified_users} / {total_users} ({verified_percent}%)",
            'delta': users_delta,
            'url': users_url,
        },
        {
            'title': "Kutilayotgan e'lonlar",
            'value': pending_listings_qs.count(),
            'subtitle': 'Moderatsiyada tekshiruv kutmoqda',
            'delta': pending_delta,
            'url': f'{listings_url}?moderation_status__exact=pending',
        },
        {
            'title': "Faol e'lonlar",
            'value': active_listings_qs.count(),
            'subtitle': "Ommaviy qidiruvda ko'rinmoqda",
            'delta': active_delta,
            'url': f'{listings_url}?status__exact=active&moderation_status__exact=approved',
        },
        {
            'title': 'Yangi shikoyatlar',
            'value': new_reports_qs.count(),
            'subtitle': "Moderator ko'rigini kutmoqda",
            'delta': reports_delta,
            'url': f'{reports_url}?status__exact=new',
        },
    ]

    listing_admin = admin_site._registry.get(Listing)
    report_admin = admin_site._registry.get(Report)

    return {
        'stats': {
            'total_users': total_users,
            'verified_users': verified_users,
            'verified_percent': verified_percent,
            'active_listings': kpi_cards[2]['value'],
            'pending_listings': kpi_cards[1]['value'],
            'new_reports': kpi_cards[3]['value'],
            'last_7_days_listings': non_deleted_listings.filter(created_at__gte=seven_days_ago).count(),
            'last_7_days_users': users_delta['last_7'],
        },
        'kpi_cards': kpi_cards,
        'pending_items': list(
            pending_listings_qs.select_related('author', 'city').order_by('-created_at')[:5]
        ),
        'new_report_items': list(
            new_reports_qs.select_related('reporter', 'reported_listing', 'reported_user').order_by('-created_at')[:5]
        ),
        'can_moderate_listings': bool(listing_admin and listing_admin.has_change_permission(request)),
        'can_moderate_reports': bool(report_admin and report_admin.has_change_permission(request)),
        'chart_payload': _build_30d_chart(now),
    }


def configure_admin_site(admin_site):
    """Django AdminSite index va menyu guruhlashini xavfsiz o'rnatadi."""
    if getattr(admin_site, '_sherik_dashboard_configured', False):
        return

    original_index = admin_site.index
    original_get_app_list = admin_site.get_app_list

    def custom_get_app_list(request, app_label=None):
        raw_apps = original_get_app_list(request, app_label=app_label)
        if app_label is not None:
            return raw_apps
        return build_grouped_app_list(raw_apps)

    def custom_index(request, extra_context=None):
        if request.method == 'POST' and request.POST.get('dashboard_action'):
            redirect_response = _handle_dashboard_action(request, admin_site)
            if redirect_response is not None:
                return redirect_response

        context_data = extra_context.copy() if extra_context else {}
        try:
            context_data.update(build_dashboard_context(request, admin_site))
        except Exception:
            context_data.setdefault('stats', {})
            context_data.setdefault('kpi_cards', [])
            context_data.setdefault('pending_items', [])
            context_data.setdefault('new_report_items', [])
            context_data.setdefault('chart_payload', {'labels': [], 'users': [], 'listings': []})

        return original_index(request, extra_context=context_data)

    admin_site.get_app_list = custom_get_app_list
    admin_site.index = custom_index
    admin_site.site_header = "Sherik Topish — Moderatsiya va Boshqaruv Paneli"
    admin_site.site_title = "Sherik Topish Admin"
    admin_site.index_title = "Boshqaruv Paneli va Jonli Ko'rsatkichlar"
    admin_site._sherik_dashboard_configured = True

