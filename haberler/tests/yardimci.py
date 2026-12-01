import shutil
import tempfile
from io import BytesIO

from PIL import Image
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings

from haberler.models import Haber, Kategori, KoseYazari, KoseYazisi, Siir

GECICI_MEDIA = tempfile.mkdtemp(prefix="artvizyon-test-media-")


def test_resmi(name="test.jpg"):
    image = Image.new("RGB", (10, 10), "white")
    buffer = BytesIO()
    image.save(buffer, format="JPEG")
    return SimpleUploadedFile(name, buffer.getvalue(), content_type="image/jpeg")


@override_settings(MEDIA_ROOT=GECICI_MEDIA)
class SiteTestCase(TestCase):
    """Gerçek media/ klasörünü kirletmeyen temel test sınıfı."""

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(GECICI_MEDIA, ignore_errors=True)

    @classmethod
    def setUpTestData(cls):
        cls.kategori = Kategori.objects.create(isim="Gündem")

    def haber(self, **kw):
        kw.setdefault("baslik", "Test Haberi")
        kw.setdefault("icerik", "<p>İçerik</p>")
        kw.setdefault("kategori", self.kategori)
        return Haber.objects.create(**kw)

    def yazar(self, **kw):
        kw.setdefault("ad_soyad", "Test Yazar")
        kw.setdefault("resim", test_resmi())
        return KoseYazari.objects.create(**kw)

    def yazi(self, **kw):
        kw.setdefault("yazar", self.yazar())
        kw.setdefault("baslik", "Test Yazısı")
        kw.setdefault("icerik", "<p>Yazı</p>")
        return KoseYazisi.objects.create(**kw)

    def siir(self, **kw):
        kw.setdefault("baslik", "Test Şiiri")
        kw.setdefault("sair", "Şair")
        kw.setdefault("siir_metni", "<p>Dize</p>")
        return Siir.objects.create(**kw)
