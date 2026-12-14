# URL-маршруты

Актуальный список маршрутов (подключаются в `config/urls.py` и `urls.py` приложений).
При добавлении/изменении маршрутов обновлять этот список.

- `/` — `shop.views.home`, name=`shop:home` (данные каталога из БД).
- `/catalog/<category_slug>/` — `shop.views.category_detail`, name=`shop:category`.
- `/catalog/<category_slug>/<product_slug>/` — `shop.views.product_detail`, name=`shop:product`.
- `/catalog/<category_slug>/<product_slug>/price/?variant=<id>` — HTMX-фрагмент цены, name=`shop:variant_price`.
- `/privacy/` — политика конфиденциальности (TemplateView), name=`shop:privacy`.
- `/personal-data/` — политика обработки персональных данных (TemplateView), name=`shop:personal_data`.
- `/offline-points/` — карта офлайн-точек продаж в Ростове-на-Дону (TemplateView), name=`shop:offline_points`.
- `/cart/` — страница корзины, name=`cart:detail`.
- `/cart/add/` — добавление в корзину (POST), name=`cart:add`.
- `/cart/update/<variant_id>/` — изменение количества (POST, quantity в value кнопки «−»/«+»), name=`cart:update`.
- `/cart/remove/<variant_id>/` — удаление позиции (POST), name=`cart:remove`.
- `/cart/clear/` — очистка корзины (POST), name=`cart:clear`.
- `/cart/promo/` — применение промокода (POST, поле `code`), name=`cart:promo_apply`.
- `/cart/promo/remove/` — удаление промокода из корзины (POST), name=`cart:promo_remove`.
- `/orders/checkout/` — оформление заказа (GET — форма, POST — создание), name=`orders:checkout`.
- `/orders/success/` — подтверждение последнего заказа текущей сессии (URL без ID), name=`orders:confirmation`.
- `/orders/callback/` — публичная заявка на обратный звонок (только POST; HTMX — фрагмент формы/422, без HTMX — PRG), name=`orders:callback`.
- `/orders/staff/orders/` — список заказов менеджера, name=`orders:staff_orders` (только staff с `orders.view_order`).
- `/orders/staff/orders/export/` — Excel видимого набора, name=`orders:staff_orders_export`.
- `/orders/staff/orders/<pk>/` — HTMX-фрагмент просмотра заказа, name=`orders:staff_order_detail`.
- `/orders/staff/orders/<pk>/export/` — Excel одного заказа, name=`orders:staff_order_export`.
- `/orders/staff/orders/<pk>/edit/` — модальное редактирование (GET/POST), name=`orders:staff_order_edit`.
- `/orders/staff/orders/<pk>/delete/` — удаление (POST), name=`orders:staff_order_delete`.
- `/orders/staff/orders/<pk>/status/` — смена статуса из списка (POST), name=`orders:staff_order_status`.
- `/orders/staff/customers/` — клиентская база, name=`orders:staff_customers` (только staff с `orders.view_customer`).
- `/orders/staff/customers/export/` и `/orders/staff/customers/export/all/` — Excel найденных / всей базы, names=`orders:staff_customers_export`, `orders:staff_customers_export_all`.
- `/orders/staff/callbacks/` — заявки на звонок, name=`orders:staff_callbacks` (только staff с `orders.view_callbackrequest`).
- `/orders/staff/callbacks/export/` — Excel видимого набора заявок, name=`orders:staff_callbacks_export`.
- `/orders/staff/callbacks/<pk>/` — HTMX-фрагмент просмотра заявки, name=`orders:staff_callback_detail`.
- `/orders/staff/callbacks/<pk>/export/` — Excel одной заявки, name=`orders:staff_callback_export`.
- `/orders/staff/callbacks/<pk>/edit/` — модальное редактирование (GET/POST), name=`orders:staff_callback_edit`.
- `/orders/staff/callbacks/<pk>/delete/` — удаление (POST), name=`orders:staff_callback_delete`.
- `/orders/staff/callbacks/<pk>/status/` — смена статуса из списка (POST), name=`orders:staff_callback_status`.
- `/accounts/login/`, `/accounts/logout/` — вход/выход сотрудников (стандартные auth views; logout — POST-формой), names=`login`, `logout`.
- `/sitemap.xml`, `/robots.txt` — SEO (django.contrib.sitemaps: главная, категории, товары; домен сайта задаётся в админке Sites; в robots.txt — Clean-param для рекламных меток).
- `/yandex_a1e19283618a24b2.html` — подтверждение прав на сайт в Яндекс Вебмастере (TemplateView, держать постоянно).
- `/favicon.ico` — иконка сайта в корне для робота Яндекса (view отдаёт файл из `static/`).
- `/admin/` — стандартная админка Django.
- `__reload__/` и раздача `/media/` — подключаются только при `DEBUG=True`.
