#!/usr/bin/env python3
"""Facebook'tan hazırlanan haberleri artvizyonhaber.com'a zamanlı olarak yükler.

Kullanım:
    python3 scripts/fb_yukle.py --sozluk                      # kategori / ilçe adlarını göster
    python3 scripts/fb_yukle.py plan.json                     # deneme: ne yapılacağını yazar
    python3 scripts/fb_yukle.py plan.json --gonder            # gerçekten yükler

plan.json: [
  {"facebook_id": "...", "baslik": "...", "ozet": "...", "icerik": "<p>...</p>",
   "kategori": "Gündem", "ilce": "Hopa", "foto": "/yol/foto.jpg", "foto_kaynak": "S.Ö.",
   "video_link": "https://www.facebook.com/.../videos/123 (isteğe bağlı)",
   "taslak": false}
]
Haberler --ilk saatinden (varsayılan 07:00, yarın değil bugün) başlayarak --aralik dakikada
bir yayına girecek şekilde zamanlanır; taslaklar zamanlamaya dahil edilmez.
Aynı facebook_id daha önce yüklendiyse site yeni haber açmaz.

Facebook sayfası: ~/.artvizyon/fb-sayfa.json varsa (scripts/fb_sayfa_anahtari.py ile oluşturulur),
yeni yüklenen ve taslak olmayan her haber Artvizyon Haber sayfasına link paylaşımı olarak (kapak önizlemeli),
sitedeki yayın saatinde çıkacak şekilde zamanlanır. --sayfasiz ile kapatılır.

Gizli anahtar ~/.artvizyon/api-anahtari dosyasından okunur. Yalnızca standart kütüphane kullanır.
"""
import argparse
import json
import mimetypes
import ssl
import sys
import time
import uuid
from datetime import datetime, timedelta
from pathlib import Path
from urllib import error, parse, request
from zoneinfo import ZoneInfo

SITE = "https://www.artvizyonhaber.com"
ANAHTAR_DOSYASI = Path.home() / ".artvizyon" / "api-anahtari"
SAYFA_DOSYASI = Path.home() / ".artvizyon" / "fb-sayfa.json"
GRAPH = "https://graph.facebook.com/v27.0"
TR = ZoneInfo("Europe/Istanbul")


def ssl_baglami():
    """Sertifika doğrulaması açık kalır; python.org kurulumunda eksik olan sertifika listesini bulur."""
    try:
        import certifi
        return ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        pass
    for yol in ("/etc/ssl/cert.pem", "/usr/local/etc/openssl/cert.pem", "/opt/homebrew/etc/openssl@3/cert.pem"):
        if Path(yol).exists():
            return ssl.create_default_context(cafile=yol)
    return ssl.create_default_context()


def anahtar():
    if not ANAHTAR_DOSYASI.exists():
        sys.exit(f"Anahtar dosyası yok: {ANAHTAR_DOSYASI}")
    return ANAHTAR_DOSYASI.read_text().strip()


def istek(yol, alanlar=None, dosyalar=None):
    basliklar = {"Authorization": f"Bearer {anahtar()}", "User-Agent": "artvizyon-yukleyici/1.0"}
    govde = None
    if alanlar is not None:
        sinir = uuid.uuid4().hex
        parcalar = []
        for ad, deger in alanlar.items():
            parcalar.append(f'--{sinir}\r\nContent-Disposition: form-data; name="{ad}"\r\n\r\n{deger}\r\n'.encode())
        for ad, yol_ in (dosyalar or {}).items():
            tur = mimetypes.guess_type(yol_)[0] or "application/octet-stream"
            parcalar.append(
                f'--{sinir}\r\nContent-Disposition: form-data; name="{ad}"; filename="{Path(yol_).name}"\r\n'
                f"Content-Type: {tur}\r\n\r\n".encode() + Path(yol_).read_bytes() + b"\r\n"
            )
        parcalar.append(f"--{sinir}--\r\n".encode())
        govde = b"".join(parcalar)
        basliklar["Content-Type"] = f"multipart/form-data; boundary={sinir}"
    req = request.Request(SITE + yol, data=govde, headers=basliklar, method="POST" if govde else "GET")
    try:
        with request.urlopen(req, timeout=60, context=ssl_baglami()) as yanit:
            return yanit.status, json.loads(yanit.read())
    except error.HTTPError as e:
        try:
            return e.code, json.loads(e.read())
        except ValueError:
            return e.code, {"hata": e.reason}


def graph_istek(yol, alanlar):
    """Facebook Graph API'ye POST; (kod, yanıt) döner. Anahtar asla ekrana yazılmaz."""
    req = request.Request(GRAPH + yol, data=parse.urlencode(alanlar).encode(), method="POST")
    try:
        with request.urlopen(req, timeout=60, context=ssl_baglami()) as yanit:
            return yanit.status, json.loads(yanit.read())
    except error.HTTPError as e:
        try:
            return e.code, json.loads(e.read())
        except ValueError:
            return e.code, {"error": {"message": str(e.reason)}}


def sayfa_metni(k, link=None):
    parcalar = [k["baslik"]]
    if k.get("ozet"):
        parcalar.append(k["ozet"])
    return "\n\n".join(parcalar)


