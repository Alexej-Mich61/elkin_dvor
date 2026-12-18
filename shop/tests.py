from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.template.loader import render_to_string
from django.test import TestCase, override_settings
from django.urls import reverse

from .models import Category, Product, ProductImage, ProductVariant


class CatalogTestCase(TestCase):
    """Базовый набор данных: категория и товар для тестов ограничений."""

    def setUp(self):
        self.category = Category.objects.create(name="Сосны")
        self.product = Product.objects.create(
            category=self.category, name="Сосна голубая"
        )


class CategoryModelTests(CatalogTestCase):
    def test_slug_created_from_russian_name(self):
        # slugify с allow_unicode сохраняет кириллицу в slug.
        self.assertEqual(self.category.slug, "сосны")

    def test_slug_uniqueness_with_suffix(self):
        # Второй slug с тем же названием получает числовой суффикс.
        duplicate = Category.objects.create(name="Сосны")
        self.assertEqual(duplicate.slug, "сосны-2")

    def test_manual_slug_not_overwritten(self):
        category = Category.objects.create(name="Ели", slug="el-custom")
        self.assertEqual(category.slug, "el-custom")

    def test_empty_slug_source_raises_validation_error(self):
        # Из названия без букв и цифр slug не построить — ждём ошибку.
        with self.assertRaises(ValidationError):
            Category.objects.create(name="!!!")


class ProductModelTests(CatalogTestCase):
    def test_slug_created_from_name(self):
        self.assertEqual(self.product.slug, "сосна-голубая")

    def test_category_protects_products_on_delete(self):
        # PROTECT: категорию с товарами нельзя удалить (IntegrityError).
        with self.assertRaises(IntegrityError):
            self.category.delete()

    def test_self_recommendation_forbidden(self):
        self.product.related_products.add(self.product)
        with self.assertRaises(ValidationError):
            self.product.full_clean()

    def test_recommendations_are_asymmetric(self):
        stand = Product.objects.create(category=self.category, name="Подставка")

        self.product.related_products.add(stand)

        # Прямая рекомендация есть...
        self.assertIn(stand, self.product.related_products.all())
        # ...а обратная не появляется автоматически.
        self.assertNotIn(self.product, stand.related_products.all())
        # Но обратный related_name позволяет найти «кому рекомендуют этот товар».
        self.assertIn(self.product, stand.recommended_for.all())


class ProductVariantModelTests(CatalogTestCase):
    def test_product_size_pair_unique(self):
        ProductVariant.objects.create(
            product=self.product, size="1,5 м", price=Decimal("3500.00")
        )
        with self.assertRaises(IntegrityError):
            ProductVariant.objects.create(
                product=self.product, size="1,5 м", price=Decimal("4000.00")
            )

    def test_size_trimmed_on_save(self):
        variant = ProductVariant.objects.create(
            product=self.product, size="  1,5 м  ", price=Decimal("3500.00")
        )
        self.assertEqual(variant.size, "1,5 м")

    def test_negative_price_rejected_by_validator(self):
        variant = ProductVariant(
            product=self.product, size="1,5 м", price=Decimal("-1.00")
        )
        with self.assertRaises(ValidationError):
            variant.full_clean()

    def test_negative_price_rejected_by_database(self):
        # Обходим валидаторы и сохраняем напрямую — constraint в БД
        # всё равно не даст записать отрицательную цену.
        with self.assertRaises(IntegrityError):
            ProductVariant.objects.create(
                product=self.product, size="1,5 м", price=Decimal("-1.00")
            )

    def test_negative_stock_rejected_by_database(self):
        with self.assertRaises(IntegrityError):
            ProductVariant.objects.create(
                product=self.product, size="1,5 м", price=Decimal("0.00"), stock=-1
            )


class ProductImageModelTests(CatalogTestCase):
    def test_only_one_main_image_per_product(self):
        ProductImage.objects.create(
            product=self.product, image="a.jpg", is_main=True
        )
        second_main = ProductImage(product=self.product, image="b.jpg", is_main=True)

        # Мягкая проверка на уровне модели даёт понятную ошибку в админке.
        with self.assertRaises(ValidationError):
            second_main.full_clean(exclude=["image"])
        # Без clean() constraint в БД всё равно не пропустит запись.
        with self.assertRaises(IntegrityError):
            second_main.save()

    def test_main_image_sorted_first(self):
        # Записываем основное изображение последним — в выборке оно первое.
        ProductImage.objects.create(product=self.product, image="a.jpg")
        main = ProductImage.objects.create(
            product=self.product, image="b.jpg", is_main=True
        )

        first = ProductImage.objects.filter(product=self.product).first()
        self.assertEqual(first.pk, main.pk)


