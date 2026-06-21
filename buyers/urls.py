from django.urls import path
from . import views

urlpatterns = [
    path('', views.buyer_overview, name='buyer_overview'),
    path('products/', views.buyer_browse_products, name='buyer_browse_products'),
    path('products/<int:pk>/', views.buyer_product_detail, name='buyer_product_detail'),
    path('products/<int:product_id>/add/', views.buyer_add_to_cart, name='buyer_add_to_cart'),
    path('cart/', views.buyer_cart, name='buyer_cart'),
    path('checkout/', views.buyer_checkout, name='buyer_checkout'),
    path('orders/', views.buyer_orders, name='buyer_orders'),
    path('orders/<int:pk>/', views.buyer_order_detail, name='buyer_order_detail'),
    path('payment/<int:order_id>/', views.buyer_payment, name='buyer_payment'),
    path('payment/<int:order_id>/status/', views.buyer_payment_status, name='buyer_payment_status'),
    path('payment/<int:order_id>/success/', views.buyer_payment_success, name='buyer_payment_success'),
    path('payment/<int:order_id>/receipt/', views.buyer_payment_receipt, name='buyer_payment_receipt'),
    path('reviews/', views.buyer_reviews, name='buyer_reviews'),
    path('reviews/submit/<int:order_id>/', views.buyer_review_submit, name='buyer_review_submit'),
    path('reviews/<int:pk>/edit/', views.buyer_review_edit, name='buyer_review_edit'),
    path('reviews/<int:pk>/delete/', views.buyer_review_delete, name='buyer_review_delete'),
    path('notifications/', views.buyer_notifications, name='buyer_notifications'),
    path('notifications/mark-read/', views.buyer_notifications_mark_read, name='buyer_notifications_mark_read'),
    path('profile/', views.buyer_profile, name='buyer_profile'),
]
