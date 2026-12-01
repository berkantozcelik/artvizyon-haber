from django import template
from django.template.loader import render_to_string

from haberler.reklam import reklam_sec

register = template.Library()


@register.simple_tag
def reklam(konum, sinif=""):
    """{% reklam 'yan_kare' %} — konumda yayında reklam varsa basar, yoksa hiçbir şey basmaz."""
    secilen = reklam_sec(konum)
    if not secilen:
        return ""
    return render_to_string('partials/reklam.html', {'reklam': secilen, 'konum': konum, 'sinif': sinif})


@register.filter
def ortaya_reklam(icerik, konum="haber_ici"):
    """İçeriğin 2. paragrafından sonra reklam ekler; kısa içerikte sona ekler. Reklam yoksa içeriği aynen döner."""
    from django.utils.safestring import mark_safe

    icerik = icerik or ""
    reklam_html = reklam(konum)
    if not reklam_html:
        return mark_safe(icerik)
    parcalar = icerik.split("</p>")
    if len(parcalar) >= 5:
        return mark_safe("</p>".join(parcalar[:2]) + "</p>" + reklam_html + "</p>".join(parcalar[2:]))
    return mark_safe(icerik + reklam_html)
