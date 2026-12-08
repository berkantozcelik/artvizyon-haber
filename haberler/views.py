import re
from itertools import chain
from operator import attrgetter

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import F, Q
from django.http import Http404, HttpResponseRedirect
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from .forms import KullaniciGuncellemeForm, ProfilGuncellemeForm, YorumForm
from .models import (
    EczaneLinki, Galeri, GaleriResim, Haber, Ilce, Kategori, KoseYazari,
    KoseYazisi, OzelGun, Profil, Reklam, ReklamTarifesi, Siir, TarihiYer, get_youtube_embed,
)

VIDEO_BLOGU = re.compile(r'\(\s*video\s*:(.*?)\)', re.DOTALL | re.IGNORECASE)


# ---------------------------------------------------------------------------
# Yardımcılar
# ---------------------------------------------------------------------------

def metin_ici_video_duzelt(icerik):
    """İçerikteki "(video: <youtube linki>)" bloklarını gömülü videoya çevirir."""
    if not icerik:
        return ""

    def degistir(match):
        embed_url = get_youtube_embed(match.group(1))
        if not embed_url:
            return ""
        return (
            '<div class="ratio ratio-16x9 my-4 video-cerceve">'
            f'<iframe src="{embed_url}" title="Video" loading="lazy" '
            'allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share" '
            'referrerpolicy="strict-origin-when-cross-origin" allowfullscreen></iframe></div>'
        )

    return VIDEO_BLOGU.sub(degistir, icerik)


def editor_mu(request):
    return request.user.is_authenticated and request.user.is_staff


def yayinda_veya_editor(model, request, **filtre):
    """Okura sadece yayındaki içeriği, editöre taslakları da gösterir."""
    qs = model.objects.all()
    if not editor_mu(request):
        qs = qs.filter(aktif_mi=True, yayin_tarihi__lte=timezone.now())
    return get_object_or_404(qs, **filtre)


def okunma_artir(nesne, request):
    if request.method == 'GET' and nesne.aktif_mi and nesne.yayin_tarihi <= timezone.now() and not editor_mu(request):
        type(nesne).objects.filter(pk=nesne.pk).update(okunma_sayisi=F('okunma_sayisi') + 1)
        nesne.refresh_from_db(fields=['okunma_sayisi'])


def yorum_isle(request, hedef_alan, hedef, yonlendir):
    """POST ise yorumu kaydeder ve (yanıt, None) döner; değilse (None, boş form)."""
    if request.method != 'POST':
        return None, YorumForm()
    if not request.user.is_authenticated:
        messages.info(request, "Yorum yazmak için giriş yapmalısınız.")
        return redirect(f"{_login_url()}?next={request.path}"), None
    form = YorumForm(request.POST)
    if not form.is_valid():
        return None, form
    yorum = form.save(commit=False)
    setattr(yorum, hedef_alan, hedef)
    user = request.user
    yorum.isim = user.get_full_name().strip() or user.username
    yorum.email = user.email
    yorum.save()
    messages.success(request, "Yorumunuz alındı, editör onayından sonra yayınlanacak.")
    return redirect(yonlendir), None


def _login_url():
    from django.urls import reverse
    return reverse('account_login')


def dize_sayisi(html):
    """Şiir HTML'indeki dize sayısını yaklaşık hesaplar (<br>, </p>, satır sonları)."""
    if not html:
        return 0
    metin = re.sub(r'<br\s*/?>|</p>|</div>', '\n', html, flags=re.IGNORECASE)
    metin = re.sub(r'<[^>]+>', '', metin)
    return len([s for s in metin.splitlines() if s.strip()])


def sayfala(request, qs, adet):
    return Paginator(qs, adet).get_page(request.GET.get('page'))


def yayindaki_haberler():
    return Haber.objects.yayinda().select_related('kategori', 'ilce')


# ---------------------------------------------------------------------------
# Anasayfa
# ---------------------------------------------------------------------------

