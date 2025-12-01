from django import template
from django.conf import settings
from django.utils import timezone
from django.utils.timesince import timesince

register = template.Library()

@register.filter(is_safe=True)
def currency(value):
    """
    Format a numeric value as currency using CURRENCY_SYMBOL from settings if set.
    Usage: {{ order.total|currency }}
    """
    try:
        symbol = getattr(settings, "CURRENCY_SYMBOL", "₱")
        return f"{symbol}{float(value):,.2f}"
    except (TypeError, ValueError):
        return value

@register.filter
def short_datetime(value):
    """
    Return a short "time since" label for datetimes.
    Usage: {{ order.created_at|short_datetime }}
    """
    if not value:
        return ""
    try:
        now = timezone.now()
        return timesince(value, now) + " ago"
    except Exception:
        return value

@register.filter
def order_status_label(status_code):
    """
    Map order status codes to human-readable labels.
    Update the mapping to match your Order model.
    Usage: {{ order.status|order_status_label }}
    """
    mapping = {
        "P": "Pending",
        "C": "Completed",
        "F": "Failed",
        "S": "Shipped",
    }
    return mapping.get(status_code, status_code)