from django.urls import path
from . import views

urlpatterns = [
    path('', views.specialist_list, name='specialist_list'),
    path('appointments/', views.manage_appointments, name='manage_appointments'),
    path('appointments/<int:pk>/status/<str:status>/', views.update_appointment_status_admin, name='update_appointment_status_admin'),
    path('appointments/<int:pk>/delete/', views.delete_appointment, name='delete_appointment'),
    path('<int:pk>/', views.specialist_detail, name='specialist_detail'),
    path('schedule/', views.manage_schedule, name='manage_schedule'),
    path('appointment/<int:pk>/status/<str:status>/', views.update_appointment_status, name='update_appointment_status'),
]
