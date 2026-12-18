from decimal import Decimal

from django.db import migrations


def create_quiz_promo_code(apps, schema_editor):
    """Промокод-приз викторины «Секретный промокод» на главной.
    Существующий код не перезаписывается: настройки меняются в админке."""
    PromoCode = apps.get_model("orders", "PromoCode")
    PromoCode.objects.get_or_create(
        code="КОЗА",
        defaults={
            "discount_type": "percent",
            "discount_value": Decimal("20.00"),
            "is_active": True,
        },
    )


class Migration(migrations.Migration):

    dependencies = [
        ("orders", "0004_alter_outgoingemail_kind_and_more"),
    ]

    operations = [
        migrations.RunPython(create_quiz_promo_code, migrations.RunPython.noop),
    ]
