import json
import tempfile

from django.core.management import call_command
from PIL import Image
from reversion.models import Version

from haberler.models import Haber

from .yardimci import GECICI_MEDIA, SiteTestCase, test_resmi


class TopluDuzenlemeTests(SiteTestCase):
    def setUp(self):
        import os
        os.makedirs(GECICI_MEDIA, exist_ok=True)
        Image.new("RGB", (64, 64), "green").save(f"{GECICI_MEDIA}/site-logo.png")
        self.foto = self.haber(baslik="ESKİ BAŞLIK", resim=test_resmi())
        self.yazisiz = self.haber(baslik="FOTOĞRAFSIZ")

    def dosya(self, kayitlar):
        f = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8")
        json.dump(kayitlar, f, ensure_ascii=False)
        f.close()
        return f.name

    def kayitlar(self):
        return [
            {"pk": self.foto.pk, "baslik": "Yeni Başlık", "ozet": "Özet", "icerik": "<p>Metin</p>",
             "kapak": {"tur": "foto", "kaynak": self.foto.resim.name}},
            {"pk": self.yazisiz.pk, "baslik": "Fotoğrafsız Haber", "ozet": "Ö", "icerik": "<p>M</p>", "kapak": {"tur": "yazili"}},
        ]

    def test_deneme_modu_degistirmez(self):
        call_command("haberleri_duzenle", self.dosya(self.kayitlar()))
        self.foto.refresh_from_db()
        self.assertEqual(self.foto.baslik, "ESKİ BAŞLIK")

    def test_uygula_metin_kapak_ve_gecmis(self):
        call_command("haberleri_duzenle", self.dosya(self.kayitlar()), "--uygula")
        self.foto.refresh_from_db()
        self.yazisiz.refresh_from_db()
        self.assertEqual(self.foto.baslik, "Yeni Başlık")
        self.assertTrue(self.foto.resim.name.startswith("haber_resimleri/kapak-"))
        im = Image.open(self.yazisiz.resim.path)
        self.assertEqual(im.size, (1600, 900))
        self.assertTrue(Version.objects.get_for_object(self.foto).exists())
