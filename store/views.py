from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Q, Sum, F
from django.core.paginator import Paginator
from django.http import JsonResponse
from django.views.decorators.http import require_POST
from decimal import Decimal
import json
from datetime import datetime, timedelta
from .forms import CheckoutForm
from django.db import transaction
from django.utils import timezone
from django.contrib.admin.views.decorators import staff_member_required

from .models import (
    Product, Category, Cart, CartItem, Order, OrderItem, UserProfile
)
from .forms import (
    CustomUserCreationForm, UserUpdateForm, ProfileUpdateForm, CheckoutForm
)
from .utils import get_or_create_cart, generate_order_number


# ----------------------------------------------------
# HOME
# ----------------------------------------------------
def home(request):
    featured_products = Product.objects.filter(is_featured=True, is_active=True)[:8]
    categories = Category.objects.all()[:6]
    new_arrivals = Product.objects.filter(is_active=True).order_by('-created_at')[:8]

    return render(request, 'home.html', {
        'featured_products': featured_products,
        'categories': categories,
        'new_arrivals': new_arrivals,
    })


# ----------------------------------------------------
# PRODUCT LIST
# ----------------------------------------------------
def product_list(request, category_slug=None):
    products = Product.objects.filter(is_active=True)
    categories = Category.objects.all()

    # category filtering
    current_category = None
    if category_slug:
        current_category = get_object_or_404(Category, slug=category_slug)
        products = products.filter(category=current_category)
    elif request.GET.get('category'):
        current_category = get_object_or_404(Category, slug=request.GET.get('category'))
        products = products.filter(category=current_category)

    # search
    if request.GET.get('search'):
        search_query = request.GET.get('search')
        products = products.filter(
            Q(name__icontains=search_query) |
            Q(description__icontains=search_query)
        )

    # gender
    if request.GET.get('gender'):
        products = products.filter(gender=request.GET.get('gender'))

    # price
    if request.GET.get('min_price'):
        products = products.filter(price__gte=request.GET.get('min_price'))
    if request.GET.get('max_price'):
        products = products.filter(price__lte=request.GET.get('max_price'))

    # featured
    if request.GET.get('featured'):
        products = products.filter(is_featured=True)

    # sale
    if request.GET.get('sale'):
        products = products.filter(original_price__isnull=False)

    # sorting
    sort_by = request.GET.get('sort', 'newest')
    sorting_options = {
        'newest': '-created_at',
        'oldest': 'created_at',
        'price_low': 'price',
        'price_high': '-price',
        'name_asc': 'name',
        'name_desc': '-name',
    }
    products = products.order_by(sorting_options.get(sort_by, '-created_at'))

    # pagination
    paginator = Paginator(products, 12)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    return render(request, 'products/product_list.html', {
        'products': page_obj,
        'categories': categories,
        'current_category': current_category,
        'is_paginated': page_obj.has_other_pages(),
        'page_obj': page_obj,
    })


# ----------------------------------------------------
# PRODUCT DETAIL
# ----------------------------------------------------
def product_detail(request, slug):
    product = get_object_or_404(Product, slug=slug)
    return render(request, 'products/product_detail.html', {'product': product})


# ----------------------------------------------------
# CART VIEW
# ----------------------------------------------------
def cart(request):
    cart = get_or_create_cart(request)
    cart_items = cart.items.all()

    recommended_products = Product.objects.filter(
        is_featured=True, is_active=True
    ).exclude(id__in=[item.product.id for item in cart_items])[:4]

    return render(request, 'cart/cart.html', {
        'cart': cart,
        'cart_items': cart_items,
        'recommended_products': recommended_products,
    })


# ----------------------------------------------------
# ADD TO CART (AJAX)
# ----------------------------------------------------
@login_required
@require_POST
def add_to_cart(request, product_id):
    product = get_object_or_404(Product, id=product_id, is_active=True)
    cart = get_or_create_cart(request)

    size = request.POST.get('size', '')
    quantity = int(request.POST.get('quantity', 1))

    if not product.has_stock(size, quantity):
        return JsonResponse({'success': False, 'message': 'Not enough stock available'})

    cart_item, created = CartItem.objects.get_or_create(
        cart=cart, product=product, size=size,
        defaults={'quantity': quantity}
    )

    if not created:
        cart_item.quantity += quantity
        cart_item.save()

    return JsonResponse({
        'success': True,
        'message': 'Product added to cart',
        'cart_total_items': cart.get_total_items()
    })


# ----------------------------------------------------
# UPDATE CART ITEM (AJAX)
# ----------------------------------------------------
@login_required
@require_POST
def update_cart_item(request, item_id):
    cart_item = get_object_or_404(CartItem, id=item_id, cart__user=request.user)
    quantity = int(request.POST.get('quantity', 1))

    max_quantity = cart_item.product.get_stock_for_size(cart_item.size)
    if quantity > max_quantity:
        return JsonResponse({'success': False, 'message': f'Only {max_quantity} available'})

    if quantity < 1:
        return JsonResponse({'success': False, 'message': 'Quantity must be at least 1'})

    cart_item.quantity = quantity
    cart_item.save()

    cart = cart_item.cart

    return JsonResponse({
        'success': True,
        'item_total': str(cart_item.get_total_price()),
        'cart_total': str(cart.get_total_price()),
        'cart_items_count': cart.get_total_items()
    })