def anasayfa(request):
    haberler_qs = yayindaki_haberler().order_by('-yayin_tarihi')

    vefat = settings.VEFAT_KATEGORISI
    manset_haberler = haberler_qs.filter(manset_mi=True).exclude(kategori__isim=vefat)[:10]
    manset_yazilar = KoseYazisi.objects.filter(aktif_mi=True, manset_mi=True).select_related('yazar')[:10]
    mansetler = sorted(chain(manset_haberler, manset_yazilar), key=attrgetter('yayin_tarihi'), reverse=True)[:8]
    if not mansetler:
        mansetler = list(haberler_qs[:5])

    manset_idleri = [m.pk for m in mansetler if isinstance(m, Haber)]
    # Son Haberler en yeniden başlar; manşetteki haberler de listede yer alır (yoksa liste eski haberlerle açılır)
    son_haberler = sayfala(request, haberler_qs, 12)

    yazarlar = [y for y in KoseYazari.objects.filter(aktif_mi=True).order_by('-basyazar_mi', 'id') if y.son_yazisi]

    # Kategori blokları: en çok haberi olan ilk 3 kategori, her birinden 4 haber
    kategori_bloklari = []
    for kategori in Kategori.objects.all():
        liste = list(haberler_qs.filter(kategori=kategori).exclude(pk__in=manset_idleri)[:4])
        if len(liste) >= 2:
            kategori_bloklari.append((kategori, liste))
    kategori_bloklari = sorted(kategori_bloklari, key=lambda k: k[1][0].yayin_tarihi, reverse=True)[:3]

    gunun_siiri = Siir.objects.filter(aktif_mi=True, gunun_siiri_mi=True).first() \
        or Siir.objects.filter(aktif_mi=True).first()

    return render(request, 'anasayfa.html', {
        'mansetler': mansetler,
        'gunun_siiri': gunun_siiri,
        'gunun_siiri_kisa': dize_sayisi(gunun_siiri.siir_metni) <= 8 if gunun_siiri else False,
        'haberler': son_haberler,
        'kategori_bloklari': kategori_bloklari,
        'cok_okunanlar': haberler_qs.order_by('-okunma_sayisi')[:5],
        'vefatlar': haberler_qs.filter(kategori__isim=vefat)[:5],
        'yazarlar': yazarlar,
        'aktif_ozel_gun': OzelGun.objects.filter(aktif_mi=True, anasayfada_goster=True).first(),
        'haftanin_fotosu': GaleriResim.objects.filter(haftanin_fotografi_mi=True).select_related('galeri').first(),
        'eczaneler': EczaneLinki.objects.order_by('sira'),
        'rehber_ogeleri': TarihiYer.objects.filter(aktif_mi=True).order_by('sira')[:6],
        'son_galeriler': Galeri.objects.order_by('-yayin_tarihi')[:4],
    })


# ---------------------------------------------------------------------------
# Listeler
# ---------------------------------------------------------------------------

def kategori_haberleri(request, pk):
    kategori = get_object_or_404(Kategori, pk=pk)
    return render(request, 'kategori.html', {
        'secilen_kategori': kategori,
        'haberler': sayfala(request, yayindaki_haberler().filter(kategori=kategori), 12),
    })


def ilce_haberleri(request, pk):
    ilce = get_object_or_404(Ilce, pk=pk)
    return render(request, 'kategori.html', {
        'secilen_kategori': ilce,
        'ilce_sayfasi': True,
        'haberler': sayfala(request, yayindaki_haberler().filter(ilce=ilce), 12),
    })


def roportaj_listesi(request):
    return render(request, 'roportaj_listesi.html', {
        'haberler': sayfala(request, yayindaki_haberler().filter(roportaj_mi=True), 9),
    })


def siir_listesi(request):
    siirler = Siir.objects.filter(aktif_mi=True).select_related('yazar')
    gunun_siiri = siirler.filter(gunun_siiri_mi=True).first() or siirler.first()
    if gunun_siiri:
        siirler = siirler.exclude(pk=gunun_siiri.pk)
    return render(request, 'siir_listesi.html', {
        'gunun_siiri': gunun_siiri,
        'siirler': sayfala(request, siirler, 9),
    })


