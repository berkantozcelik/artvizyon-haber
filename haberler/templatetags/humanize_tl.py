from django import template

register = template.Library()


@register.filter
def tl(deger):
    """12500 -> '12.500 ₺'"""
    try:
        return f"{int(deger):,} ₺".replace(",", ".")
    except (TypeError, ValueError):
        return ""
