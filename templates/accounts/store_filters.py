from django import template

register = template.Library()

@register.filter
def status_color(status):
    colors = {
        'pending': 'warning',
        'confirmed': 'info',
        'processing': 'primary',
        'shipped': 'success',
        'delivered': 'success',
        'cancelled': 'danger'
    }
    return colors.get(status, 'secondary')

@register.filter
def total_subtotal(items):
    return sum(item.subtotal for item in items)