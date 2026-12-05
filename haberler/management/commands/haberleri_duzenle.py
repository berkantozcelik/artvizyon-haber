"""Hazırlanmış metin düzeltmelerini ve markalı kapakları haberlere uygular.

Kullanım:
    python manage.py haberleri_duzenle haberler/veri/son10-duzeltme-2026-12-05.json [--uygula]

--uygula verilmezse sadece ne yapılacağını yazar (deneme modu).
Her değişiklik django-reversion ile kaydedilir; panelde "Geçmiş"ten geri alınabilir.
"""
import json
import uuid
from pathlib import Path

from django.conf import settings
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
import reversion

from haberler.araclar.gorsel import markali_kapak, yazili_kapak
from haberler.models import Haber


class Command(BaseCommand):
    help = "JSON dosyasındaki düzeltmeleri ve markalı kapakları haberlere uygular."

    def add_arguments(self, parser):
        parser.add_argument("dosya")
        parser.add_argument("--uygula", action="store_true", help="Değişiklikleri gerçekten kaydet")

    def handle(self, dosya, uygula, **kw):
        kayitlar = json.loads(Path(dosya).read_text(encoding="utf-8"))
        logo = str(Path(settings.MEDIA_ROOT) / "site-logo.png")
        for k in kayitlar:
            try:
                haber = Haber.objects.select_related("kategori").get(pk=k["pk"])
            except Haber.DoesNotExist:
                raise CommandError(f"Haber {k['pk']} bulunamadı")
            kapak = k.get("kapak") or {}
            self.stdout.write(f"#{haber.pk}: {haber.baslik[:50]!r} -> {k['baslik'][:50]!r} | kapak: {kapak.get('tur', '-')}")
            if not uygula:
                continue
            if kapak.get("tur") == "foto":
                veri = default_storage.open(kapak["kaynak"]).read()
                jpeg = markali_kapak(veri, haber.kategori.isim, logo)
            elif kapak.get("tur") == "yazili":
                jpeg = yazili_kapak(k["baslik"], haber.kategori.isim, logo)
            else:
                jpeg = None
            with transaction.atomic(), reversion.create_revision():
                haber.baslik = k["baslik"]
                haber.ozet = k["ozet"]
                haber.icerik = k["icerik"]
                if jpeg:
                    ad = default_storage.save(f"haber_resimleri/kapak-{haber.pk}-{uuid.uuid4().hex[:6]}.jpg", ContentFile(jpeg))
                    haber.resim.name = ad  # işlemciden geçirmeden doğrudan ata (kapak zaten hazır)
                haber.save()
                reversion.set_comment("Dil düzeltmesi ve markalı kapak (toplu düzenleme)")
        self.stdout.write(self.style.SUCCESS("Uygulandı." if uygula else "Deneme modu: hiçbir şey değişmedi. Uygulamak için --uygula ekleyin."))
