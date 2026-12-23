"""
Регистрация, вход, выход и личный кабинет.

Регистрация в два шага: форма с данными → код из SMS. Пока код не введён,
данные лежат в сессии (пароль — уже в виде хеша), учётная запись не создаётся.
"""
import time

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.hashers import make_password
from django.db import transaction
from django.shortcuts import redirect, render
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from bookings.grouping import group_bookings
from bookings.models import Booking
from bookings.services import cancellation_refund, run_regulations
from gizmo import client as gizmo_client

from .forms import CodeForm, LoginForm, RegisterForm
from .models import Role, User
from .sms import CODE_TTL_SECONDS, MAX_ATTEMPTS, new_code, send_sms

SESSION_KEY = 'pending_registration'


def _send_code(request, pending):
    pending['code'] = new_code()
    pending['sent_at'] = time.time()
    pending['attempts'] = 0
    request.session[SESSION_KEY] = pending
    send_sms(pending['phone'], f'EASY GAME: код подтверждения {pending["code"]}')
    if settings.SMS_EMULATION:
        messages.info(request, f'SMS (тестовый режим): код подтверждения {pending["code"]}')


def register(request):
    """Шаг 1: имя, телефон, пароль, согласие на обработку ПДн."""
    if request.user.is_authenticated:
        return redirect('accounts:cabinet')
    form = RegisterForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        data = form.cleaned_data
        _send_code(request, {'name': data['name'], 'phone': data['phone'], 'password': make_password(data['password'])})
        return redirect('accounts:register_confirm')
    return render(request, 'accounts/register.html', {'form': form})


def register_confirm(request):
    """Шаг 2: проверка кода из SMS и создание учётной записи."""
    pending = request.session.get(SESSION_KEY)
    if not pending:
        return redirect('accounts:register')
    form = CodeForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        expired = time.time() - pending['sent_at'] > CODE_TTL_SECONDS
        if expired or pending['attempts'] >= MAX_ATTEMPTS:
            form.add_error('code', 'Код устарел — запросите новый')
        elif form.cleaned_data['code'] != pending['code']:
            pending['attempts'] += 1
            request.session[SESSION_KEY] = pending
            form.add_error('code', f'Неверный код. Осталось попыток: {MAX_ATTEMPTS - pending["attempts"]}')
        else:
            with transaction.atomic():
                if User.objects.filter(phone=pending['phone']).exists():
                    messages.error(request, 'Этот номер уже зарегистрирован')
                    return redirect('accounts:login')
                user = User.objects.create(
                    phone=pending['phone'], name=pending['name'], password=pending['password'],
                    role=Role.objects.get(name=Role.CLIENT), consent_at=timezone.now())
            del request.session[SESSION_KEY]
            login(request, user, backend='django.contrib.auth.backends.ModelBackend')
            messages.success(request, f'Добро пожаловать, {user.name}!')
            return redirect('accounts:cabinet')
    return render(request, 'accounts/register_confirm.html', {'form': form, 'phone': pending['phone']})


@require_POST
def register_resend(request):
    pending = request.session.get(SESSION_KEY)
    if not pending:
        return redirect('accounts:register')
    if time.time() - pending['sent_at'] < 30:
        messages.warning(request, 'Новый код можно запросить через 30 секунд')
    else:
        _send_code(request, pending)
    return redirect('accounts:register_confirm')


def login_view(request):
    """Вход по номеру телефона и паролю."""
    if request.user.is_authenticated:
        return redirect('accounts:cabinet')
    form = LoginForm(request, request.POST or None)
    if request.method == 'POST' and form.is_valid():
        login(request, form.user)
        next_url = request.GET.get('next')
        if next_url and url_has_allowed_host_and_scheme(next_url, {request.get_host()}):
            return redirect(next_url)
        return redirect('staff:shift' if form.user.is_employee else 'accounts:cabinet')
    return render(request, 'accounts/login.html', {'form': form})


@require_POST
def logout_view(request):
    logout(request)
    return redirect('club:home')


@login_required
def cabinet(request):
    """Личный кабинет (рисунок 22): активные брони с кнопкой отмены."""
    run_regulations()
    active = Booking.objects.filter(
        client=request.user, status__in=Booking.HOLDING, end__gt=timezone.now(),
    ).select_related('seat__room__zone', 'kind', 'payment')
    groups = group_bookings(active)
    for g in groups:
        g['refund'] = cancellation_refund([b for b in active if b.group == g['group']])
    unread = request.user.notifications.filter(is_read=False, channel='cabinet').count()
    return render(request, 'accounts/cabinet.html', {
        'active': groups, 'unread': unread, 'balance': gizmo_client.get_balance(request.user)})
