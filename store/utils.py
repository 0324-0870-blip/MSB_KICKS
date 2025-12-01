import uuid
from django.conf import settings
from .models import Cart, CartItem
from django.core.mail import send_mail
from django.template.loader import render_to_string

def get_or_create_cart(request):
    # Logged-in users → cart linked to user
    if request.user.is_authenticated:
        cart, created = Cart.objects.get_or_create(user=request.user)
        return cart
    
    # Guest users → cart linked to session
    session_key = request.session.session_key
    if not session_key:
        request.session.create()
        session_key = request.session.session_key

    cart, created = Cart.objects.get_or_create(session_key=session_key)
    return cart

def generate_order_number():
    """
    Generate a unique order number
    """
    return f"MSB{uuid.uuid4().hex[:8].upper()}"

def merge_carts(user, session_cart):
    """
    Merge session cart with user cart when user logs in
    """
    user_cart, created = Cart.objects.get_or_create(user=user)
    
    for session_item in session_cart.items.all():
        user_item, created = CartItem.objects.get_or_create(
            cart=user_cart,
            product=session_item.product,
            size=session_item.size,
            defaults={'quantity': session_item.quantity}
        )
        
        if not created:
            user_item.quantity += session_item.quantity
            user_item.save()
    
    session_cart.delete()
    return user_cart

def send_order_confirmation_email(order):
    subject = f"Order Confirmation - {order.order_number}"
    message = render_to_string('store/email/order_confirmation.html', {'order': order})
    
    send_mail(
        subject,
        message,
        settings.DEFAULT_FROM_EMAIL,
        [order.email],
        html_message=message,
        fail_silently=True,
    )

def send_order_status_update_email(order):
    subject = f"Order Status Update - {order.order_number}"
    message = render_to_string('store/email/order_status_update.html', {'order': order})
    
    send_mail(
        subject,
        message,
        settings.DEFAULT_FROM_EMAIL,
        [order.email],
        html_message=message,
        fail_silently=True,
    )

def _cart_id(request):
    if not request.session.session_key:
        request.session.create()
    return request.session.session_key

def get_cart(request):
    # Logged-in user → always use user cart
    if request.user.is_authenticated:
        cart, created = Cart.objects.get_or_create(user=request.user)
        return cart
    
    # Guest user → use session_key
    session_key = _cart_id(request)
    cart, created = Cart.objects.get_or_create(session_key=session_key)
    return cart
