#!/usr/bin/env python3
"""Artvizyon Haber Facebook sayfası için süresi dolmayan paylaşım anahtarını alır ve saklar.

Bir kez çalıştırılır (anahtar iptal olursa tekrar):
    python3 scripts/fb_sayfa_anahtari.py

Sorduğu üç bilgi (ekranda görünmez, hiçbir yere yazdırılmaz):
  1. Uygulama kimliği (App ID)       — developers.facebook.com > uygulama > Temel ayarlar
  2. Uygulama gizli anahtarı (Secret) — aynı sayfada "Göster"
  3. Kısa süreli kullanıcı anahtarı  — Graph API Explorer'da pages_manage_posts,
                                         pages_read_engagement, pages_show_list izinleriyle üretilen
Sonuç ~/.artvizyon/fb-sayfa.json dosyasına (yalnız sahibi okuyabilir) yazılır; fb_yukle.py oradan okur.
"""
import json
import os
import subprocess
import sys
from getpass import getpass
from pathlib import Path
from urllib import error, parse, request

sys.path.insert(0, str(Path(__file__).parent))
from fb_yukle import GRAPH, SAYFA_DOSYASI, ssl_baglami  # noqa: E402

UYGULAMA_ID = "2312802879575929"  # Meta uygulaması "Artvizyon Sayfa Paylasim"
SAYFA_ID = "100088358121748"  # https://www.facebook.com/profile.php?id=100088358121748


def getir(yol, sessiz=False, **parametre):
    url = f"{GRAPH}{yol}?{parse.urlencode(parametre)}"
    try:
        with request.urlopen(url, timeout=60, context=ssl_baglami()) as yanit:
            return json.loads(yanit.read())
    except error.HTTPError as e:
        if sessiz:
            return None
        try:
            mesaj = json.loads(e.read()).get("error", {}).get("message", e.reason)
        except ValueError:
            mesaj = e.reason
        sys.exit(f"Facebook hatası: {mesaj}")


def sor(soru, gizli=False, varsayilan=""):
    """Mac'te küçük bir pencereyle sorar (terminale yazmak gerekmez); olmazsa terminalden sorar."""
    if sys.platform == "darwin":
        betik = (f'display dialog "{soru}" default answer "{varsayilan}"'
                 + (" with hidden answer" if gizli else "")
                 + ' with title "Artvizyon Facebook sayfa anahtarı"')
        r = subprocess.run(["osascript", "-e", betik, "-e", "text returned of result"],
                           capture_output=True, text=True)
        if r.returncode != 0:
            sys.exit("Vazgeçildi.")
        return r.stdout.strip()
    return (getpass(soru + " ") if gizli else input(soru + " ")).strip()


def main():
    uygulama = UYGULAMA_ID
    gizli = sor("App Secret'ı yapıştırın (Cmd+V):", gizli=True)
    kisa = sor("Graph API Explorer'daki Access Token'ı yapıştırın (Cmd+V):", gizli=True)

    uzun = getir("/oauth/access_token", grant_type="fb_exchange_token", client_id=uygulama,
                 client_secret=gizli, fb_exchange_token=kisa)["access_token"]
    sayfalar = getir("/me/accounts", access_token=uzun, fields="id,name,access_token", limit=100)["data"]
    sayfa = next((s for s in sayfalar if s["id"] == SAYFA_ID), None) or next(
        (s for s in sayfalar if s["name"].strip().lower() == "artvizyon haber"), None)
    if not sayfa:  # sayfa işletme hesabı üzerinden yönetiliyorsa listede çıkmaz; doğrudan sor
        sayfa = getir(f"/{SAYFA_ID}", sessiz=True, access_token=uzun, fields="id,name,access_token")
        if sayfa and not sayfa.get("access_token"):
            sayfa = None
    if not sayfa:
        adlar = ", ".join(s["name"] for s in sayfalar) or "hiç sayfa yok"
        sys.exit(f"Artvizyon Haber sayfası bulunamadı. Görünen sayfalar: {adlar}. "
                 "Explorer'da anahtarı üretirken sayfayı seçtiğinizden emin olun.")

    SAYFA_DOSYASI.parent.mkdir(exist_ok=True)
    SAYFA_DOSYASI.write_text(json.dumps({"sayfa_id": sayfa["id"], "sayfa_adi": sayfa["name"],
                                         "anahtar": sayfa["access_token"]}))
    os.chmod(SAYFA_DOSYASI, 0o600)
    print(f"Tamam: '{sayfa['name']}' sayfasının anahtarı {SAYFA_DOSYASI} dosyasına kaydedildi.")


if __name__ == "__main__":
    main()
