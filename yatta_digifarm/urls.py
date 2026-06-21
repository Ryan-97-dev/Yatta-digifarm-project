"""
URL configuration for yatta_digifarm project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/4.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static

from users import views as user_views
from orders import views as order_views

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', user_views.home, name='home'),
    path('users/', include('users.urls')),
    path('products/', include('products.urls')),
    path('orders/', include('orders.urls')),
    path('farmer-dashboard/orders/', order_views.farmer_orders, name='farmer_dashboard_orders'),
    path('buyer-dashboard/orders/', order_views.buyer_orders, name='buyer_dashboard_orders'),
    path('payments/', include('payments.urls')),
    path('advisories/', include('advisories.urls')),
    path('notifications/', include('notifications.urls')),
    path('reviews/', include('reviews.urls')),
    path('buyer/', include('buyers.urls')),
] + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