def galeri_listesi(request):
    return render(request, 'galeri_listesi.html', {
        'galeriler': Galeri.objects.order_by('-yayin_tarihi'),
        'haftanin_fotografi': GaleriResim.objects.filter(haftanin_fotografi_mi=True).select_related('galeri').first(),
    })


def galeri_detay(request, pk):
    galeri = get_object_or_404(Galeri, pk=pk)
    return render(request, 'galeri_detay.html', {
        'galeri': galeri,
        'resimler': galeri.resimler.order_by('-haftanin_fotografi_mi', '-id'),
    })


def tarihi_yerler_listesi(request):
    return render(request, 'tarihi_yerler_listesi.html', {
        'yerler': TarihiYer.objects.filter(aktif_mi=True).order_by('sira'),
    })


def tarihi_yer_detay(request, slug):
    yerler = TarihiYer.objects.filter(aktif_mi=True).order_by('sira')
    return render(request, 'tarihi_yerler_listesi.html', {
        'yerler': yerler,
        'selected_yer': get_object_or_404(yerler, slug=slug),
    })


def ozel_gun_detay(request, slug):
    ozel_gun = get_object_or_404(OzelGun, slug=slug, aktif_mi=True)
    return render(request, 'ozel_gun_detay.html', {
        'ozel_gun': ozel_gun,
        'mesajlar': ozel_gun.mesajlar.order_by('sira'),
    })


# ---------------------------------------------------------------------------
# Detaylar
# ---------------------------------------------------------------------------

FACEBOOK_TARAYICI = re.compile(r'facebookexternalhit|Facebot', re.IGNORECASE)


def haber_detay(request, pk):
    # Facebook sayfasına zamanlanan link paylaşımının önizlemesi (resim + başlık) için, saati henüz gelmemiş
    # habere Facebook'un tarayıcısına yalnızca og etiketleri gösterilir; okur haberi yine saatinde görür.
    if FACEBOOK_TARAYICI.search(request.META.get('HTTP_USER_AGENT', '')):
        bekleyen = Haber.objects.filter(pk=pk, aktif_mi=True, yayin_tarihi__gt=timezone.now()).first()
        if bekleyen:
            return render(request, 'og_onizleme.html', {'haber': bekleyen})
    haber = yayinda_veya_editor(Haber, request, pk=pk)
    yanit, form = yorum_isle(request, 'haber', haber, haber.get_absolute_url())
    if yanit:
        return yanit
    okunma_artir(haber, request)
    haber.icerik = metin_ici_video_duzelt(haber.icerik)

    benzerler = yayindaki_haberler().exclude(pk=haber.pk)
    benzer_haberler = list(benzerler.filter(kategori=haber.kategori)[:4]) or list(benzerler[:4])

    return render(request, 'detay.html', {
        'haber': haber,
        'benzer_haberler': benzer_haberler,
        'son_haberler': benzerler[:6],
        'yorumlar': haber.yorumlar.filter(aktif=True),
        'yorum_form': form,
    })


def yazi_detay(request, pk):
    yazi = yayinda_veya_editor(KoseYazisi, request, pk=pk)
    yanit, form = yorum_isle(request, 'kose_yazisi', yazi, yazi.get_absolute_url())
    if yanit:
        return yanit
    okunma_artir(yazi, request)
    yazi.icerik = metin_ici_video_duzelt(yazi.icerik)
    return render(request, 'yazi_detay.html', {
        'yazi': yazi,
        'diger_yazilar': yazi.yazar.yazilar.filter(aktif_mi=True).exclude(pk=yazi.pk)[:5],
        'son_haberler': yayindaki_haberler()[:5],
        'yorumlar': yazi.yorumlar.filter(aktif=True),
        'yorum_form': form,
    })


