from django.contrib import admin
from django.urls import path, include
from django.http import FileResponse, Http404
import os
from django.conf import settings
from django.conf.urls.static import static
from haberler import views
from haberler import api as haber_api
from django.views.generic import RedirectView, TemplateView

from django.contrib.sitemaps.views import sitemap
from haberler.feeds import SonHaberler, TamMetinHaberler
from haberler.sitemaps import (
    StaticViewSitemap, HaberSitemap, KoseYazisiSitemap, 
    SiirSitemap, TarihiYerSitemap, GaleriSitemap
)

sitemaps = {
    'static': StaticViewSitemap,
    'haberler': HaberSitemap,
    'yazilar': KoseYazisiSitemap,
    'siirler': SiirSitemap,
    'yerler': TarihiYerSitemap,
    'galeriler': GaleriSitemap,
}

def ads_txt(request):
    candidates = [
        os.path.join(settings.STATIC_ROOT, 'ads.txt'),
        os.path.join(settings.BASE_DIR, 'static', 'ads.txt'),
    ]
    for path in candidates:
        if path and os.path.exists(path):
            return FileResponse(open(path, 'rb'), content_type='text/plain')
    raise Http404

def robots_txt(request):
    candidates = [
        os.path.join(settings.STATIC_ROOT, 'robots.txt'),
        os.path.join(settings.BASE_DIR, 'static', 'robots.txt'),
        os.path.join(settings.BASE_DIR, 'robots.txt'),
    ]
    for path in candidates:
        if path and os.path.exists(path):
            return FileResponse(open(path, 'rb'), content_type='text/plain')
    raise Http404

def manifest_json(request):
    path = os.path.join(settings.BASE_DIR, 'manifest.json')
    if os.path.exists(path):
        return FileResponse(open(path, 'rb'), content_type='application/manifest+json')
    raise Http404


def favicon_ico(request):
    for path in (os.path.join(settings.STATIC_ROOT, 'favicon.ico'), os.path.join(settings.BASE_DIR, 'static', 'favicon.ico')):
        if path and os.path.exists(path):
            response = FileResponse(open(path, 'rb'), content_type='image/x-icon')
            response['Cache-Control'] = 'public, max-age=604800'
            return response
    raise Http404


urlpatterns = [
    path('favicon.ico', favicon_ico, name='favicon_ico'),
    path('ads.txt', ads_txt, name='ads_txt'),
    path('manifest.json', manifest_json, name='manifest_json'),
    path('robots.txt', robots_txt, name='robots_txt'),
    # --- GÜVENLİK: ÖZEL ADMİN YOLU ---
    path('artvizyon-sami/', admin.site.urls),
    
    # ==========================================
    # 👤 ÜYELİK VE HESAP İŞLEMLERİ (SADECE ALLAUTH VE PROFİL KALDI)
    # ==========================================
    
    # Tüm Giriş/Çıkış/Kayıt/Şifre Sıfırlama işleri artık Allauth'tan gelir.
    path('accounts/', include('allauth.urls')), 
    path('hesabim/', views.profil, name='profil'), 

    # ==========================================
    # 🏠 SİTE İÇERİK SAYFALARI
    # ==========================================
    path('', views.anasayfa, name='anasayfa'),
    
    # Haberler
    path('haber/<int:pk>/', views.haber_detay, name='haber_detay'),
    path('kategori/<int:pk>/', views.kategori_haberleri, name='kategori_haberleri'),
    path('ilce/<int:pk>/', views.ilce_haberleri, name='ilce_haberleri'),
    
    # Kültür & Sanat
    path('galeri/', views.galeri_listesi, name='galeri_listesi'),
    path('galeri/<int:pk>/', views.galeri_detay, name='galeri_detay'),
    path('siir-kosesi/', views.siir_listesi, name='siir_listesi'),
    path('siir/<int:pk>/', views.siir_detay, name='siir_detay'),
    path('roportaj/', views.roportaj_listesi, name='roportaj_listesi'),

    # Köşe Yazıları
    path('yazi/<int:pk>/', views.yazi_detay, name='yazi_detay'),

    # Sabit Sayfalar
    path('kimdir/', views.kimdir, name='kimdir'),
    path('iletisim/', views.iletisim, name='iletisim'),
    path('arama/', views.arama, name='arama'),
    path('r/<int:pk>/', views.reklam_tikla, name='reklam_tikla'),
    path('api/haber-yukle/', haber_api.haber_yukle, name='api_haber_yukle'),
    path('api/sozluk/', haber_api.sozluk, name='api_sozluk'),
    path('api/kapak-guncelle/', haber_api.kapak_guncelle, name='api_kapak_guncelle'),
    path('api/haber-guncelle/', haber_api.haber_guncelle, name='api_haber_guncelle'),
    path('reklam/', views.reklam_tarifesi, name='reklam_tarifesi'),
    


    # Editör Resim Yükleme (CKEditor)
    path('ckeditor/', include('ckeditor_uploader.urls')),

    # Özel Gün Detay Sayfası
    path('ozel-gun/<slug:slug>/', views.ozel_gun_detay, name='ozel_gun_detay'),
        
    # Tarihi ve Turistik Yerler
    path('tarihi-yerler/', views.tarihi_yerler_listesi, name='tarihi_yerler_listesi'),
    path('tarihi-yerler/<slug:slug>/', views.tarihi_yer_detay, name='tarihi_yer_detay'),

    path('hakkimizda/', TemplateView.as_view(template_name='hakkimizda.html'), name='hakkimizda'),
    path('kunye/', RedirectView.as_view(url='/hakkimizda/#kunye', permanent=True), name='kunye'),
    path('gizlilik-politikasi/', TemplateView.as_view(template_name='gizlilik.html'), name='gizlilik_politikasi'),
    path('hizmet-sartlari/', TemplateView.as_view(template_name='hizmet_sartlari.html'), name='hizmet_sartlari'),
    
    # Sitemap XML
    path('rss/', SonHaberler(), name='rss'),
    path('rss/tam/', TamMetinHaberler(), name='rss_tam'),
    path('rss/<slug:slug>/', SonHaberler(), name='rss_kategori'),
    path('sitemap.xml', sitemap, {'sitemaps': sitemaps}, name='django.contrib.sitemaps.views.sitemap'),
]
    
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
