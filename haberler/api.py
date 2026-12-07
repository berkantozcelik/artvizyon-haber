"""Facebook otomasyonunun haber yüklediği, anahtarla korunan kapı.

POST /api/haber-yukle/   (multipart)
  Başlık: Authorization: Bearer <HABER_API_TOKEN>
  Alanlar: facebook_id*, baslik*, icerik* (HTML), ozet, kategori* (mevcut kategori adı),
           ilce, yayin_tarihi (ISO 8601; yoksa şimdi), taslak ("1" ise yayına alınmaz),
           foto (dosya; yoksa başlıklı kart üretilir)
  Aynı facebook_id ikinci kez gelirse yeni haber açılmaz, mevcut haber döner.

GET /api/sozluk/  -> kategori ve ilçe adları (otomasyon doğru adı seçsin diye)
"""
import hmac
import uuid
from pathlib import Path

from django.conf import settings
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.http import JsonResponse
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_POST
from PIL import Image, UnidentifiedImageError
import reversion

from .araclar.gorsel import markali_kapak, yazili_kapak
from .models import Haber, Ilce, Kategori, get_facebook_embed, get_youtube_embed

AZAMI_FOTO = 15 * 1024 * 1024


def _yetkili(request):
    beklenen = settings.HABER_API_TOKEN
    gelen = request.headers.get("Authorization", "").removeprefix("Bearer ").strip()
    return bool(beklenen) and hmac.compare_digest(gelen.encode(), beklenen.encode())


def _hata(mesaj, kod=400):
    return JsonResponse({"hata": mesaj}, status=kod)


def _kategori_bul(ad):
    ad = (ad or "").strip()
    if not ad:
        return None
    kat = Kategori.objects.filter(isim__iexact=ad).first()
    if not kat and ad.lower() == settings.VEFAT_KATEGORISI.lower():
        kat = Kategori.objects.create(isim=settings.VEFAT_KATEGORISI, slug="vefat")
    return kat


@csrf_exempt
@require_GET
def sozluk(request):
    if not _yetkili(request):
        return _hata("yetkisiz", 401)
    return JsonResponse({
        "kategoriler": sorted(set(Kategori.objects.values_list("isim", flat=True)) | {settings.VEFAT_KATEGORISI}),
        "ilceler": list(Ilce.objects.order_by("isim").values_list("isim", flat=True)),
    })


@csrf_exempt
@require_POST
def haber_yukle(request):
    if not _yetkili(request):
        return _hata("yetkisiz", 401)
    v = request.POST
    fb_id = (v.get("facebook_id") or "").strip()
    baslik = (v.get("baslik") or "").strip()
    icerik = (v.get("icerik") or "").strip()
    if not fb_id or not baslik or not icerik:
        return _hata("facebook_id, baslik ve icerik zorunlu")
    if len(baslik) > 200:
        return _hata("baslik en fazla 200 karakter")

    mevcut = Haber.objects.filter(facebook_id=fb_id).first()
    if mevcut:
        return JsonResponse({"pk": mevcut.pk, "url": mevcut.get_absolute_url(), "var_olan": True,
                             "resim": mevcut.resim.url if mevcut.resim else None})

    kategori = _kategori_bul(v.get("kategori"))
    if not kategori:
        return _hata("bilinmeyen kategori; /api/sozluk/ listesinden seçin")
    ilce = Ilce.objects.filter(isim__iexact=(v.get("ilce") or "").strip()).first() if v.get("ilce") else None

    yayin = timezone.now()
    if v.get("yayin_tarihi"):
        yayin = parse_datetime(v["yayin_tarihi"])
        if not yayin:
            return _hata("yayin_tarihi ISO 8601 olmalı (ör. 2026-12-06T07:00:00+03:00)")
        if timezone.is_naive(yayin):
            yayin = timezone.make_aware(yayin)

    video_link = (v.get("video_link") or "").strip()[:500] or None
    if video_link and not (get_facebook_embed(video_link) or get_youtube_embed(video_link)):
        return _hata("video_link herkese açık bir Facebook veya YouTube video linki olmalı")

    logo = str(Path(settings.MEDIA_ROOT) / "site-logo.png")
    foto = request.FILES.get("foto")
    if foto:
        if foto.size > AZAMI_FOTO:
            return _hata("foto 15 MB'tan büyük olamaz")
        veri = foto.read()
        try:
            Image.open(foto).verify()
        except (UnidentifiedImageError, OSError):
            return _hata("foto bir resim dosyası değil")
        kapak = markali_kapak(veri, kategori.isim, logo)
    else:
        kapak = yazili_kapak(baslik, kategori.isim, logo)

    haber = Haber(
        baslik=baslik, ozet=(v.get("ozet") or "").strip(), icerik=icerik, kategori=kategori, ilce=ilce,
        yayin_tarihi=yayin, aktif_mi=v.get("taslak") != "1",
        manset_mi=kategori.isim != settings.VEFAT_KATEGORISI, facebook_id=fb_id,
        foto_kaynak=(v.get("foto_kaynak") or "").strip()[:150] or None, video_link=video_link,
    )
    ad = default_storage.save(f"haber_resimleri/fb-{uuid.uuid4().hex[:10]}.jpg", ContentFile(kapak))
    haber.resim.name = ad
    haber.save()
    return JsonResponse({
        "pk": haber.pk, "url": haber.get_absolute_url(), "var_olan": False, "resim": haber.resim.url,
        "yayin_tarihi": haber.yayin_tarihi.isoformat(), "taslak": not haber.aktif_mi,
    }, status=201)


