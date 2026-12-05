from datetime import timedelta

from django.conf import settings
from django.db.models import Count, Q
from django.utils import timezone

from .models import Galeri, Haber, Ilce, Kategori, Siir, TarihiYer


def _sosyal_saglayicilar():
    from allauth.socialaccount.models import SocialApp

    try:
        saglayicilar = set(SocialApp.objects.filter(sites=settings.SITE_ID).values_list('provider', flat=True))
    except Exception:
        saglayicilar = set()
    for provider, cfg in getattr(settings, 'SOCIALACCOUNT_PROVIDERS', {}).items():
        app = cfg.get('APP') or {}
        if app.get('client_id') and app.get('secret'):
            saglayicilar.add(provider)
    return saglayicilar


def global_context(request):
    """Her sayfada kullanılan menü, son dakika ve site bilgileri."""
    simdi = timezone.now()
    aktif = Q(haber__aktif_mi=True, haber__yayin_tarihi__lte=simdi)
    return {
        'global_kategoriler': Kategori.objects.annotate(n=Count('haber', filter=aktif)).filter(n__gt=0),
        'global_ilceler': Ilce.objects.annotate(n=Count('haber', filter=aktif)).filter(n__gt=0),
        'son_dakika': Haber.objects.yayinda().filter(
            son_dakika=True, yayin_tarihi__gte=simdi - timedelta(hours=24),
        ).order_by('-yayin_tarihi')[:8],
        'available_social_providers': _sosyal_saglayicilar(),
        'has_roportaj': Haber.objects.yayinda().filter(roportaj_mi=True).exists(),
        'has_galeri': Galeri.objects.exists(),
        'has_siir': Siir.objects.filter(aktif_mi=True).exists(),
        'has_tarihi_yer': TarihiYer.objects.filter(aktif_mi=True).exists(),
        'bugun': timezone.localdate(),
    }
