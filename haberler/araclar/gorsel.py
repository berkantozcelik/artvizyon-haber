"""Haber görsellerini tek tip, profesyonel görünümlü 16:9 kapaklara çevirir.

- Yatay fotoğraflar: 16:9'a kırpılır (odak biraz yukarıda; yüzler kesilmesin diye).
- Dikey / kare fotoğraflar: kırpılmaz. Fotoğrafın bulanık, koyulaştırılmış hali arka plana
  yayılır, fotoğrafın kendisi ortada tam görünür (haber ajanslarının kullandığı yöntem).
- Hafif otomatik kontrast, renk ve netlik ayarı; yüksek kaliteli JPEG.
Fotoğrafın içeriği değiştirilmez, yapay zekâ ile üretim yapılmaz.
"""
from io import BytesIO

from PIL import Image, ImageEnhance, ImageFilter, ImageOps

ORAN = 16 / 9


def _iyilestir(im):
    im = ImageOps.autocontrast(im, cutoff=0.4, preserve_tone=True)
    im = ImageEnhance.Color(im).enhance(1.07)
    return im.filter(ImageFilter.UnsharpMask(radius=1.2, percent=55, threshold=3))


def kapak_olustur(im):
    """PIL görüntüsünden 16:9 profesyonel kapak (PIL görüntüsü) üretir."""
    im = ImageOps.exif_transpose(im).convert("RGB")
    g, y = im.size
    if g / y >= 1.3:
        hedef_y = min(y, round(g / ORAN))
        hedef_g = round(hedef_y * ORAN)
        im = ImageOps.fit(im, (hedef_g, hedef_y), method=Image.LANCZOS, centering=(0.5, 0.38))
        sonuc = _iyilestir(im)
    else:
        yukseklik = max(y, 450)
        tuval = (round(yukseklik * ORAN), yukseklik)
        arka = ImageOps.fit(im, tuval, method=Image.LANCZOS).filter(ImageFilter.GaussianBlur(28))
        arka = ImageEnhance.Brightness(arka).enhance(0.55)
        on = _iyilestir(im)
        if y != yukseklik:
            on = on.resize((round(g * yukseklik / y), yukseklik), Image.LANCZOS)
        arka.paste(on, ((tuval[0] - on.width) // 2, 0))
        sonuc = arka
    return sonuc


class ProfesyonelKapak:
    """django-imagekit işlemcisi: yüklenen haber fotoğrafını otomatik kapak yapar."""

    def process(self, img):
        return kapak_olustur(img)


def profesyonel_kapak(veri: bytes) -> bytes:
    sonuc = kapak_olustur(Image.open(BytesIO(veri)))
    cikti = BytesIO()
    sonuc.save(cikti, "JPEG", quality=86, optimize=True, progressive=True)
    return cikti.getvalue()
