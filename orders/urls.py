from django.urls import path
from . import views

urlpatterns = [
    path('cart/', views.view_cart, name='view_cart'),
    path('cart/add/<int:product_id>/', views.add_to_cart, name='add_to_cart'),
    path('cart/remove/<int:product_id>/', views.remove_from_cart, name='remove_from_cart'),
    path('checkout/', views.checkout, name='checkout'),
    path('payment/<int:order_id>/', views.order_payment, name='orders_payment'),
    path('payment/<int:order_id>/status/', views.order_payment_status, name='orders_payment_status'),
    path('farmer-dashboard/orders/', views.farmer_orders, name='orders_farmer_orders'),
    path('buyer-dashboard/orders/', views.buyer_orders, name='orders_buyer_orders'),
    path('manage/', views.manage_orders, name='manage_orders'),
    path('add/', views.add_order, name='add_order'),
    path('<int:pk>/edit/', views.edit_order, name='edit_order'),
    path('<int:pk>/status/<str:status>/', views.update_order_status, name='update_order_status'),
    path('<int:pk>/delete/', views.delete_order, name='delete_order'),
]