def sayfaya_zamanla(sayfa, k, link, resim_url=None, zaman=None):
    """Haberi sayfaya link paylaşımı olarak (kapak resmi + başlık önizlemesiyle) sitedeki yayın saatine zamanlar.

    Önizlemeye tıklayan okur doğrudan haberi açar. Önce Facebook'a sayfayı yeniden taratırız ki güncel kapak
    resmi görünsün (saati gelmemiş haberin og etiketleri Facebook tarayıcısına açıktır).
    """
    graph_istek("/", {"id": link, "scrape": "true", "access_token": sayfa["anahtar"]})
    alanlar = {"message": sayfa_metni(k), "link": link, "access_token": sayfa["anahtar"]}
    saniye = int(zaman.timestamp()) if zaman else 0
    if saniye > time.time() + 11 * 60:  # Facebook en az 10 dk sonrasını zamanlayabilir
        alanlar.update(published="false", scheduled_publish_time=str(saniye))
    kod, veri = graph_istek(f"/{sayfa['sayfa_id']}/feed", alanlar)
    if kod == 200 and veri.get("id"):
        return "sayfa: zamanlandı" if "scheduled_publish_time" in alanlar else "sayfa: paylaşıldı", veri["id"]
    return f"sayfa HATASI: {veri.get('error', {}).get('message', kod)}", None


def zamanla(kayitlar, ilk, aralik, tarih=None):
    saat, dakika = map(int, ilk.split(":"))
    simdi = datetime.now(TR)
    zaman = simdi.replace(hour=saat, minute=dakika, second=0, microsecond=0)
    if tarih:
        y, a, g = map(int, tarih.split("-"))
        zaman = zaman.replace(year=y, month=a, day=g)
    if zaman < simdi:  # ilk saat geçtiyse hemen bir sonraki tam saatten başla
        zaman = (simdi + timedelta(hours=1)).replace(minute=0, second=0, microsecond=0)
    for k in kayitlar:
        if k.get("taslak"):
            k["_zaman"] = None
            continue
        k["_zaman"] = zaman
        zaman += timedelta(minutes=aralik)
    return kayitlar


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("plan", nargs="?")
    p.add_argument("--sozluk", action="store_true")
    p.add_argument("--gonder", action="store_true", help="Gerçekten yükle (yoksa deneme)")
    p.add_argument("--ilk", default="07:00", help="İlk haberin yayın saati (SS:DD)")
    p.add_argument("--tarih", help="İlk haberin günü (YYYY-AA-GG); verilmezse bugün")
    p.add_argument("--aralik", type=int, default=60, help="Haberler arası dakika")
    p.add_argument("--sayfasiz", action="store_true", help="Facebook sayfasına paylaşma")
    a = p.parse_args()

    if a.sozluk:
        kod, veri = istek("/api/sozluk/")
        print(json.dumps(veri, ensure_ascii=False, indent=1) if kod == 200 else f"Hata {kod}: {veri}")
        return
    if not a.plan:
        p.error("plan.json gerekli")

    sayfa = None
    if not a.sayfasiz and SAYFA_DOSYASI.exists():
        sayfa = json.loads(SAYFA_DOSYASI.read_text())
    kayitlar = zamanla(json.loads(Path(a.plan).read_text(encoding="utf-8")), a.ilk, a.aralik, a.tarih)
    sonuc = []
    for k in kayitlar:
        zaman = k["_zaman"].strftime("%d.%m %H:%M") if k["_zaman"] else "TASLAK"
        if not a.gonder:
            sayfa_notu = " +sayfa" if sayfa and not k.get("taslak") else ""
            print(f"[deneme] {zaman}  {k['kategori']:<16} {k['baslik'][:70]}{sayfa_notu}")
            continue
        alanlar = {
            "facebook_id": k["facebook_id"], "baslik": k["baslik"], "ozet": k.get("ozet", ""),
            "icerik": k["icerik"], "kategori": k["kategori"], "ilce": k.get("ilce") or "",
            "foto_kaynak": k.get("foto_kaynak") or "", "taslak": "1" if k.get("taslak") else "0",
            "video_link": k.get("video_link") or "",
        }
        if k["_zaman"]:
            alanlar["yayin_tarihi"] = k["_zaman"].isoformat()
        dosyalar = {"foto": k["foto"]} if k.get("foto") and Path(k["foto"]).exists() else {}
        kod, veri = istek("/api/haber-yukle/", alanlar, dosyalar)
        durum = "zaten vardı" if veri.get("var_olan") else ("yüklendi" if kod == 201 else f"HATA {kod}: {veri.get('hata')}")
        link = SITE + veri["url"] if veri.get("url") else None
        sayfa_durum, sayfa_gonderi = None, None
        if sayfa and kod == 201 and k["_zaman"] and veri.get("resim"):
            sayfa_durum, sayfa_gonderi = sayfaya_zamanla(sayfa, k, link, SITE + veri["resim"], k["_zaman"])
        print(f"{zaman}  {durum:<12} {k['baslik'][:60]}  {link or ''}  {sayfa_durum or ''}")
        sonuc.append({"facebook_id": k["facebook_id"], "baslik": k["baslik"], "zaman": zaman, "durum": durum,
                      "url": link, "sayfa": sayfa_durum, "sayfa_gonderi": sayfa_gonderi})
    if a.gonder:
        Path(a.plan).with_suffix(".sonuc.json").write_text(json.dumps(sonuc, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
