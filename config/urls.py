from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from drf_spectacular.views import (
    SpectacularAPIView,
    SpectacularRedocView,
    SpectacularSwaggerView,
)
from config.admin_dashboard import configure_admin_site
from config.health import health_check, readiness_check, liveness_check
from config.monitoring import monitoring_status, test_sentry

configure_admin_site(admin.site)

urlpatterns = [
    # Health Check Endpoints (for monitoring/load balancers)
    path('health/', health_check, name='health'),
    path('ready/', readiness_check, name='readiness'),
    path('alive/', liveness_check, name='liveness'),
    
    # Monitoring Endpoints
    path('monitoring/status/', monitoring_status, name='monitoring_status'),
    path('monitoring/sentry-test/', test_sentry, name='test_sentry'),

    # Himoyalangan maxsus Admin panel manzili (.env orqali boshqariladi)
    path(settings.ADMIN_URL, admin.site.urls),

    # API Dokumentatsiya (Swagger & Redoc)
    path('api/schema/', SpectacularAPIView.as_view(), name='schema'),
    path('api/docs/', SpectacularSwaggerView.as_view(url_name='schema'), name='swagger-ui'),
    path('api/redoc/', SpectacularRedocView.as_view(url_name='schema'), name='redoc'),

    # Admin API
    path('api/v1/admin/', include('users.urls_admin')),

    # API v1 ilovalar
    path('api/v1/auth/', include('users.urls_auth')),
    path('api/v1/users/', include('users.urls_users')),
    path('api/v1/listings/', include('listings.urls')),
    path('api/v1/favorites/', include('favorites.urls')),
    path('api/v1/reports/', include('reports.urls')),
    path('api/v1/matching/', include('matching.urls')),

    # Telegram Bot Webhook
    path('api/v1/telegram-webhook/', include([
        path('', __import__('telegram_bot.views', fromlist=['TelegramWebhookView']).TelegramWebhookView.as_view(), name='telegram-webhook'),
    ])),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)
