from django.urls import path
from . import views

urlpatterns = [
    path('product/<int:product_id>/', views.add_product_review, name='add_product_review'),
    path('specialist/<int:specialist_id>/', views.add_specialist_review, name='add_specialist_review'),
]
