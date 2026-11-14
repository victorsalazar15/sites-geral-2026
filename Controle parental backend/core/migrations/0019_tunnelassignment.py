from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0018_cookiewhitelist_cookiecapture"),
    ]

    operations = [
        migrations.CreateModel(
            name="TunnelAssignment",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                ("port", models.IntegerField(unique=True, verbose_name="Porta no VPS")),
                (
                    "pubkey",
                    models.TextField(verbose_name="Chave publica do PC (ssh-ed25519 ...)"),
                ),
                (
                    "hostname",
                    models.CharField(
                        blank=True, max_length=128, verbose_name="Nome do computador"
                    ),
                ),
                (
                    "username",
                    models.CharField(
                        blank=True, max_length=64, verbose_name="Usuario local do Windows"
                    ),
                ),
                (
                    "last_connected",
                    models.DateTimeField(
                        blank=True, null=True, verbose_name="Ultimo heartbeat"
                    ),
                ),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                (
                    "device",
                    models.OneToOneField(
                        on_delete=models.deletion.CASCADE,
                        related_name="tunnel",
                        to="core.childdevice",
                    ),
                ),
            ],
            options={
                "verbose_name": "Tunel SSH reverso",
                "verbose_name_plural": "Tuneis SSH reversos",
            },
        ),
    ]
