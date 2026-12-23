from django.contrib.auth.decorators import login_required
from django.shortcuts import render

from .models import Notification


@login_required
def inbox(request):
    """Уведомления в личном кабинете. Открыли — значит прочитали."""
    items = list(Notification.objects.filter(user=request.user, channel=Notification.CABINET)[:50])
    Notification.objects.filter(user=request.user, is_read=False).update(is_read=True)
    return render(request, 'notifications/inbox.html', {'items': items})
