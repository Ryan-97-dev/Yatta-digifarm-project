from django.contrib import admin
from .models import Product

@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ('name', 'farmer', 'category', 'price', 'quantity_available', 'is_available')
    list_filter = ('category', 'is_available')
    search_fields = ('name', 'description')
