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


# ---------------------------------------------------------------------------
# Markalı haber kapağı: gerçek fotoğraf + kategori etiketi + logo + alt şerit.
# Yapay zekâ ile içerik üretilmez; fotoğrafın kendisine dokunulmaz.
# ---------------------------------------------------------------------------
from pathlib import Path

from PIL import ImageDraw, ImageFont

ORMAN = (31, 77, 58)
CORUH = (14, 124, 134)
FONT_ADAYLARI = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
]


def _font(boyut):
    for yol in FONT_ADAYLARI:
        if Path(yol).exists():
            return ImageFont.truetype(yol, boyut)
    return ImageFont.load_default()


def _buyuk_tr(metin):
    return metin.replace("i", "İ").replace("ı", "I").upper()


def _logo(logo_yolu, cap):
    logo = Image.open(logo_yolu).convert("RGBA")
    logo = ImageOps.fit(logo, (cap, cap), method=Image.LANCZOS)
    maske = Image.new("L", (cap, cap), 0)
    ImageDraw.Draw(maske).ellipse((0, 0, cap - 1, cap - 1), fill=255)
    logo.putalpha(maske)
    return logo


def _ust_bant(im):
    g, y = im.size
    bant_y = int(y * 0.28)
    gradyan = Image.new("L", (1, bant_y))
    for i in range(bant_y):
        gradyan.putpixel((0, i), int(190 * (1 - i / bant_y) ** 1.4))
    siyah = Image.new("RGBA", (g, bant_y), (6, 14, 10, 0))
    siyah.putalpha(gradyan.resize((g, bant_y)))
    im.alpha_composite(siyah, (0, 0))


def _etiket_ve_logo(im, kategori, logo_yolu):
    g, y = im.size
    d = ImageDraw.Draw(im)
    olcek = y / 900
    pay = int(36 * olcek)
    # kategori etiketi
    if kategori:
        f = _font(int(30 * olcek))
        metin = _buyuk_tr(kategori)
        x0, y0, x1, y1 = d.textbbox((0, 0), metin, font=f)
        ic = int(16 * olcek)
        kutu = (pay, pay, pay + (x1 - x0) + 2 * ic, pay + (y1 - y0) + int(22 * olcek))
        d.rounded_rectangle(kutu, radius=int(6 * olcek), fill=CORUH)
        d.text((kutu[0] + ic - x0, kutu[1] + int(11 * olcek) - y0), metin, font=f, fill="white")
    # logo + yazı
    cap = int(78 * olcek)
    f = _font(int(28 * olcek))
    yazi = "ARTVİZYON HABER"
    x0, y0, x1, y1 = d.textbbox((0, 0), yazi, font=f)
    yazi_g = x1 - x0
    lx = g - pay - yazi_g - int(14 * olcek) - cap
    im.alpha_composite(_logo(logo_yolu, cap), (lx, pay - int(8 * olcek)))
    d.text((lx + cap + int(14 * olcek) - x0, pay - int(8 * olcek) + (cap - (y1 - y0)) // 2 - y0), yazi, font=f, fill="white")
    # alt şerit
    d.rectangle((0, y - int(12 * olcek), g, y), fill=ORMAN)


def markali_kapak(veri: bytes, kategori: str, logo_yolu: str) -> bytes:
    """Fotoğraftan 16:9 markalı haber kapağı üretir (en az 1200 piksel genişlik)."""
    im = kapak_olustur(Image.open(BytesIO(veri)))
    if im.width < 1200:
        im = im.resize((1200, round(1200 * im.height / im.width)), Image.LANCZOS)
    im = im.convert("RGBA")
    _ust_bant(im)
    _etiket_ve_logo(im, kategori, logo_yolu)
    cikti = BytesIO()
    im.convert("RGB").save(cikti, "JPEG", quality=88, optimize=True, progressive=True)
    return cikti.getvalue()


def _satirlara_bol(d, metin, font, genislik):
    satirlar, satir = [], ""
    for kelime in metin.split():
        dene = (satir + " " + kelime).strip()
        if d.textlength(dene, font=font) <= genislik:
            satir = dene
        else:
            satirlar.append(satir)
            satir = kelime
    if satir:
        satirlar.append(satir)
    return satirlar


def yazili_kapak(baslik: str, kategori: str, logo_yolu: str) -> bytes:
    """Fotoğrafı olmayan haberler için sade, logolu başlık kartı (1600x900)."""
    g, y = 1600, 900
    im = Image.new("RGBA", (g, y), ORMAN)
    # yukarıdan aşağı yumuşak ton geçişi (orman -> koyu orman)
    gecis = Image.linear_gradient("L").resize((g, y))
    koyu = Image.new("RGBA", (g, y), (11, 32, 24, 255))
    koyu.putalpha(gecis.point(lambda v: int(v * 0.8)))
    im.alpha_composite(koyu)
    # sağda çok soluk büyük logo filigranı
    filigran = _logo(logo_yolu, 620)
    filigran.putalpha(filigran.getchannel("A").point(lambda v: int(v * 0.07)))
    im.alpha_composite(filigran, (g - 520, y - 560))
    d = ImageDraw.Draw(im)
    boyut = 84
    while boyut > 48:
        f = _font(boyut)
        satirlar = _satirlara_bol(d, baslik, f, g - 240)
        if len(satirlar) <= 4:
            break
        boyut -= 6
    satir_y = int(boyut * 1.22)
    toplam = satir_y * len(satirlar)
    ust = (y - toplam) // 2 + 30
    for i, s in enumerate(satirlar):
        d.text((120, ust + i * satir_y), s, font=f, fill="white")
    d.rectangle((120, ust - 40, 220, ust - 32), fill=(159, 216, 220))
    _etiket_ve_logo(im, kategori, logo_yolu)
    fk = _font(26)
    d.text((120, y - 80), "artvizyonhaber.com", font=fk, fill=(159, 216, 220))
    cikti = BytesIO()
    im.convert("RGB").save(cikti, "JPEG", quality=90, optimize=True)
    return cikti.getvalue()
