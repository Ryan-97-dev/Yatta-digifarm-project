from django.urls import path
from . import views

urlpatterns = [
    path('<int:order_id>/', views.initiate_payment, name='initiate_payment'),
    path('status/<int:order_id>/', views.payment_status, name='payment_status'),
    path('consultation/<int:appointment_id>/', views.consultation_payment, name='consultation_payment'),
    path('consultation/<int:appointment_id>/status/', views.consultation_payment_status, name='consultation_payment_status'),
    path('consultation/<int:appointment_id>/success/', views.consultation_payment_success, name='consultation_payment_success'),
    path('mpesa/callback/', views.mpesa_callback, name='mpesa_callback'),
]
