from django.shortcuts import redirect
from django.contrib.auth.decorators import login_required

@login_required
def index_redirect_view(request):
    """Punto de entrada raíz: redirige al flujo de apertura de caja o POS."""
    return redirect('abrir_caja')