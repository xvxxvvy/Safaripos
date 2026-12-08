from django.contrib import admin
from django.urls import path, include
from usuarios.views import index_redirect_view

urlpatterns = [
    path('', index_redirect_view, name='index'),
    path('admin/', admin.site.urls),
    path('accounts/', include('django.contrib.auth.urls')),
    path('operaciones/', include('operaciones.urls')),
    path('ventas/', include('ventas.urls')),
]