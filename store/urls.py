from django.urls import path
from . import views
from django.contrib.auth.views import LogoutView

urlpatterns = [
    path('', views.home, name='home'),

    # Product URLs
    path('products/', views.product_list, name='product_list'),
    path('products/<slug:slug>/', views.product_detail, name='product_detail'),
    path('category/<slug:category_slug>/', views.product_list, name='product_by_category'),
    path('addresses/', views.address_book, name='address_book'),
    path('notification-settings/', views.notification_settings, name='notification_settings'),
    path('new-arrivals/', views.new_arrivals_page, name='new_arrivals'),
    path("sale/", views.sale, name="sale"),
    
    # Cart URLs
    path('cart/', views.cart, name='cart'),
    path('cart/add/<int:product_id>/', views.add_to_cart, name='add_to_cart'),
    path('cart/update/<int:item_id>/', views.update_cart_item, name='update_cart_item'),
    path('cart/remove/<int:item_id>/', views.remove_from_cart, name='remove_from_cart'),
    path('cart/clear/', views.clear_cart, name='clear_cart'),
    path('cart/apply-promo/', views.apply_promo_code, name='apply_promo_code'),

    path('checkout/', views.checkout, name='checkout'),
    path('order-confirmation/<str:order_number>/', views.order_confirmation, name='order_confirmation'),
    path('payment-methods/', views.payment_methods, name='payment_methods'),
    path('orders/<str:order_number>/', views.order_detail, name='order_detail'),
    path('place-order/', views.place_order, name='place_order'),


    # Account URLs
    path('signup/', views.signup, name='signup'),
    path('profile/', views.profile, name='profile'),
    path('profile/edit/', views.edit_profile, name='edit_profile'),
    path('orders/', views.order_history, name='order_history'),
    path('saved-items/', views.saved_items, name='saved_items'),
    path('privacy-settings/', views.privacy_settings, name='privacy_settings'),
    path('logout/', LogoutView.as_view(next_page='home'), name='logout'),
    path('admin/orders/<int:order_id>/update-status/', views.update_order_status, name='update_order_status'),
]
