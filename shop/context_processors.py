"""Общие контакты магазина — доступны в шапке, подвале и на главной всех страниц.

SHOP_CONTACTS — единый источник контактов: context processor отдаёт его
шаблонам, а письма (orders/emails.py) используют те же значения.
"""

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
