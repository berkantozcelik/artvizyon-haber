"""RSS beslemeleri: haber uygulamaları (Bundle, Flipboard, Feedly vb.) haberleri buradan çeker.

/rss/                  -> son 50 haber
/rss/<kategori-slug>/  -> o kategorinin son 50 haberi
/rss/tam/              -> son 50 haber, tam metinle (Flipboard için)
Yalnızca yayında olan (saati gelmiş) haberler görünür; zamanlanmış haberler saati gelince eklenir.
"""
import re

from django.contrib.sites.models import Site
from django.contrib.syndication.views import Feed
from django.shortcuts import get_object_or_404
from django.utils.feedgenerator import Enclosure, Rss201rev2Feed
from django.utils.html import strip_tags
from django.utils.text import Truncator

from .models import Haber, Kategori

ADET = 50


class ResimliRss(Rss201rev2Feed):
    """Standart RSS 2.0 + her haberin kapak resmi için <media:content> (çoğu uygulama bunu okur)."""

    def rss_attributes(self):
        nitelikler = super().rss_attributes()
        nitelikler["xmlns:media"] = "http://search.yahoo.com/mrss/"
        return nitelikler

    def add_item_elements(self, handler, item):
        super().add_item_elements(handler, item)
        if item.get("resim_url"):
            handler.addQuickElement("media:content", "", {"url": item["resim_url"], "medium": "image",
                                                          "type": "image/jpeg"})


class SonHaberler(Feed):
    feed_type = ResimliRss
    link = "/"
    description = "Artvin'den son dakika ve yerel haberler — Gazeteci Sami Özçelik"
    language = "tr"

    def get_object(self, request, slug=None):
        return get_object_or_404(Kategori, slug=slug) if slug else None

    def title(self, kategori):
        return f"Artvizyon Haber — {kategori.isim}" if kategori else "Artvizyon Haber"

    def items(self, kategori):
        qs = Haber.objects.yayinda().select_related("kategori")
        if kategori:
            qs = qs.filter(kategori=kategori)
        return qs.order_by("-yayin_tarihi")[:ADET]

    def item_title(self, haber):
        return haber.baslik

    def item_description(self, haber):
        """Özet; 300 karakterden kısaysa metnin başıyla tamamlanır (Flipboard 300+ karakter ister)."""
        ozet = " ".join((haber.ozet or "").split())
        govde = " ".join(strip_tags(haber.icerik or "").split())
        if len(ozet) < 300 and govde and not govde.startswith(ozet[:60]):
            ozet = f"{ozet} {govde}".strip()
        elif len(ozet) < 300:
            ozet = govde or ozet
        return Truncator(ozet).chars(400)

    def item_pubdate(self, haber):
        return haber.yayin_tarihi

    def item_categories(self, haber):
        return [haber.kategori.isim]

    def item_author_name(self, haber):
        return "Artvizyon Haber"

    def _resim_url(self, haber):
        if not haber.resim:
            return None
        return f"https://{Site.objects.get_current().domain}{haber.resim.url}"

    def item_enclosures(self, haber):
        url = self._resim_url(haber)
        if not url:
            return []
        try:
            boyut = str(haber.resim.size)
        except OSError:
            boyut = "0"
        return [Enclosure(url, boyut, "image/jpeg")]

    def item_extra_kwargs(self, haber):
        return {"resim_url": self._resim_url(haber)}


class TamMetinRss(ResimliRss):
    """Flipboard gibi tam metin isteyen uygulamalar için: <content:encoded> içinde haberin tamamı."""

    def rss_attributes(self):
        nitelikler = super().rss_attributes()
        nitelikler["xmlns:content"] = "http://purl.org/rss/1.0/modules/content/"
        return nitelikler

    def add_item_elements(self, handler, item):
        super().add_item_elements(handler, item)
        if item.get("tam_metin"):
            handler.addQuickElement("content:encoded", item["tam_metin"])


class TamMetinHaberler(SonHaberler):
    """/rss/tam/ — Flipboard'a verilen tam metin beslemesi (son 50 haber)."""

    feed_type = TamMetinRss

    def get_object(self, request, slug=None):
        return None

    def item_extra_kwargs(self, haber):
        alanlar = super().item_extra_kwargs(haber)
        site = f"https://{Site.objects.get_current().domain}"
        govde = re.sub(r'(src|href)="/', rf'\1="{site}/', haber.icerik or "")
        kapak = f'<p><img src="{alanlar["resim_url"]}" alt=""></p>' if alanlar.get("resim_url") else ""
        alanlar["tam_metin"] = kapak + govde
        return alanlar
