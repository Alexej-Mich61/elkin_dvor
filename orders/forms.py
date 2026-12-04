"""Форма оформления заказа (этап 5).

Обязательны только имя, телефон и адрес доставки; email и примечание
необязательны. Телефон нормализуется для поиска покупателя; в заказ
попадает введённый пользователем вид. Цены и суммы форма не принимает —
они пересчитываются сервером при создании заказа.
"""
from django import forms

from shop.models import Category, Product

from .models import (
    ADDRESS_MAX_LENGTH,
    CONTACT_NAME_MAX_LENGTH,
    PHONE_MAX_LENGTH,
    CallbackRequest,
    Order,
    normalize_phone,
)

NOTE_MAX_LENGTH = 1000

# Диапазон допустимой длины нормализованного телефона: +7 XXX XXX-XX-XX — 11 цифр,
# без кода страны — 10; запас сверху на редкие форматы.
PHONE_MIN_DIGITS = 10
PHONE_MAX_DIGITS = 15


class CheckoutForm(forms.Form):
    """Контакты и адрес доставки. Поля с ошибками выделяются в шаблоне,
    введённые данные Django возвращает в form.data без потерь."""

    name = forms.CharField(
        label="Имя",
        min_length=2,
        max_length=CONTACT_NAME_MAX_LENGTH,
        help_text="Как к вам обращаться — например, Мария.",
        error_messages={
            "required": "Пожалуйста, укажите имя.",
            "min_length": "Имя слишком короткое — уточните, пожалуйста.",
        },
    )
    phone = forms.CharField(
        label="Телефон",
        max_length=PHONE_MAX_LENGTH,
        help_text="Позвоним, чтобы подтвердить заказ и доставку. "
        "Например: +7 (918) 123-45-67.",
        error_messages={"required": "Пожалуйста, укажите телефон для связи."},
    )
    email = forms.EmailField(
        label="Email",
        required=False,
        max_length=254,
        help_text="Необязательно: пришлём подтверждение заказа.",
        error_messages={"invalid": "Похоже, в адресе опечатка — проверьте, пожалуйста."},
    )
    address = forms.CharField(
        label="Адрес доставки",
        min_length=5,
        max_length=ADDRESS_MAX_LENGTH,
        help_text="Улица, дом, квартира или офис, этаж, код домофона.",
        error_messages={
            "required": "Пожалуйста, укажите адрес доставки.",
            "min_length": "Адрес слишком короткий — добавьте улицу и дом.",
        },
    )
    note = forms.CharField(
        label="Примечание к заказу",
        required=False,
        max_length=NOTE_MAX_LENGTH,
        widget=forms.Textarea(attrs={"rows": 3}),
        help_text="Необязательно: удобное время доставки, пожелания к виду ёлки.",
    )
    consent = forms.BooleanField(
        # Согласие на обработку персональных данных (152-ФЗ): без галочки
        # заказ не оформляется. В заказ не сохраняется — фиксируется факт
        # отмеченного согласия на момент оформления в рамках этой формы.
        error_messages={
            "required": "Чтобы оформить заказ, подтвердите согласие "
            "на обработку персональных данных."
        },
    )
    website = forms.CharField(
        # Honeypot-ловушка для спам-ботов (этап 8): в шаблоне поле вынесено
        # за пределы экрана, люди его не видят и не заполняют; боты,
        # заполняющие все поля подряд, выдают себя. Проверка — в clean().
        label="Ваш сайт",
        required=False,
        max_length=100,
    )

    def clean(self):
        cleaned_data = super().clean()
        if cleaned_data.get("website"):
            # Отправку с заполненной ловушкой отклоняем как спам; сообщение
            # нарочно нейтральное, без намёка на механизм защиты.
            raise forms.ValidationError(
                "Не удалось оформить заказ. Попробуйте ещё раз "
                "или позвоните нам — оформим заказ по телефону."
            )
        return cleaned_data

    def clean_phone(self):
        phone = self.cleaned_data["phone"].strip()
        digits = normalize_phone(phone)
        if not (PHONE_MIN_DIGITS <= len(digits) <= PHONE_MAX_DIGITS):
            raise forms.ValidationError(
                "Похоже, в номере ошибка: нужно от 10 до 15 цифр. "
                "Проверьте, пожалуйста."
            )
        return phone

    def clean_email(self):
        # Пустой email — нормально (необязательное поле), нормализуем непустой.
        email = self.cleaned_data["email"].strip().lower()
        return email


