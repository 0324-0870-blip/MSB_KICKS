def cart(request):
    """
    Provides cart information to templates.
    """
    cart = getattr(request, "cart", None)

    if cart:
        total_items = cart.items.count()
    else:
        total_items = 0

    return {
        "cart_total_items": total_items,
    }
