"""Оформление заказа, подтверждение и заявка на обратный звонок (этап 9).

Views тонкие: проверка корзины и формы, вызов сервиса создания заказа,
очистка корзины после успешного commit и редиректы. Повторный submit
гасится сочетанием POST/Redirect/GET, очистки корзины после commit
и одноразового checkout-token в сессии (см. docs/architecture.md §9).
Ход оформления логируется logger'ом «orders.flow» (файл logs/order.log)
без персональных данных: фиксируем события, суммы и номер заказа.
Публичная заявка на звонок (callback_request) — тот же подход: HTMX-формы
с ошибками 422, PRG-fallback, антиспам (honeypot + лимит с IP).
"""
import json
import logging
import secrets

from django.conf import settings
from django.contrib import messages
from django.core.cache import cache
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone

from cart.services import Cart
from shop.context_processors import contacts as shop_contacts

from .forms import CallbackRequestForm, CheckoutForm
from .models import Order
from .services import CheckoutError, create_callback_request, create_order

logger = logging.getLogger("orders.flow")

# Одноразовый токен оформления: защита от повторного submit формы.
CHECKOUT_TOKEN_SESSION_KEY = "checkout_token"
# ID заказа, доступного для просмотра в этой сессии (последний оформленный).
# Подтверждение произвольного заказа по перебору ID так не открывается.
LAST_ORDER_SESSION_KEY = "last_order_id"


def _client_ip(request):
    """IP посетителя для антиспам-лимита. За reverse-proxy (nginx) реальный
    адрес приходит в X-Forwarded-For — берём первый адрес из списка."""
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR", "")


def _rate_limited(request, *, key_prefix, limit, window):
    """Простая защита публичных форм от спам-рассылки: не больше limit
    отправок за window секунд с одного IP (второй барьер после
    honeypot-поля в форме).

    Счётчик — в локальном кэше процесса: при нескольких worker'ах лимит
    фактически умножается на их число, для MVP это приемлемо
    (docs/architecture.md §14)."""
    ip = _client_ip(request)
    if not ip:
        return False
    key = f"{key_prefix}:{ip}"
    attempts = cache.get(key)
    if attempts is None:
        cache.set(key, 1, window)
        return False
    if attempts >= limit:
        return True
    try:
        cache.incr(key)
    except ValueError:
        # Ключ истёк между get и incr — начинаем окно заново.
        cache.set(key, 1, window)
    return False


def _checkout_rate_limited(request):
    """Лимит отправок формы заказа (этап 8): CHECKOUT_RATE_LIMIT за
    CHECKOUT_RATE_WINDOW секунд с одного IP."""
    return _rate_limited(
        request,
        key_prefix="checkout-rate",
        limit=settings.CHECKOUT_RATE_LIMIT,
        window=settings.CHECKOUT_RATE_WINDOW,
    )


def _callback_rate_limited(request):
    """Лимит отправок формы заявки на звонок (этап 9): CALLBACK_RATE_LIMIT
    за CALLBACK_RATE_WINDOW секунд с одного IP."""
    return _rate_limited(
        request,
        key_prefix="callback-rate",
        limit=settings.CALLBACK_RATE_LIMIT,
        window=settings.CALLBACK_RATE_WINDOW,
    )