# --- Заявка на обратный звонок (этап 9) --------------------------------------


class CallbackRequestForm(forms.Form):
    """Публичная форма «Перезвоните мне!»: имя и телефон + скрытые поля
    источника. Источник серверно проверяемый: разрешены только
    home_contacts (без товара) и product (товар обязан существовать в базе);
    произвольные URL/названия/ID отклоняются. Отдельной галочки согласия
    и JS-маски телефона нет — текст согласия показан в форме (см. §14
    architecture.md). Видимых label нет — поля подписаны aria-label
    в шаблоне и placeholder'ами."""

    name = forms.CharField(
        label="Ваше имя",
        min_length=2,
        max_length=CONTACT_NAME_MAX_LENGTH,
        error_messages={
            "required": "Пожалуйста, укажите имя.",
            "min_length": "Имя слишком короткое — уточните, пожалуйста.",
        },
    )
    phone = forms.CharField(
        label="Телефон",
        max_length=PHONE_MAX_LENGTH,
        error_messages={"required": "Пожалуйста, укажите телефон для звонка."},
    )
    source = forms.ChoiceField(
        label="Источник",
        choices=CallbackRequest.SOURCE_CHOICES,
        error_messages={"invalid_choice": "Не удалось определить источник заявки."},
    )
    product = forms.IntegerField(required=False, min_value=1)
    website = forms.CharField(
        # Honeypot-ловушка для спам-ботов (как в форме заказа, этап 8):
        # в шаблоне поле вынесено за экран, люди его не заполняют.
        label="Ваш сайт",
        required=False,
        max_length=100,
    )

    def clean_phone(self):
        phone = self.cleaned_data["phone"].strip()
        digits = normalize_phone(phone)
        if not (PHONE_MIN_DIGITS <= len(digits) <= PHONE_MAX_DIGITS):
            raise forms.ValidationError(
                "Похоже, в номере ошибка: нужно от 10 до 15 цифр. "
                "Проверьте, пожалуйста."
            )
        return phone

    def clean(self):
        cleaned_data = super().clean()
        if cleaned_data.get("website"):
            # Отправку с заполненной ловушкой отклоняем как спам; сообщение
            # нарочно нейтральное, без намёка на механизм защиты.
            raise forms.ValidationError(
                "Не удалось отправить заявку. Попробуйте ещё раз "
                "или позвоните нам."
            )

        # Перекрёстная проверка источника и товара: подменить их браузером
        # нельзя — для home_contacts товар запрещён, для product обязателен
        # и обязан существовать в базе.
        source = cleaned_data.get("source")
        product_id = cleaned_data.get("product")
        product = None
        if source == CallbackRequest.SOURCE_PRODUCT:
            if product_id:
                product = (
                    Product.objects.select_related("category")
                    .filter(pk=product_id)
                    .first()
                )
            if product is None:
                raise forms.ValidationError(
                    "Не удалось определить товар. Обновите страницу "
                    "и попробуйте ещё раз."
                )
        elif source == CallbackRequest.SOURCE_HOME_CONTACTS and product_id:
            raise forms.ValidationError(
                "Некорректный источник заявки. Обновите страницу "
                "и попробуйте ещё раз."
            )
        cleaned_data["product"] = product
        return cleaned_data


# --- Staff-страницы менеджера (этап 7) ----------------------------------------

PROMO_FILTER_CHOICES = (
    ("", "Все заказы"),
    ("yes", "С промокодом"),
    ("no", "Без промокода"),
)