def siir_detay(request, pk):
    siir = yayinda_veya_editor(Siir, request, pk=pk)
    yanit, form = yorum_isle(request, 'siir', siir, siir.get_absolute_url())
    if yanit:
        return yanit
    okunma_artir(siir, request)
    return render(request, 'siir_detay.html', {
        'siir': siir,
        'diger_siirler': Siir.objects.filter(aktif_mi=True).exclude(pk=siir.pk)[:6],
        'son_haberler': yayindaki_haberler()[:5],
        'yorumlar': siir.yorumlar.filter(aktif=True),
        'yorum_form': form,
    })


# ---------------------------------------------------------------------------
# Arama
# ---------------------------------------------------------------------------

def _turkce_varyantlar(metin):
    """SQLite büyük/küçük harf duyarsızlığı sadece ASCII'de çalışır; Türkçe varyantları üretir."""
    kucuk = metin.replace('I', 'ı').replace('İ', 'i').lower()
    buyuk = kucuk.replace('i', 'İ').replace('ı', 'I').upper()
    bas = buyuk[:1] + kucuk[1:]
    kelime_bas = ' '.join(k[:1].replace('i', 'İ').replace('ı', 'I').upper() + k[1:] for k in kucuk.split(' '))
    return {metin, kucuk, buyuk, bas, kelime_bas}


def _metin_ara(query, *alanlar):
    kosul = Q()
    for varyant in _turkce_varyantlar(query):
        for alan in alanlar:
            kosul |= Q(**{f'{alan}__contains': varyant})
    return kosul


def arama(request):
    query = (request.GET.get('q') or '').strip()
    sonuclar = None
    if query:
        haberler = yayindaki_haberler().filter(_metin_ara(query, 'baslik', 'icerik', 'ozet'))
        yazilar = KoseYazisi.objects.filter(aktif_mi=True).select_related('yazar').filter(
            _metin_ara(query, 'baslik', 'icerik'))
        siirler = Siir.objects.filter(aktif_mi=True).filter(_metin_ara(query, 'baslik', 'siir_metni', 'sair'))
        birlesik = []
        for qs, tur in ((haberler.distinct(), "Haber"), (yazilar.distinct(), "Köşe Yazısı"), (siirler.distinct(), "Şiir")):
            for nesne in qs:
                nesne.tur = tur
                nesne.gorsel = getattr(nesne, 'resim', None) or getattr(nesne, 'manset_resmi', None)
                birlesik.append(nesne)
        birlesik.sort(key=attrgetter('yayin_tarihi'), reverse=True)
        sonuclar = sayfala(request, birlesik, 20)
    return render(request, 'arama.html', {'sonuclar': sonuclar, 'query': query})


# ---------------------------------------------------------------------------
# Hesap ve sabit sayfalar
# ---------------------------------------------------------------------------

@login_required
def profil(request):
    profil_nesnesi, _ = Profil.objects.get_or_create(user=request.user)
    if request.method == 'POST':
        u_form = KullaniciGuncellemeForm(request.POST, instance=request.user)
        p_form = ProfilGuncellemeForm(request.POST, request.FILES, instance=profil_nesnesi)
        if u_form.is_valid() and p_form.is_valid():
            u_form.save()
            p_form.save()
            messages.success(request, 'Profiliniz güncellendi.')
            return redirect('profil')
    else:
        u_form = KullaniciGuncellemeForm(instance=request.user)
        p_form = ProfilGuncellemeForm(instance=profil_nesnesi)
    return render(request, 'profil.html', {'u_form': u_form, 'p_form': p_form})


def reklam_tikla(request, pk):
    reklam = get_object_or_404(Reklam, pk=pk)
    if not reklam.link:
        raise Http404
    Reklam.objects.filter(pk=pk).update(tiklama=F('tiklama') + 1)
    return HttpResponseRedirect(reklam.link)


def reklam_tarifesi(request):
    return render(request, 'reklam_tarifesi.html', {
        'tarifeler': ReklamTarifesi.objects.filter(aktif_mi=True),
    })


def kimdir(request):
    return render(request, 'kimdir.html')


def iletisim(request):
    return render(request, 'iletisim.html')
