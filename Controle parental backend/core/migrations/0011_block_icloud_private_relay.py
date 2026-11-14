# Regra de seguranca: bloqueia os dominios que o iPhone usa pra ativar o
# iCloud Private Relay. Sem eles, o Private Relay nao ativa e o trafego do
# Safari volta a passar pela nossa interceptacao normal (metodo oficial da
# Apple pra redes que nao suportam Private Relay -- ver mask.icloud.com /
# mask-h2.icloud.com). E uma migration de dados (nao so de schema) de
# proposito: assim ela roda sozinha em qualquer banco novo (VPS nova, reset,
# restore de backup) via "manage.py migrate", sem depender de rodar um
# script manual de novo.
from django.db import migrations

PRIVATE_RELAY_DOMAINS = [
    "mask.icloud.com",
    "mask-h2.icloud.com",
    "mask.apple-dns.net",
    "mask-h2.apple-dns.net",
]


def block_private_relay_domains(apps, schema_editor):
    GlobalSiteRule = apps.get_model("core", "GlobalSiteRule")
    ChildDevice = apps.get_model("core", "ChildDevice")
    SiteRule = apps.get_model("core", "SiteRule")

    device_ids = list(ChildDevice.objects.values_list("id", flat=True))

    for domain in PRIVATE_RELAY_DOMAINS:
        global_rule, _ = GlobalSiteRule.objects.get_or_create(
            domain=domain,
            path="",
            defaults={
                "rule_type": "block",
                "redirect_to": "",
                "redirect_to_path": "",
                "is_active": True,
            },
        )

        existing_device_ids = set(
            SiteRule.objects.filter(domain=domain, path="").values_list("device_id", flat=True)
        )
        SiteRule.objects.bulk_create(
            [
                SiteRule(
                    device_id=device_id,
                    domain=domain,
                    path="",
                    rule_type=global_rule.rule_type,
                    redirect_to=global_rule.redirect_to,
                    redirect_to_path=global_rule.redirect_to_path,
                    is_active=global_rule.is_active,
                )
                for device_id in device_ids
                if device_id not in existing_device_ids
            ]
        )


def noop_reverse(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0010_contact"),
    ]

    operations = [
        migrations.RunPython(block_private_relay_domains, noop_reverse),
    ]