# ----------------------------------------------------
# REMOVE FROM CART (AJAX)
# ----------------------------------------------------
@login_required
@require_POST
def remove_from_cart(request, item_id):
    cart_item = get_object_or_404(CartItem, id=item_id, cart__user=request.user)
    cart = cart_item.cart
    cart_item.delete()

    return JsonResponse({
        'success': True,
        'message': 'Item removed',
        'cart_total': str(cart.get_total_price()),
        'cart_items_count': cart.get_total_items()
    })


# ----------------------------------------------------
# CLEAR CART (AJAX)
# ----------------------------------------------------
@login_required
@require_POST
def clear_cart(request):
    cart = get_or_create_cart(request)
    cart.items.all().delete()
    return JsonResponse({"success": True})


# ----------------------------------------------------
# APPLY PROMO CODE
# ----------------------------------------------------
@login_required
@require_POST
def apply_promo_code(request):
    promo_code = request.POST.get('promo_code', '').strip().upper()
    cart = get_object_or_404(Cart, user=request.user)

    valid_promo_codes = {
        'SAVE10': 0.10,
        'SAVE20': 0.20,
        'MSB10': 0.10,
    }

    if promo_code not in valid_promo_codes:
        return JsonResponse({'success': False, 'message': 'Invalid promo code'})

    discount_percentage = valid_promo_codes[promo_code]
    cart_total = cart.get_total_price()
    discount_amount = cart_total * Decimal(str(discount_percentage))
    new_total = cart_total - discount_amount

    request.session['promo_code'] = promo_code
    request.session['discount_amount'] = str(discount_amount)

    return JsonResponse({
        'success': True,
        'message': f'{discount_percentage * 100}% discount applied',
        'discount_amount': str(discount_amount),
        'new_total': str(new_total),
    })


# ----------------------------------------------------
# CHECKOUT
# ----------------------------------------------------

@login_required
def checkout(request):
    cart = get_object_or_404(Cart, user=request.user)
    cart_items = cart.items.select_related('product').all()
    
    if not cart_items:
        messages.error(request, "Your cart is empty.")
        return redirect('cart_view')
    
    # Check stock availability for all items
    for item in cart_items:
        if not item.product.has_stock(item.size, item.quantity):
            available = item.product.get_stock(item.size)
            messages.error(
                request,
                f"Insufficient stock for {item.product.name} (Size: {item.size}). "
                f"Only {available} available."
            )
            return redirect('cart_view')
    
    if request.method == 'POST':
        form = CheckoutForm(request.POST)
        if form.is_valid():
            with transaction.atomic():
                # Create order
                order = form.save(commit=False)
                order.user = request.user
                
                # Calculate total amount
                subtotal = sum(item.get_total_price() for item in cart_items)
                shipping_method = request.POST.get('shipping_method', 'standard')
                shipping_cost = 50  # Default
                if shipping_method == 'express':
                    shipping_cost = 150
                elif shipping_method == 'same_day':
                    shipping_cost = 250
                
                order.total_amount = subtotal + shipping_cost
                order.save()
                
                # Create order items
                for item in cart_items:
                    OrderItem.objects.create(
                        order=order,
                        product=item.product,
                        product_name=item.product.name,
                        price=item.product.effective_price,
                        quantity=item.quantity,
                        size=item.size
                    )
                    
                    # Reduce stock
                    item.product.reduce_stock(item.size, item.quantity)
                
                # Clear cart
                cart.items.all().delete()
                
                messages.success(request, f"Order {order.order_number} placed successfully!")
                return redirect('order_detail', order_number=order.order_number)
    else:
        # Pre-fill form with user data
        initial_data = {
            'first_name': request.user.first_name,
            'last_name': request.user.last_name,
            'email': request.user.email,
            'country': 'Philippines'
        }
        
        # Try to get user profile data
        if hasattr(request.user, 'userprofile'):
            profile = request.user.userprofile
            initial_data.update({
                'phone': profile.phone_number,
                'address': profile.address
            })
        
        form = CheckoutForm(initial=initial_data)
    
    context = {
        'form': form,
        'cart_items': cart_items,
        'cart_total': sum(item.get_total_price() for item in cart_items)
    }
    return render(request, 'store/checkout.html', context)

@login_required
def order_detail(request, order_number):
    order = get_object_or_404(Order, order_number=order_number, user=request.user)
    return render(request, 'store/order_detail.html', {'order': order})

@login_required
def order_history(request):
    orders = Order.objects.filter(user=request.user).order_by('-created_at')
    return render(request, 'store/order_history.html', {'orders': orders})


