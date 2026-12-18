from django.conf import settings
from django.utils.deprecation import MiddlewareMixin


class PublicFrameOptionsMiddleware(MiddlewareMixin):
    """Разрешает показ публичных страниц во фреймах Яндекс Метрики через CSP.

    Вебвизор, карты кликов/ссылок/скроллинга и аналитика форм открывают страницы
    сайта в iframe со своих доменов. Вместо X-Frame-Options такие ответы получают
    Content-Security-Policy: frame-ancestors (только свой сайт и домены Метрики).
    Служебные разделы, страница подтверждения заказа, POST, ошибки и не-HTML
    остаются с X-Frame-Options: DENY от штатного XFrameOptionsMiddleware.
    """

    PROTECTED_PREFIXES = (
        "/admin",
        "/accounts",
        "/orders/staff",
        "/orders/success",
    )

    def process_response(self, request, response):
        if not self._is_public_html_response(request, response):
            return response

        response.headers.pop("X-Frame-Options", None)
        response["Content-Security-Policy"] = (
            "frame-ancestors " + " ".join(settings.METRIKA_FRAME_ANCESTORS)
        )
        # Этот middleware стоит в MIDDLEWARE после XFrameOptionsMiddleware,
        # поэтому его process_response вызывается раньше; флаг не даёт штатному
        # middleware повторно поставить X-Frame-Options.
        response.xframe_options_exempt = True
        return response

    def _is_public_html_response(self, request, response):
        if request.method not in ("GET", "HEAD") or response.status_code != 200:
            return False

        path = request.path_info
        for prefix in self.PROTECTED_PREFIXES:
            if path == prefix or path.startswith(prefix + "/"):
                return False

        content_type = response.headers.get("Content-Type", "")
        return content_type.lower().startswith("text/html")