@csrf_exempt
@require_POST
def kapak_guncelle(request):
    """Otomasyonla gelmiş bir haberin kapağını yeni fotoğrafla değiştirir (markalı 16:9 kapak üretilir).

    Alanlar: facebook_id, foto (dosya). Yalnızca facebook_id'si olan (API ile yüklenmiş) haberlere uygulanır.
    """
    if not _yetkili(request):
        return _hata("yetkisiz", 401)
    fb_id = (request.POST.get("facebook_id") or "").strip()
    haber = Haber.objects.select_related("kategori").filter(facebook_id=fb_id).first() if fb_id else None
    if not haber:
        return _hata("bu facebook_id ile haber yok", 404)
    foto = request.FILES.get("foto")
    if not foto:
        return _hata("foto zorunlu")
    if foto.size > AZAMI_FOTO:
        return _hata("foto 15 MB'tan büyük olamaz")
    veri = foto.read()
    try:
        Image.open(foto).verify()
    except (UnidentifiedImageError, OSError):
        return _hata("foto bir resim dosyası değil")
    logo = str(Path(settings.MEDIA_ROOT) / "site-logo.png")
    kapak = markali_kapak(veri, haber.kategori.isim, logo)
    with reversion.create_revision():
        haber.resim.name = default_storage.save(f"haber_resimleri/fb-{uuid.uuid4().hex[:10]}.jpg", ContentFile(kapak))
        haber.save()
        reversion.set_comment("Kapak fotoğrafı güncellendi (API)")
    return JsonResponse({"pk": haber.pk, "url": haber.get_absolute_url(), "resim": haber.resim.url})


@csrf_exempt
@require_POST
def haber_guncelle(request):
    """Otomasyonla gelmiş bir haberin başlık, özet, içerik ve video linkini günceller.

    Alanlar: facebook_id (zorunlu); baslik, ozet, icerik, video_link (gönderilenler değişir).
    Yayın saati, kategori ve kapak değişmez.
    """
    if not _yetkili(request):
        return _hata("yetkisiz", 401)
    v = request.POST
    fb_id = (v.get("facebook_id") or "").strip()
    haber = Haber.objects.filter(facebook_id=fb_id).first() if fb_id else None
    if not haber:
        return _hata("bu facebook_id ile haber yok", 404)
    if "baslik" in v:
        baslik = v["baslik"].strip()
        if not baslik or len(baslik) > 200:
            return _hata("baslik boş olamaz, en fazla 200 karakter")
        haber.baslik = baslik
    if "icerik" in v:
        if not v["icerik"].strip():
            return _hata("icerik boş olamaz")
        haber.icerik = v["icerik"].strip()
    if "ozet" in v:
        haber.ozet = v["ozet"].strip()
    if "video_link" in v:
        video_link = v["video_link"].strip()[:500] or None
        if video_link and not (get_facebook_embed(video_link) or get_youtube_embed(video_link)):
            return _hata("video_link herkese açık bir Facebook veya YouTube video linki olmalı")
        haber.video_link = video_link
    with reversion.create_revision():
        haber.save()
        reversion.set_comment("Haber güncellendi (API)")
    return JsonResponse({"pk": haber.pk, "url": haber.get_absolute_url(), "baslik": haber.baslik})
