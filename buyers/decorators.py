from functools import wraps

from django.contrib import messages
from django.shortcuts import redirect


def buyer_required(view_func):
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect('login')
        if request.user.role != 'buyer' and not request.user.is_superuser:
            messages.error(request, 'This area is for buyers only.')
            return redirect('dashboard')
        return view_func(request, *args, **kwargs)
    return wrapper
