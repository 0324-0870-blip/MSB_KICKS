from django.contrib import admin
from .models import Category, Product, ProductImage, ProductSize, Cart, CartItem, Order, OrderItem, UserProfile
from django.utils.html import format_html
from django.utils.safestring import mark_safe
from django.urls import reverse


class ProductImageInline(admin.TabularInline):
    model = ProductImage
    extra = 4
    max_num = 8

class ProductSizeInline(admin.TabularInline):
    model = ProductSize
    extra = 3

@admin.register(Category)   
class CategoryAdmin(admin.ModelAdmin):
    list_display = ['name', 'slug', 'description']
    prepopulated_fields = {'slug': ('name',)}
    search_fields = ['name']

@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ('name', 'category', 'price', 'sale_price', 'is_new', 'is_on_sale', 'created_at')
    list_filter = ('category', 'is_new', 'is_on_sale', 'created_at')
    search_fields = ('name', 'description')
    prepopulated_fields = {"slug": ("name",)} 
    list_editable = ('price', 'sale_price', 'is_new', 'is_on_sale')
    inlines = [ProductImageInline, ProductSizeInline]
    readonly_fields = ('created_at', 'updated_at')


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    readonly_fields = ('product', 'product_name', 'price', 'quantity', 'subtotal')
    
    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = [
        'order_number', 'user', 'first_name', 'last_name', 
        'total_amount', 'status', 'created_at', 'order_actions'
    ]
    list_filter = ['status', 'created_at']
    search_fields = ['order_number', 'user__username', 'user__email', 'first_name', 'last_name']
    readonly_fields = [
        'order_number', 'user', 'created_at', 'updated_at',
        'total_amount', 'order_items_summary'
    ]
    inlines = [OrderItemInline]
    
    fieldsets = (
        ('Order Information', {
            'fields': ('order_number', 'user', 'status', 'created_at', 'updated_at')
        }),
        ('Customer Information', {
            'fields': ('first_name', 'last_name', 'email', 'phone')
        }),
        ('Shipping Address', {
            'fields': ('address', 'city', 'state', 'postal_code', 'country')
        }),
        ('Order Details', {
            'fields': ('total_amount', 'order_items_summary', 'notes')
        }),
    )
    
    def order_actions(self, obj):
        view_url = reverse('admin:store_order_change', args=[obj.pk])
        return format_html(
            '<a class="button" href="{}">View/Edit</a>',
            view_url
        )
    order_actions.short_description = 'Actions'
    
    def order_items_summary(self, obj):
        items = obj.items.all()
        if not items:
            return "No items"
        
        summary = "<ul>"
        for item in items:
            summary += f"<li>{item.product_name} (Size: {item.size}) - Qty: {item.quantity} - ₱{item.subtotal}</li>"
        summary += "</ul>"
        return mark_safe(summary)
    order_items_summary.short_description = 'Order Items'
    
    def get_queryset(self, request):
        qs = super().get_queryset(request)
        return qs.select_related('user')

# Register other models as needed

admin.site.register(ProductSize)
admin.site.register(Cart)
admin.site.register(CartItem)


@admin.register(OrderItem)
class OrderItemAdmin(admin.ModelAdmin):
    list_display = ['order', 'product', 'size', 'quantity', 'price']
    list_filter = ['order__status']
    search_fields = ['product__name', 'order__order_number']

@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ['user', 'phone_number', 'address']
    search_fields = ['user__username', 'user__email']