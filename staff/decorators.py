"""Ролевая модель доступа (RBAC): страницы персонала открываются только нужным ролям."""
from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied


def role_required(need: str):
    def decorator(view):
        @wraps(view)
        @login_required
        def wrapper(request, *args, **kwargs):
            if not request.user.has_role(need):
                raise PermissionDenied('Недостаточно прав')
            return view(request, *args, **kwargs)
        return wrapper
    return decorator
