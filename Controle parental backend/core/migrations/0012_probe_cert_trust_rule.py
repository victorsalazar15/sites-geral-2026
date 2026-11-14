# Regra de infraestrutura: "probe.controle.confiaro.com" -> redireciona pro
# dominio publico normal. E o dominio que a checagem de confianca de
# certificado usa (painel /iphone/ e pagina de instalacao publica): o
# navegador do celular tenta um subdominio aleatorio sob probe.*, e so
# recebe resposta valida se o certificado proprio (CA) estiver confiavel --
# e assim o sistema sabe mostrar "certificado confiavel" antes do usuario
# seguir pra assinatura. E requisito do sistema em si (nao e regra de
# conteudo de uma familia especifica), por isso vira migration de dados:
# roda sozinha em qualquer banco novo (VPS nova, reset, restore de backup)
# via "manage.py migrate", sem depender de rodar um script manual de novo.
import os

from django.db import migrations

# Mesmo dominio publico usado em DJANGO_CSRF_TRUSTED_ORIGINS (settings.py) --
# se um dia mudar de dominio/VPS, so definir essa env var junto.
PUBLIC_DOMAIN = os.environ.get("DJANGO_PUBLIC_DOMAIN", "controle.confiaro.com")
PROBE_DOMAIN = f"probe.{PUBLIC_DOMAIN}"


def create_probe_rule(apps, schema_editor):
    GlobalSiteRule = apps.get_model("core", "GlobalSiteRule")
    ChildDevice = apps.get_model("core", "ChildDevice")
    SiteRule = apps.get_model("core", "SiteRule")

    global_rule, _ = GlobalSiteRule.objects.get_or_create(
        domain=PROBE_DOMAIN,
        path="",
        defaults={
            "rule_type": "redirect",
            "redirect_to": PUBLIC_DOMAIN,
            "redirect_to_path": "",
            "is_active": True,
        },
    )

    existing_device_ids = set(
        SiteRule.objects.filter(domain=PROBE_DOMAIN, path="").values_list("device_id", flat=True)
    )
    SiteRule.objects.bulk_create(
        [
            SiteRule(
                device_id=device_id,
                domain=PROBE_DOMAIN,
                path="",
                rule_type=global_rule.rule_type,
                redirect_to=global_rule.redirect_to,
                redirect_to_path=global_rule.redirect_to_path,
                is_active=global_rule.is_active,
            )
            for device_id in ChildDevice.objects.values_list("id", flat=True)
            if device_id not in existing_device_ids
        ]
    )


def noop_reverse(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0011_block_icloud_private_relay"),
    ]

    operations = [
        migrations.RunPython(create_probe_rule, noop_reverse),
    ]
