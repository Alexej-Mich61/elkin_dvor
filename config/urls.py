from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.contrib.sitemaps.views import sitemap
from django.urls import include, path
from django.views.generic import TemplateView

from shop import views as shop_views
from shop.sitemaps import CategorySitemap, ProductSitemap, StaticSitemap

sitemaps = {
    "static": StaticSitemap,
    "categories": CategorySitemap,
    "products": ProductSitemap,
}

urlpatterns = [
    path("admin/", admin.site.urls),
    # Вход/выход сотрудников (этап 7). Только login/logout: публичной
    # регистрации и самостоятельного сброса пароля в MVP нет.
    path("accounts/login/", auth_views.LoginView.as_view(), name="login"),
    path("accounts/logout/", auth_views.LogoutView.as_view(), name="logout"),
    # Главная и публичный каталог магазина
    path("", include("shop.urls")),
    # Сессионная корзина
    path("cart/", include("cart.urls")),
    # Оформление заказа и подтверждение (orders)
    path("orders/", include("orders.urls")),
    # SEO: карта сайта и правила для роботов
    path("sitemap.xml", sitemap, {"sitemaps": sitemaps}, name="sitemap"),
    path("favicon.ico", shop_views.favicon, name="favicon"),
    path(
        "robots.txt",
        TemplateView.as_view(template_name="robots.txt", content_type="text/plain"),
        name="robots",
    ),
    # Подтверждение прав на сайт в Яндекс Вебмастере (файл должен быть
    # доступен по адресу /yandex_a1e19283618a24b2.html постоянно)
    path(
        "yandex_a1e19283618a24b2.html",
        TemplateView.as_view(template_name="yandex_a1e19283618a24b2.html"),
        name="yandex_verification",
    ),
]

if settings.DEBUG:
    # URL для автообновления браузера (только для разработки!)
    urlpatterns += [path("__reload__/", include("django_browser_reload.urls"))]
    # Раздача загруженных медиа через Django (только для разработки!)
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
