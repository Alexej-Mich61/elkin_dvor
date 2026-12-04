from django.urls import path

from . import staff_views, views

app_name = "orders"

urlpatterns = [
    path("checkout/", views.checkout, name="checkout"),
    path("success/", views.order_confirmation, name="confirmation"),
    # Публичная заявка на обратный звонок (этап 9)
    path("callback/", views.callback_request, name="callback"),
    # Staff-страницы менеджера и администратора (этап 7)
    path("staff/orders/", staff_views.orders_list, name="staff_orders"),
    path("staff/orders/export/", staff_views.orders_export, name="staff_orders_export"),
    path("staff/orders/<int:pk>/", staff_views.order_detail, name="staff_order_detail"),
    path("staff/orders/<int:pk>/export/", staff_views.order_export, name="staff_order_export"),
    path("staff/orders/<int:pk>/edit/", staff_views.order_edit, name="staff_order_edit"),
    path("staff/orders/<int:pk>/delete/", staff_views.order_delete, name="staff_order_delete"),
    path("staff/orders/<int:pk>/status/", staff_views.order_status, name="staff_order_status"),
    path("staff/customers/", staff_views.customers_list, name="staff_customers"),
    path("staff/customers/export/", staff_views.customers_export, name="staff_customers_export"),
    path(
        "staff/customers/export/all/",
        staff_views.customers_export_all,
        name="staff_customers_export_all",
    ),
    # Staff-страница «Звонки» (этап 9)
    path("staff/callbacks/", staff_views.callbacks_list, name="staff_callbacks"),
    path(
        "staff/callbacks/export/",
        staff_views.callbacks_export,
        name="staff_callbacks_export",
    ),
    path(
        "staff/callbacks/<int:pk>/",
        staff_views.callback_detail,
        name="staff_callback_detail",
    ),
    path(
        "staff/callbacks/<int:pk>/export/",
        staff_views.callback_export,
        name="staff_callback_export",
    ),
    path(
        "staff/callbacks/<int:pk>/edit/",
        staff_views.callback_edit,
        name="staff_callback_edit",
    ),
    path(
        "staff/callbacks/<int:pk>/delete/",
        staff_views.callback_delete,
        name="staff_callback_delete",
    ),
    path(
        "staff/callbacks/<int:pk>/status/",
        staff_views.callback_status,
        name="staff_callback_status",
    ),
]