def checkout(request):
    """Форма оформления. Пустую или полностью недоступную корзину оформить нельзя."""
    cart = Cart(request.session)
    contents = cart.contents()

    if request.method == "POST":
        if _checkout_rate_limited(request):
            logger.warning(
                "Оформление заказа: превышен лимит отправок формы с одного IP "
                "(антиспам)."
            )
            messages.error(
                request,
                "Слишком много попыток подряд. Пожалуйста, подождите немного "
                "или позвоните нам — оформим заказ по телефону.",
            )
            return redirect("orders:checkout")
        form = CheckoutForm(request.POST)
        # Токен выдаётся на GET формы; после успешного заказа сгорает.
        token = request.session.get(CHECKOUT_TOKEN_SESSION_KEY)
        token_ok = bool(token) and token == request.POST.get("ct")
        if not contents.available_lines:
            logger.warning(
                "Оформление заказа: попытка оформить пустую или недоступную корзину."
            )
            messages.error(request, "В корзине нет товаров, доступных для заказа.")
            return redirect("cart:detail")
        if not token_ok:
            logger.warning(
                "Оформление заказа: неверный или отсутствующий токен формы "
                "(устаревшая форма или повторный submit)."
            )
            messages.error(
                request, "Форма оформления устарела — попробуйте отправить ещё раз."
            )
            return redirect("orders:checkout")

        if form.is_valid():
            try:
                order = create_order(
                    lines=cart.items.items(),
                    promo_code=cart.promo_code,
                    # Согласие в заказ не передаём — это подтверждение формы,
                    # а не данные заказа.
                    **{
                        key: form.cleaned_data[key]
                        for key in ("name", "phone", "email", "address", "note")
                    },
                )
            except CheckoutError as exc:
                logger.warning("Оформление заказа отклонено: %s", exc)
                messages.error(
                    request, "В корзине нет товаров, доступных для заказа."
                )
                return redirect("cart:detail")
            except Exception:
                # Неожиданный сбой (БД, шаблоны писем и т.п.): фиксируем в логе
                # процесса заказа — стандартный обработчик 500 его не сохраняет
                # в файл (в production консольный handler Django отключён).
                logger.exception(
                    "Ошибка при создании заказа (позиций в корзине: %s).",
                    len(cart.items),
                )
                raise

            # Корзину чистим только после успешного commit транзакции.
            cart.clear()
            request.session.pop(CHECKOUT_TOKEN_SESSION_KEY, None)
            request.session[LAST_ORDER_SESSION_KEY] = order.pk
            logger.info(
                "Создан заказ %s (покупатель #%s): позиций %s, подытог %s, "
                "скидка %s, итог %s, промокод: %s.",
                order.number,
                order.customer_id,
                order.items.count(),
                order.subtotal,
                order.discount,
                order.total,
                order.promo_code or "нет",
            )
            messages.success(
                request, f"Заказ {order.number} оформлен. Спасибо за покупку!"
            )
            return redirect("orders:confirmation")

        logger.info("Оформление заказа: форма не прошла валидацию: %s", form.errors)
        # Ошибки валидации: форма вернётся с данными и пояснениями у полей.
        return render(
            request,
            "orders/checkout.html",
            {"form": form, "contents": contents, "checkout_token": token},
        )

    if not contents.available_lines:
        messages.error(request, "В корзине нет товаров, доступных для заказа.")
        return redirect("cart:detail")

    token = secrets.token_urlsafe(16)
    request.session[CHECKOUT_TOKEN_SESSION_KEY] = token
    return render(
        request,
        "orders/checkout.html",
        {"form": CheckoutForm(), "contents": contents, "checkout_token": token},
    )


def order_confirmation(request):
    """Подтверждение последнего заказа текущей сессии.

    Доступ только через сессию: URL без ID, произвольный заказ по перебору
    не открывается. Без оформленного заказа — на главную."""
    order = None
    order_id = request.session.get(LAST_ORDER_SESSION_KEY)
    if order_id:
        order = (
            Order.objects.filter(pk=order_id)
            .select_related("customer")
            .prefetch_related("items")
            .first()
        )
    if order is None:
        return redirect("shop:home")

    # Данные для карточки заказа (кнопка «Скачать»): JSON уходит в браузер,
    # где canvas рисует изображение без дополнительного запроса к серверу.
    card = {
        "shop": "Ёлкин двор",
        "number": order.number,
        "date": timezone.localtime(order.created_at).strftime("%d.%m.%Y %H:%M"),
        "name": order.name,
        "phone": order.phone,
        "address": order.address,
        "items": [
            {
                "name": item.product_name,
                "size": item.variant_size,
                "quantity": item.quantity,
                "unit_price": str(item.unit_price),
                "total_price": str(item.total_price),
            }
            for item in order.items.all()
        ],
        "subtotal": str(order.subtotal),
        "discount": str(order.discount),
        "promo_code": order.promo_code,
        "total": str(order.total),
        "shop_phone": shop_contacts(request)["SHOP_PHONE_DISPLAY"],
    }
    return render(
        request,
        "orders/order_success.html",
        {"order": order, "order_card_json": json.dumps(card, ensure_ascii=False)},
    )


