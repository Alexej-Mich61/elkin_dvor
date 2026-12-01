"""Данные для всех страниц: контакты магазина и меню «Каталог» в шапке.

SHOP_CONTACTS — единый источник контактов: context processor отдаёт его
шаблонам, а письма (orders/emails.py) используют те же значения.
"""

from django.db.models import Prefetch

from .models import Category
from .views import public_products_queryset

SHOP_CONTACTS = {
    "SHOP_NAME": "Ёлкин двор",
    "SHOP_PHONE_DISPLAY": "+7 (918) 584-34-34",
    "SHOP_PHONE_TEL": "+79185843434",
    "SHOP_TELEGRAM_URL": "https://t.me/ElkinDvor_official",
    "SHOP_MAX_URL": "https://max.ru/u/f9LHodD0cOIfSoTlE9sBtxKZfYmuu-mP5WMDPrvbyXMx5MDOvK4hOANfMKk",
    "SHOP_EMAIL": "elkindvor@inbox.ru",
    "SHOP_ADDRESS": "г. Ростов-на-Дону, ул. Таганрогская, 140/4",
}


def contacts(request):
    return dict(SHOP_CONTACTS)


def catalog_menu(request):
    """Активные категории с активными товарами для меню «Каталог» в шапке."""
    categories = (
        Category.objects.filter(is_active=True)
        .prefetch_related(Prefetch("products", queryset=public_products_queryset()))
        .order_by("sort_order", "name")
    )
    # Пустые категории не показываем — как в каталоге на главной.
    return {"menu_categories": [c for c in categories if c.products.all()]}
