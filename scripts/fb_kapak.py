#!/usr/bin/env python3
"""Otomasyonla yüklenmiş bir haberin kapağını gerçek fotoğrafla değiştirir.

    python3 scripts/fb_kapak.py <tur-klasörü> <facebook_id> <foto.jpg>

Sitedeki kapak /api/kapak-guncelle/ ile değişir. Haber Artvizyon Haber sayfasında henüz
yayınlanmamış (zamanlı) bir gönderiyse eski zamanlı gönderi silinir ve aynı saate yeni kapakla
yeniden zamanlanır. Yayınlanmış sayfa gönderilerine dokunulmaz.
"""
import json
import sys
import time
from datetime import datetime
from pathlib import Path
from urllib import error, parse, request

sys.path.insert(0, str(Path(__file__).parent))
from fb_yukle import GRAPH, SAYFA_DOSYASI, SITE, TR, istek, sayfaya_zamanla, ssl_baglami  # noqa: E402


def graph_sil(nesne, anahtar):
    req = request.Request(f"{GRAPH}/{nesne}?{parse.urlencode({'access_token': anahtar})}", method="DELETE")
    try:
        with request.urlopen(req, timeout=60, context=ssl_baglami()) as yanit:
            return json.loads(yanit.read()).get("success", False)
    except error.HTTPError:
        return False


def main():
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    tur, fb_id, foto = Path(sys.argv[1]).expanduser(), sys.argv[2], sys.argv[3]
    kod, veri = istek("/api/kapak-guncelle/", {"facebook_id": fb_id}, {"foto": foto})
    if kod != 200:
        sys.exit(f"Site hatası {kod}: {veri.get('hata')}")
    print(f"site: kapak güncellendi  {SITE}{veri['url']}")

    sonuc_dosyasi = tur / "plan.sonuc.json"
    if not sonuc_dosyasi.exists() or not SAYFA_DOSYASI.exists():
        return
    sonuclar = json.loads(sonuc_dosyasi.read_text(encoding="utf-8"))
    plan = {k["facebook_id"]: k for k in json.loads((tur / "plan.json").read_text(encoding="utf-8"))}
    s = next((x for x in sonuclar if x["facebook_id"] == fb_id), None)
    if not s or not s.get("sayfa_gonderi") or fb_id not in plan:
        return
    zaman = datetime.strptime(f"{datetime.now(TR).year}.{s['zaman']}", "%Y.%d.%m %H:%M").replace(tzinfo=TR)
    if zaman.timestamp() < time.time() + 11 * 60:
        print("sayfa: gönderi yayınlanmış ya da çok yakın; dokunulmadı")
        return
    sayfa = json.loads(SAYFA_DOSYASI.read_text())
    if not graph_sil(s["sayfa_gonderi"], sayfa["anahtar"]):
        print("sayfa: eski zamanlı gönderi silinemedi; yenisi eklenmedi")
        return
    durum, yeni = sayfaya_zamanla(sayfa, plan[fb_id], s["url"], SITE + veri["resim"], zaman)
    s.update(sayfa=durum, sayfa_gonderi=yeni)
    sonuc_dosyasi.write_text(json.dumps(sonuclar, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"sayfa: eski gönderi silindi, {durum}")


if __name__ == "__main__":
    main()