# --- Заявка на обратный звонок (этап 9) --------------------------------------

# Ответ при превышении антиспам-лимита: нейтральный, с живым каналом связи.
CALLBACK_RATE_LIMIT_MESSAGE = (
    "Слишком много заявок подряд. Пожалуйста, позвоните нам — ответим сразу."
)


def _callback_next_url(request):
    """Внутренний путь возврата из скрытого поля next. Внешние и
    протокол-относительные URL не принимаем (защита от open redirect)."""
    next_url = request.POST.get("next", "")
    if next_url.startswith("/") and not next_url.startswith("//"):
        return next_url
    return reverse("shop:home")


def _callback_form_response(request, form, *, next_url, status, extra=None):
    """HTMX-фрагмент формы заявки: ошибки 422 либо свежая форма после успеха."""
    context = {"form": form, "next": next_url}
    if extra:
        context.update(extra)
    return render(request, "orders/partials/callback_form.html", context, status=status)


def callback_request(request):
    """Публичная отправка заявки на звонок. Только POST.

    HTMX: ошибки — фрагмент формы со статусом 422 (swap разрешён в
    htmx-config), успех — свежая пустая форма + HX-Trigger callback:success
    (Alpine закрывает форму и открывает уведомление «Заявка отправлена!»).
    Без HTMX — обычный PRG: редирект на исходную страницу с messages.
    Ход отправки логируется logger'ом «orders.flow» без персональных данных.
    """
    if request.method != "POST":
        return redirect("shop:home")

    is_htmx = request.headers.get("HX-Request") == "true"
    next_url = _callback_next_url(request)
    logger.info(
        "Отправка формы заявки на звонок (источник: %s).",
        str(request.POST.get("source", ""))[:20],
    )

    form = CallbackRequestForm(request.POST)
    if _callback_rate_limited(request):
        logger.warning(
            "Заявка на звонок: превышен лимит отправок формы с одного IP "
            "(антиспам)."
        )
        form.add_error(None, CALLBACK_RATE_LIMIT_MESSAGE)
    elif form.is_valid():
        try:
            callback = create_callback_request(
                name=form.cleaned_data["name"],
                phone=form.cleaned_data["phone"],
                source=form.cleaned_data["source"],
                product=form.cleaned_data["product"],
            )
        except Exception:
            # Неожиданный сбой (БД, шаблоны писем и т.п.): фиксируем в логе
            # процесса заказа — стандартный обработчик 500 его не сохраняет
            # в файл (в production консольный handler Django отключён).
            logger.exception(
                "Ошибка при создании заявки на звонок (источник: %s).",
                form.cleaned_data["source"],
            )
            raise
        logger.info(
            "Создана заявка на звонок #%s (источник: %s).",
            callback.pk,
            callback.source,
        )
        if is_htmx:
            # Свежая пустая форма взамен заполненной (очистка) + событие:
            # Alpine закроет форму и покажет «Заявка отправлена!».
            response = _callback_form_response(
                request,
                CallbackRequestForm(),
                next_url=next_url,
                status=200,
                extra={
                    "source": form.cleaned_data["source"],
                    "product": form.cleaned_data["product"],
                },
            )
            response["HX-Trigger"] = "callback:success"
            return response
        messages.success(request, "Заявка отправлена! Мы скоро Вам перезвоним.")
        return redirect(next_url)
    else:
        logger.info("Заявка на звонок: форма не прошла валидацию: %s", form.errors)

    # Отказ (валидация, honeypot или антиспам-лимит): ни заявка, ни письмо
    # не создаются.
    if is_htmx:
        return _callback_form_response(request, form, next_url=next_url, status=422)
    first_error = next(iter(form.errors.values()), [None])[0]
    messages.error(
        request,
        first_error or "Не удалось отправить заявку. Попробуйте ещё раз.",
    )
    return redirect(next_url)