class OrderFilterForm(forms.Form):
    """Фильтр списка заказов на staff-странице. Параметры — только чтение,
    данные заказов не меняет; разбор очищенных значений — staff_services."""

    date_from = forms.DateField(
        label="Дата с",
        required=False,
        input_formats=["%Y-%m-%d"],
        widget=forms.DateInput(attrs={"type": "date"}),
    )
    date_to = forms.DateField(
        label="Дата по",
        required=False,
        input_formats=["%Y-%m-%d"],
        widget=forms.DateInput(attrs={"type": "date"}),
    )
    status = forms.ChoiceField(
        label="Статус",
        required=False,
        choices=[("", "Все статусы")] + list(Order.STATUS_CHOICES),
    )
    category = forms.ModelChoiceField(
        label="Категория товара",
        required=False,
        queryset=Category.objects.none(),  # заполняем в __init__ (см. ниже)
        empty_label="Все категории",
    )
    promo = forms.ChoiceField(
        label="Промокод",
        required=False,
        choices=PROMO_FILTER_CHOICES,
    )
    search = forms.CharField(label="Поиск", required=False, max_length=100)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["category"].queryset = Category.objects.order_by(
            "sort_order", "name"
        )


class CallbackFilterForm(forms.Form):
    """Фильтр списка заявок на звонок на staff-странице «Звонки».
    Параметры — только чтение, данные заявок не меняет; разбор очищенных
    значений — staff_services."""

    date_from = forms.DateField(
        label="Дата с",
        required=False,
        input_formats=["%Y-%m-%d"],
        widget=forms.DateInput(attrs={"type": "date"}),
    )
    date_to = forms.DateField(
        label="Дата по",
        required=False,
        input_formats=["%Y-%m-%d"],
        widget=forms.DateInput(attrs={"type": "date"}),
    )
    status = forms.ChoiceField(
        label="Статус",
        required=False,
        choices=[("", "Все статусы")] + list(CallbackRequest.STATUS_CHOICES),
    )
    search = forms.CharField(label="Поиск", required=False, max_length=100)


class OrderEditForm(forms.ModelForm):
    """Редактирование заказа менеджером (модальное окно на staff-странице).

    Доступны контактный снимок и статус — их правка — служебная
    необходимость (опечатки в адресе/телефоне, ручной перевод статуса).
    Деньги и позиции — исторический снимок: не редактируются никогда
    (см. docs/architecture.md §6), в форме показываются только для чтения.
    """

    class Meta:
        model = Order
        fields = ["name", "phone", "email", "address", "note", "status"]
        widgets = {"note": forms.Textarea(attrs={"rows": 3})}

    def clean_phone(self):
        phone = self.cleaned_data["phone"].strip()
        digits = normalize_phone(phone)
        if not (PHONE_MIN_DIGITS <= len(digits) <= PHONE_MAX_DIGITS):
            raise forms.ValidationError(
                "Похоже, в номере ошибка: нужно от 10 до 15 цифр. "
                "Проверьте, пожалуйста."
            )
        return phone

    def clean_email(self):
        return self.cleaned_data["email"].strip().lower()


class CallbackEditForm(forms.ModelForm):
    """Редактирование заявки на звонок менеджером (модальное окно
    staff-страницы «Звонки», этап 9).

    Доступны имя, телефон, статус и примечание; источник, даты создания
    и метаданные смены статуса не редактируются (метаданные проставляет
    единый метод CallbackRequest.change_status). Поле status объявлено
    отдельно и исключено из Meta.fields, чтобы ModelForm не записывала
    его в экземпляр мимо change_status — смену статуса выполняет view.
    """

    status = forms.ChoiceField(
        label="Статус", choices=CallbackRequest.STATUS_CHOICES
    )

    class Meta:
        model = CallbackRequest
        fields = ["name", "phone", "note"]
        widgets = {"note": forms.Textarea(attrs={"rows": 3})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk:
            self.fields["status"].initial = self.instance.status

    def clean_phone(self):
        phone = self.cleaned_data["phone"].strip()
        digits = normalize_phone(phone)
        if not (PHONE_MIN_DIGITS <= len(digits) <= PHONE_MAX_DIGITS):
            raise forms.ValidationError(
                "Похоже, в номере ошибка: нужно от 10 до 15 цифр. "
                "Проверьте, пожалуйста."
            )
        return phone