class PublicCatalogTests(TestCase):
    """Публичные страницы показывают только активные записи и отдают SEO-основу."""

    def setUp(self):
        self.category = Category.objects.create(name="Сосны")
        self.product = Product.objects.create(
            category=self.category, name="Сосна обыкновенная", description="Пушистая"
        )
        self.variant = ProductVariant.objects.create(
            product=self.product, size="1,5 м", price=Decimal("3900.00")
        )
        ProductVariant.objects.create(
            product=self.product, size="2,5 м", price=Decimal("4900.00")
        )

    def test_home_shows_active_product(self):
        response = self.client.get(reverse("shop:home"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Сосна обыкновенная")
        self.assertContains(response, "3 900–4 900 руб.")

    def test_home_catalog_tabs_with_first_category_default(self):
        Category.objects.create(name="Ели")
        response = self.client.get(reverse("shop:home"))

        # Вкладки категорий — кнопки с role="tab"...
        self.assertContains(response, 'role="tablist"')
        self.assertContains(response, 'role="tab"')
        # ...первая по счёту категория выбрана по умолчанию (activeTab в Alpine)...
        self.assertContains(response, "activeTab: 'сосны'")
        # ...и ссылка на страницу категории остаётся доступной.
        self.assertContains(response, 'Все товары категории «Сосны»')

    def test_home_hides_inactive_records(self):
        # Неактивные товар, категория и вариант не должны попасть на главную.
        Category.objects.create(name="Скрытые", is_active=False)
        Product.objects.create(
            category=self.category, name="Сосна невидимка", is_active=False
        )
        ProductVariant.objects.create(
            product=self.product, size="0,5 м", price=Decimal("500.00"), is_active=False
        )

        response = self.client.get(reverse("shop:home"))

        self.assertNotContains(response, "Скрытые")
        self.assertNotContains(response, "Сосна невидимка")
        self.assertNotContains(response, "0,5 м")

    def test_product_without_active_variant_hidden(self):
        lonely = Product.objects.create(category=self.category, name="Без вариантов")
        ProductVariant.objects.create(
            product=lonely, size="1 м", price=Decimal("100.00"), is_active=False
        )

        response = self.client.get(reverse("shop:home"))

        self.assertNotContains(response, "Без вариантов")

    def test_addon_category_products_in_addons_section(self):
        addons = Category.objects.create(name="Подставки", is_addon=True)
        stand = Product.objects.create(category=addons, name="Подставка малая")
        ProductVariant.objects.create(
            product=stand, size="до 2 м", price=Decimal("1500.00")
        )

        response = self.client.get(reverse("shop:home"))

        self.assertContains(response, "популярные дополнения")
        self.assertContains(response, "Подставка малая")

    def test_home_manager_help_between_advantages_and_catalog(self):
        addons = Category.objects.create(name="Подставки", is_addon=True)
        stand = Product.objects.create(category=addons, name="Подставка малая")
        ProductVariant.objects.create(
            product=stand, size="до 2 м", price=Decimal("1500.00")
        )

        response = self.client.get(reverse("shop:home"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'id="manager-help"')
        self.assertContains(response, "img/manager.jpg")
        self.assertContains(
            response,
            '<span class="font-sans text-2xl font-bold uppercase tracking-wide '
            'text-red-400 sm:text-3xl lg:text-2xl lg:text-primary xl:text-3xl">'
            "ONLINE</span>?",
        )
        self.assertContains(
            response,
            'Свяжитесь с нашим менеджером и вы вместе<br class="hidden lg:block">'
            " подберёте идеальную ёлку!",
        )

        html = response.content.decode()
        start = html.index('id="manager-help"')
        catalog = html.index('id="catalog"')
        self.assertLess(html.index('aria-label="Преимущества"'), start)
        self.assertLess(start, catalog)
        section = html[start:catalog]
        self.assertIn('href="tel:+79185843434"', section)
        self.assertIn("+7 (918) 584-34-34", section)
        self.assertIn('href="https://t.me/ElkinDvor_official"', section)
        self.assertIn('aria-label="Написать в MAX"', section)

    def test_home_carousels_have_autoscroll(self):
        # Карусели товаров главной подключены к Alpine-компоненту автопрокрутки.
        response = self.client.get(reverse("shop:home"))
        self.assertContains(response, 'x-data="productCarousel"')
        self.assertContains(response, "js/product_carousel.js")

    def test_floating_contacts_bar_desktop_position_class(self):
        response = self.client.get(reverse("shop:home"))
        self.assertContains(response, "contacts-bar")
        self.assertContains(response, "left-3/4")
        self.assertContains(response, 'aria-label="Быстрые контакты"')

    def test_home_catalog_heading_pulse_spacing_and_card_label(self):
        second = Category.objects.create(name="Ели")
        second_product = Product.objects.create(
            category=second, name="Ель голубая"
        )
        ProductVariant.objects.create(
            product=second_product, size="1,5 м", price=Decimal("4200.00")
        )
        addons = Category.objects.create(name="Подставки", is_addon=True)
        addon_product = Product.objects.create(
            category=addons, name="Подставка кованая"
        )
        ProductVariant.objects.create(
            product=addon_product, size="стандарт", price=Decimal("1200.00")
        )

        response = self.client.get(reverse("shop:home"))
        self.assertEqual(response.status_code, 200)

        html = response.content.decode()
        self.assertRegex(
            html,
            r'<h2[^>]*id="catalog-title"[^>]*>\s*Каталог\s*</h2>',
        )
        self.assertContains(response, "category-name-pulse")
        self.assertContains(response, 'style="--pulse-index: 0"')
        self.assertContains(response, 'style="--pulse-index: 1"')
        self.assertContains(response, "pb-10")
        self.assertContains(response, "sm:pb-14")

        # Заголовок выше вкладок категорий, вкладки — выше карусели.
        catalog_start = html.index('id="catalog"')
        heading = html.index('id="catalog-title"')
        tablist = html.index('role="tablist"')
        panel = html.index('id="panel-')
        self.assertLess(catalog_start, heading)
        self.assertLess(heading, tablist)
        self.assertLess(tablist, panel)

        # В каруселях главной подпись «В карточку», на странице категории — прежняя.
        addons_end = html.index('id="addons"')
        self.assertIn(">В карточку</p>", html[panel:addons_end])
        addons_section = html[addons_end:]
        self.assertIn(">В карточку</p>", addons_section)
        category_response = self.client.get(
            reverse("shop:category", kwargs={"category_slug": self.category.slug})
        )
        self.assertContains(category_response, ">Заказать</p>")
        self.assertNotContains(category_response, ">В карточку</p>")

    def test_category_page_by_slug(self):
        response = self.client.get(
            reverse("shop:category", kwargs={"category_slug": self.category.slug})
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Сосна обыкновенная")
        self.assertContains(response, '<h1', html=False)

    def test_inactive_category_not_public(self):
        hidden = Category.objects.create(name="Архив", is_active=False)
        response = self.client.get(
            reverse("shop:category", kwargs={"category_slug": hidden.slug})
        )
        self.assertEqual(response.status_code, 404)

    def test_product_page_by_slugs(self):
        response = self.client.get(
            reverse(
                "shop:product",
                kwargs={
                    "category_slug": self.category.slug,
                    "product_slug": self.product.slug,
                },
            )
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Сосна обыкновенная")
        self.assertContains(response, "3 900 руб.")
        self.assertContains(response, 'application/ld+json')

    def test_inactive_product_not_public(self):
        hidden = Product.objects.create(
            category=self.category, name="Сосна скрытая", is_active=False
        )
        response = self.client.get(
            reverse(
                "shop:product",
                kwargs={
                    "category_slug": self.category.slug,
                    "product_slug": hidden.slug,
                },
            )
        )
        self.assertEqual(response.status_code, 404)

    def test_variant_price_returns_server_price(self):
        url = reverse(
            "shop:variant_price",
            kwargs={
                "category_slug": self.category.slug,
                "product_slug": self.product.slug,
            },
        )
        response = self.client.get(url, {"variant": self.variant.pk})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "3 900 руб.")

    def test_variant_price_rejects_inactive_variant(self):
        self.variant.is_active = False
        self.variant.save()
        url = reverse(
            "shop:variant_price",
            kwargs={
                "category_slug": self.category.slug,
                "product_slug": self.product.slug,
            },
        )
        response = self.client.get(url, {"variant": self.variant.pk})
        self.assertEqual(response.status_code, 404)

    def test_related_products_only_active(self):
        stand = Product.objects.create(category=self.category, name="Подставка")
        ProductVariant.objects.create(
            product=stand, size="до 3 м", price=Decimal("1500.00")
        )
        self.product.related_products.add(stand)
        hidden = Product.objects.create(
            category=self.category, name="Скрытая подставка", is_active=False
        )
        self.product.related_products.add(hidden)

        response = self.client.get(
            reverse(
                "shop:product",
                kwargs={
                    "category_slug": self.category.slug,
                    "product_slug": self.product.slug,
                },
            )
        )

        self.assertContains(response, "Подставка")
        self.assertNotContains(response, "Скрытая подставка")

    def test_sitemap_and_robots(self):
        response = self.client.get("/sitemap.xml")
        self.assertEqual(response.status_code, 200)
        # URL в sitemap отдаются в percent-encoding.
        self.assertContains(response, "/catalog/")

        response = self.client.get("/robots.txt")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Sitemap:")
        self.assertContains(response, "/admin/", html=False)

        # Корневой /favicon.ico — его ищет робот Яндекса.
        response = self.client.get("/favicon.ico")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "image/x-icon")


class CatalogMenuTests(TestCase):
    """Выпадающее меню «Каталог» в шапке: категории и товары на каждой странице."""

    def setUp(self):
        self.category = Category.objects.create(name="Сосны")
        self.product = Product.objects.create(
            category=self.category, name="Сосна обыкновенная"
        )
        ProductVariant.objects.create(
            product=self.product, size="1,5 м", price=Decimal("3900.00")
        )

    def test_menu_in_header_on_any_page(self):
        # Меню наполняется context processor'ом, поэтому проверяем страницу
        # без каталога — ссылки на неё попадают только из шапки.
        response = self.client.get(reverse("shop:privacy"))

        self.assertContains(response, 'id="catalog-menu"')
        self.assertContains(
            response,
            reverse("shop:category", kwargs={"category_slug": self.category.slug}),
        )
        self.assertContains(
            response,
            reverse(
                "shop:product",
                kwargs={
                    "category_slug": self.category.slug,
                    "product_slug": self.product.slug,
                },
            ),
        )

    def test_menu_hides_inactive_and_empty(self):
        # Категория без товаров, неактивная категория и товар без активных
        # вариантов в меню не попадают — как и в каталог на главной.
        Category.objects.create(name="Пустышки")
        hidden = Category.objects.create(name="Архивные", is_active=False)
        Product.objects.create(category=hidden, name="Товар архива")
        no_variant = Product.objects.create(
            category=self.category, name="Сосна без вариантов"
        )
        ProductVariant.objects.create(
            product=no_variant, size="1 м", price=Decimal("100.00"), is_active=False
        )

        response = self.client.get(reverse("shop:privacy"))

        self.assertNotContains(response, "Пустышки")
        self.assertNotContains(response, "Архивные")
        self.assertNotContains(response, "Сосна без вариантов")


class LegalPagesTests(TestCase):
    """Юридические страницы: уведомление о cookies (ФЗ-152/420) и политики."""

    def test_privacy_page_public(self):
        response = self.client.get(reverse("shop:privacy"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Политика конфиденциальности")
        self.assertContains(response, "cookies")

    def test_personal_data_page_public(self):
        response = self.client.get(reverse("shop:personal_data"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Политика обработки персональных данных")
        # Ключевое требование: трансграничная передача не осуществляется.
        self.assertContains(response, "Трансграничная передача не осуществляется")

    def test_home_contains_cookie_banner(self):
        response = self.client.get(reverse("shop:home"))

        # Баннер подключён в base.html и показывается до выбора пользователя...
        self.assertContains(response, 'id="cookie-banner"')
        # ...обе кнопки одинакового размера (btn без size-модификаторов)...
        self.assertContains(response, "Принять")
        self.assertContains(response, "Отказаться")
        # ...и в тексте есть ссылка на политику конфиденциальности.
        self.assertContains(response, reverse("shop:privacy"))

    def test_yandex_metrika_wired_behind_consent(self):
        # Счётчик Яндекс Метрики встроен в механизм согласия: его код есть
        # на странице (внутри loadAnalytics), но выполняется он только после
        # «Принять» — до согласия запросов к mc.yandex.ru быть не должно.
        response = self.client.get(reverse("shop:home"))
        self.assertContains(response, "mc.yandex.ru/metrika/tag.js?id=114602242")
        self.assertContains(response, "ym(114602242, 'init'")
        # Двойной вызов подряд не должен повторно инициализировать счётчик.
        self.assertContains(response, "analyticsLoaded")
        # Внутри iframe (карты/Вебвизор Метрики) счётчик загружается сразу,
        # без ожидания localStorage cookie_consent.
        self.assertContains(response, "if (window.self !== window.top)")
        self.assertContains(response, "loadAnalytics();")


class FrameOptionsForMetrikaTests(TestCase):
    """Заголовки встраивания во фрейм для инструментов Яндекс Метрики."""

    @classmethod
    def setUpTestData(cls):
        category = Category.objects.create(name="Ёли")
        product = Product.objects.create(category=category, name="Ёль обыкновенная")
        ProductVariant.objects.create(
            product=product, size="2 м", price=Decimal("5000.00")
        )
        cls.category_url = reverse("shop:category", args=[category.slug])
        cls.product_url = reverse(
            "shop:product", args=[category.slug, product.slug]
        )

    def test_public_pages_have_csp_frame_ancestors_and_no_xfo(self):
        urls = [
            reverse("shop:home"),
            self.category_url,
            self.product_url,
            reverse("cart:detail"),
            reverse("shop:privacy"),
            reverse("shop:personal_data"),
            reverse("shop:offline_points"),
        ]
        for url in urls:
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertEqual(response.status_code, 200)
                self.assertNotIn("X-Frame-Options", response.headers)
                csp = response.headers.get("Content-Security-Policy", "")
                self.assertTrue(csp.startswith("frame-ancestors 'self' "))
                self.assertIn("https://metrika.yandex.ru", csp)
                self.assertIn("https://metrica.yandex.ru", csp)
                self.assertIn("https://webvisor.com", csp)
                self.assertIn("https://*.webvisor.com", csp)
                # Ограничиваем только источники фрейма: скрипты и стили CSP не трогает.
                self.assertNotIn("script-src", csp)
                self.assertNotIn("default-src", csp)

    def test_admin_staff_and_login_pages_keep_xfo_deny(self):
        from django.contrib.auth import get_user_model

        for url in ("/admin/login/", reverse("login")):
            with self.subTest(url=url, auth=False):
                response = self.client.get(url)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(
                    response.headers.get("X-Frame-Options"), "DENY"
                )
                self.assertNotIn("Content-Security-Policy", response.headers)

        User = get_user_model()
        user = User.objects.create_superuser(
            username="admin-frame-test",
            email="admin@example.com",
            password="test-password-123",
        )
        self.client.force_login(user)

        for url in ("/admin/", reverse("orders:staff_orders")):
            with self.subTest(url=url, auth=True):
                response = self.client.get(url)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(
                    response.headers.get("X-Frame-Options"), "DENY"
                )
                self.assertNotIn("Content-Security-Policy", response.headers)

    def test_non_html_non_200_and_confirmation_keep_xfo_deny(self):
        for url in (
            reverse("robots"),
            "/net-takoy-stranicy-404/",
            reverse("orders:confirmation"),
        ):
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertEqual(
                    response.headers.get("X-Frame-Options"), "DENY"
                )
                self.assertNotIn("Content-Security-Policy", response.headers)


class OfflinePointsPageTests(TestCase):
    """Секция офлайн-точек на главной и страница с картой точек продаж."""

    def test_home_offline_points_section_above_contacts(self):
        response = self.client.get(reverse("shop:home"))
        self.assertEqual(response.status_code, 200)

        text = (
            "В “Ёлкин Двор” удобно покупать по‑разному: можно оформить заказ "
            "с доставкой, а можно приехать и выбрать новогоднее дерево лично. "
            "Если хочется пощупать ветки, сравнить пушистость и сразу забрать ёлку — "
            "найдите удобную точку продаж на карте"
        )
        self.assertContains(response, text)
        self.assertContains(response, "img/offline-840x420.webp")
        self.assertContains(
            response,
            f'<a href="{reverse("shop:offline_points")}"',
            html=False,
        )
        self.assertContains(response, "Адреса")
        self.assertNotContains(response, "Адреса точек в Ростове")

        # Секция расположена выше блока контактов.
        html = response.content.decode()
        self.assertLess(html.index(text), html.index('id="contacts"'))

    def test_offline_points_page_public(self):
        response = self.client.get(reverse("shop:offline_points"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "<h1", html=False)
        self.assertContains(response, "Уличные точки продаж")
        self.assertNotContains(response, "Офлайн-точки продаж")
        self.assertNotContains(response, "noindex")
        self.assertContains(
            response,
            "https://api-maps.yandex.ru/services/constructor/1.0/js/"
            "?um=constructor%3Ac048b4baa54ae056ad913f8bac1a35f674cfd4c4554d99ba06abb1c3d48ef08a"
            "&amp;width=100%25&amp;height=720&amp;lang=ru_RU&amp;scroll=true",
        )

    def test_offline_points_addresses_listed_above_map(self):
        response = self.client.get(reverse("shop:offline_points"))
        self.assertEqual(response.status_code, 200)

        districts = (
            "Ленинский район",
            "Кировский район",
            "Октябрьский район",
            "Ворошиловский район",
        )
        addresses = (
            "Ростов-на-Дону, Московская улица, 51",
            "Ростов-на-Дону, улица Максима Горького, 116",
            "Ростов-на-Дону, улица Варфоломеева, 278",
            "Ростов-на-Дону, улица Текучёва, 135",
            "Ростов-на-Дону, Буденновский проспект, 96",
            "Ростов-на-Дону, Буденновский проспект, 98Б (в сквере)",
            "Ростов-на-Дону, проспект Ленина, 125",
            "Ростов-на-Дону, микрорайон Северный, улица Добровольского, 17",
            "Ростов-на-Дону, микрорайон Северный, проспект Космонавтов, 11",
        )
        for district in districts:
            self.assertContains(response, district)
        for address in addresses:
            self.assertContains(response, address)

        # Список адресов расположен выше карты.
        html = response.content.decode()
        self.assertLess(
            html.index("Адреса точек продаж"),
            html.index("https://api-maps.yandex.ru/services/constructor/"),
        )


class PromoQuizSectionTests(TestCase):
    """Парящая коробка в hero и модальное окно викторины «Секретный промокод»."""

    def test_floating_box_in_hero_and_quiz_section_removed(self):
        response = self.client.get(reverse("shop:home"))
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, 'id="secret-promo"')
        self.assertNotContains(response, "img/secret_promo_code.jpg")
        self.assertNotContains(response, "Хочу скидку!")

        self.assertContains(response, "img/box/box_256.png")
        self.assertContains(response, 'x-ref="quizButton"')
        self.assertContains(response, '@click="openQuiz()"')
        self.assertContains(response, "promo-quiz-float")
        self.assertContains(response, "Игра «Секретный промокод»")

        html = response.content.decode()
        box = html.index("img/box/box_256.png")
        advantages = html.index('aria-label="Преимущества"')
        manager = html.index('id="manager-help"')
        self.assertLess(box, advantages)
        self.assertLess(advantages, manager)

    def test_quiz_modal_contains_question_answers_and_promo_code(self):
        response = self.client.get(reverse("shop:home"))
        self.assertContains(
            response, "Поиграем? Приз - промокод со скидкой на любую покупку!"
        )
        self.assertContains(
            response,
            "Какое из представленных животных является символом наступающего 2027 года?",
        )
        self.assertContains(response, "img/horse.jpg")
        self.assertContains(response, "img/cat.jpg")
        self.assertContains(response, "img/red_goat.jpg")
        self.assertContains(response, "chooseAnimal('horse')")
        self.assertContains(response, "chooseAnimal('cat')")
        self.assertContains(response, "chooseAnimal('red_goat')")
        self.assertContains(response, "Упс, не угадали, попробуйте ещё раз!")
        self.assertContains(response, "Ура! Вы угадали!")
        self.assertNotContains(response, "Поздравляем, вы угадали!")
        self.assertRegex(
            response.content.decode(),
            r"<strong[^>]*>скидка 20%</strong>",
        )
        self.assertContains(response, "launchConfetti()")
        self.assertContains(response, "КОЗА")
        self.assertContains(response, "copyPromoCode()")
        self.assertContains(
            response,
            "Его можно применить в форме заказа любого товара на сайте",
        )


class ErrorPagesTests(TestCase):
    """Страницы ошибок подхватываются в production-режиме (DEBUG=False)."""

    @override_settings(DEBUG=False)
    def test_custom_404_page(self):
        # В production несуществующий URL отдаёт наш 404.html, а не technical 404.
        response = self.client.get("/такой-страницы-нет/")
        self.assertEqual(response.status_code, 404)
        self.assertContains(response, "Такой страницы нет", status_code=404)
        self.assertContains(response, reverse("shop:home"), status_code=404)

    def test_error_templates_render(self):
        # Все шаблоны ошибок собираются; 500.html автономен и рендерится
        # без запроса и контекст-процессоров.
        for template_name in ("404.html", "403.html", "500.html"):
            html = render_to_string(template_name)
            self.assertIn("Ёлкин двор", html)