# ----------------------------------------------------
# ORDER CONFIRMATION
# ----------------------------------------------------
@login_required
def order_confirmation(request, order_number):
    order = get_object_or_404(Order, order_number=order_number, user=request.user)
    return render(request, 'order_confirmation.html', {'order': order})

@login_required
def place_order(request):
    if request.method != "POST":
        return redirect('checkout')

    cart_items = CartItem.objects.filter(user=request.user)
    if not cart_items.exists():
        messages.error(request, "Your cart is empty.")
        return redirect('cart')

    # Create the order
    order = Order.objects.create(
        user=request.user,
        first_name=request.POST.get('first_name'),
        last_name=request.POST.get('last_name'),
        address=request.POST.get('address'),
        city=request.POST.get('city'),
        state=request.POST.get('state'),
        postal_code=request.POST.get('postal_code'),
        country=request.POST.get('country'),
        total_amount=0
    )

    total = 0

    # Create order items
    for item in cart_items:
        order_item = OrderItem.objects.create(
            order=order,
            product=item.product,
            product_name=item.product.name,
            quantity=item.quantity,
            price=item.product.price,
            size=item.size,
            subtotal=item.subtotal(),
        )
        total += item.subtotal()

    # Update order total
    order.total_amount = total
    order.save()

    # Clear the cart
    cart_items.delete()

    # Redirect to confirmation page
    return redirect('order_confirmation', order_number=order.order_number)


# ----------------------------------------------------
# ORDER HISTORY
# ----------------------------------------------------
@login_required
def order_history(request):
    orders = Order.objects.filter(user=request.user).order_by('-created_at')
    paginator = Paginator(orders, 10)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    return render(request, 'accounts/order_history.html', {'page_obj': page_obj})


# ----------------------------------------------------
# ACCOUNT MANAGEMENT
# ----------------------------------------------------
def signup(request):
    if request.method == 'POST':
        form = CustomUserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            UserProfile.objects.create(user=user)
            messages.success(request, f'Account created!')
            login(request, user)
            return redirect('home')
    else:
        form = CustomUserCreationForm()

    return render(request, 'accounts/signup.html', {'form': form})


@login_required
def edit_profile(request):
    profile = request.user.userprofile

    if request.method == 'POST':
        form = ProfileUpdateForm(request.POST, request.FILES, instance=profile)
        if form.is_valid():
            form.save()
            return redirect('profile')
    else:
        form = ProfileUpdateForm(instance=profile)

    return render(request, 'accounts/edit_profile.html', {'form': form})


@login_required
def profile(request):
    try:
        profile = request.user.userprofile
    except UserProfile.DoesNotExist:
        profile = UserProfile.objects.create(user=request.user)

    if request.method == 'POST':
        user_form = UserUpdateForm(request.POST, instance=request.user)
        profile_form = ProfileUpdateForm(request.POST, request.FILES, instance=profile)

        if user_form.is_valid() and profile_form.is_valid():
            user_form.save()
            profile_form.save()
            messages.success(request, 'Profile updated!')
            return redirect('profile')
    else:
        user_form = UserUpdateForm(instance=request.user)
        profile_form = ProfileUpdateForm(instance=profile)

    return render(request, 'accounts/profile.html', {
        'user_form': user_form,
        'profile_form': profile_form,
    })


# Simple pages
@login_required
def saved_items(request):
    return render(request, 'accounts/saved_items.html')

def address_book(request):
    return render(request, 'accounts/address_book.html')

@login_required
def payment_methods(request):
    return render(request, 'accounts/payment_methods.html')

@login_required
def privacy_settings(request):
    return render(request, 'accounts/privacy_settings.html')

@login_required
def notification_settings(request):
    return render(request, 'accounts/notification_settings.html')


# ----------------------------------------------------
# NEW ARRIVALS
# ----------------------------------------------------
def new_arrivals_page(request):
    thirty_days_ago = datetime.now() - timedelta(days=30)
    new_arrivals = Product.objects.filter(
        created_at__gte=thirty_days_ago,
        is_active=True
    ).order_by('-created_at')

    paginator = Paginator(new_arrivals, 12)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    return render(request, 'products/new_arrivals.html', {
        'products': page_obj,
        'categories': Category.objects.all(),
        'is_paginated': page_obj.has_other_pages(),
        'page_obj': page_obj,
    })


# ----------------------------------------------------
# SALE PAGE
# ----------------------------------------------------
def sale(request):
    products = Product.objects.filter(is_featured=True).prefetch_related('sizes')

    for product in products:
        product.total_stock = product.sizes.aggregate(total=Sum('stock'))['total'] or 0

    return render(request, 'products/sale.html', {'products': products})

@staff_member_required
def update_order_status(request, order_id):
    order = get_object_or_404(Order, id=order_id)
    
    if request.method == 'POST':
        new_status = request.POST.get('status')
        if new_status in dict(Order.STATUS_CHOICES).keys():
            order.status = new_status
            order.save()
            messages.success(request, f"Order {order.order_number} status updated to {order.get_status_display()}")
        else:
            messages.error(request, "Invalid status")
    
    return redirect('admin:store_order_change', order.id)