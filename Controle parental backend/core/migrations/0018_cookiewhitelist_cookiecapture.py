# Generated manually on 2026-10-29

from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0017_remove_panelviewer_allowed_owners_and_more'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name='CookieWhitelist',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('domain', models.CharField(max_length=253, verbose_name='Domínio onde cookies podem ser capturados (ex: reclameaqui.com.br)')),
                ('note', models.CharField(blank=True, max_length=200, verbose_name='Observação (opcional, pra lembrar por que foi incluído)')),
                ('is_active', models.BooleanField(default=True, verbose_name='Ativa')),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('owner', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='cookie_whitelist_entries', to=settings.AUTH_USER_MODEL)),
            ],
            options={
                'verbose_name': 'Domínio liberado para captura de cookies',
                'verbose_name_plural': 'Domínios liberados para captura de cookies',
                'ordering': ['domain'],
                'unique_together': {('owner', 'domain')},
            },
        ),
        migrations.CreateModel(
            name='CookieCapture',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('domain', models.CharField(max_length=253, verbose_name='Domínio')),
                ('browser', models.CharField(
                    max_length=20,
                    choices=[
                        ('chrome', 'Chrome'),
                        ('edge', 'Edge'),
                        ('firefox', 'Firefox'),
                        ('outro', 'Outro'),
                    ],
                    default='outro',
                    verbose_name='Navegador de origem',
                )),
                ('cookie_value', models.TextField(verbose_name='Cookie header completo (name=value; ...)')),
                ('captured_at', models.DateTimeField(auto_now=True)),
                ('first_seen_at', models.DateTimeField(auto_now_add=True)),
                ('device', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='cookie_captures', to='core.childdevice')),
            ],
            options={
                'verbose_name': 'Cookie capturado',
                'verbose_name_plural': 'Cookies capturados',
                'ordering': ['-captured_at'],
                'unique_together': {('device', 'domain', 'browser')},
            },
        ),
    ]
