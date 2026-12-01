import random

from django.db.models import F

from .models import Reklam


def reklam_sec(konum):
    """Konumdaki yayında reklamlardan birini rastgele seçer, gösterimini artırır. Yoksa None."""
    adaylar = list(Reklam.objects.yayinda(konum))
    if not adaylar:
        return None
    secilen = random.choice(adaylar)
    Reklam.objects.filter(pk=secilen.pk).update(gosterim=F('gosterim') + 1)
    return secilen
