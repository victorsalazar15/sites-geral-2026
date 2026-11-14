"""Exporta as tabelas que o proxy DNS/DoH (proxy_dns_iphone) precisa pra
um arquivo SQLite local. Substitui o script antigo de sync via SSH, que
apontava pra VPS1 (101.99.84.230) que ficou morta em nov/2026.

O backend Django agora roda na MESMA VPS2 que o proxy, entao nao precisa
de SSH -- so le direto do MySQL via ORM e escreve num SQLite que o proxy
consome em modo somente-leitura.

Rodado em loop pelo sync-django-db.service (ver scripts/sync_django_db.sh
no repo controle-parental-app-IOS).
"""
from __future__ import annotations

import os
import sqlite3
import tempfile

from django.core.management.base import BaseCommand

from core.models import ChildDevice, GlobalSiteRule, SiteRule


SCHEMA = """
CREATE TABLE core_childdevice (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    device_identifier TEXT NOT NULL,
    last_seen TEXT
);

CREATE TABLE core_siterule (
    id INTEGER PRIMARY KEY,
    device_id INTEGER NOT NULL,
    domain TEXT NOT NULL,
    path TEXT,
    rule_type TEXT NOT NULL,
    redirect_to TEXT,
    redirect_to_path TEXT,
    is_active INTEGER NOT NULL,
    capture_body INTEGER NOT NULL DEFAULT 0,
    replace_response_find TEXT,
    replace_response_with TEXT,
    mock_response_enabled INTEGER NOT NULL DEFAULT 0,
    mock_response_status INTEGER,
    mock_response_headers TEXT,
    mock_response_body TEXT,
    FOREIGN KEY (device_id) REFERENCES core_childdevice(id) ON DELETE CASCADE
);

CREATE TABLE core_globalsiterule (
    id INTEGER PRIMARY KEY,
    domain TEXT NOT NULL,
    path TEXT,
    rule_type TEXT NOT NULL,
    redirect_to TEXT,
    redirect_to_path TEXT,
    is_active INTEGER NOT NULL,
    capture_body INTEGER NOT NULL DEFAULT 0,
    replace_response_find TEXT,
    replace_response_with TEXT,
    mock_response_enabled INTEGER NOT NULL DEFAULT 0,
    mock_response_status INTEGER,
    mock_response_headers TEXT,
    mock_response_body TEXT
);

CREATE INDEX idx_childdevice_token ON core_childdevice(device_identifier);
CREATE INDEX idx_siterule_device ON core_siterule(device_id);
"""


class Command(BaseCommand):
    help = "Exporta ChildDevice/SiteRule/GlobalSiteRule pro SQLite do proxy DNS."

    def add_arguments(self, parser):
        parser.add_argument(
            "--output", "-o",
            default="/www/proxy_dns_iphone/data/synced_django.db",
            help="Caminho do SQLite destino (default: %(default)s).",
        )

    def handle(self, *args, output, **opts):
        dest = os.path.abspath(output)
        dest_dir = os.path.dirname(dest)
        os.makedirs(dest_dir, exist_ok=True)

        # Escreve num tempfile na MESMA pasta pra o rename final ser atomico
        # (rename across-filesystem nao e atomico, within e).
        fd, tmp_path = tempfile.mkstemp(dir=dest_dir, prefix=".synced_django.", suffix=".db.tmp")
        os.close(fd)

        try:
            conn = sqlite3.connect(tmp_path)
            conn.executescript(SCHEMA)

            # ChildDevice -- so o que o proxy precisa pra validar token e associar nome.
            devices = ChildDevice.objects.values_list(
                "id", "name", "device_identifier", "last_seen"
            )
            conn.executemany(
                "INSERT INTO core_childdevice (id, name, device_identifier, last_seen) VALUES (?, ?, ?, ?)",
                [(i, n, t, ls.isoformat() if ls else None) for (i, n, t, ls) in devices],
            )

            site_rules = SiteRule.objects.filter(is_active=True).values_list(
                "id", "device_id", "domain", "path", "rule_type", "redirect_to",
                "redirect_to_path", "is_active", "capture_body",
                "replace_response_find", "replace_response_with",
                "mock_response_enabled", "mock_response_status",
                "mock_response_headers", "mock_response_body",
            )
            conn.executemany(
                """INSERT INTO core_siterule (
                    id, device_id, domain, path, rule_type, redirect_to,
                    redirect_to_path, is_active, capture_body,
                    replace_response_find, replace_response_with,
                    mock_response_enabled, mock_response_status,
                    mock_response_headers, mock_response_body
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                list(site_rules),
            )

            global_rules = GlobalSiteRule.objects.filter(is_active=True).values_list(
                "id", "domain", "path", "rule_type", "redirect_to",
                "redirect_to_path", "is_active", "capture_body",
                "replace_response_find", "replace_response_with",
                "mock_response_enabled", "mock_response_status",
                "mock_response_headers", "mock_response_body",
            )
            conn.executemany(
                """INSERT INTO core_globalsiterule (
                    id, domain, path, rule_type, redirect_to, redirect_to_path,
                    is_active, capture_body,
                    replace_response_find, replace_response_with,
                    mock_response_enabled, mock_response_status,
                    mock_response_headers, mock_response_body
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                list(global_rules),
            )

            conn.commit()
            conn.close()

            # Garantir que outros users consigam ler (proxy roda como root ou
            # outro usuario dependendo da config)
            os.chmod(tmp_path, 0o644)
            # Rename atomico -- substitui o anterior sem janela de leitura inconsistente
            os.replace(tmp_path, dest)

            self.stdout.write(self.style.SUCCESS(
                f"Exportado pra {dest}: "
                f"{ChildDevice.objects.count()} devices, "
                f"{SiteRule.objects.filter(is_active=True).count()} site rules, "
                f"{GlobalSiteRule.objects.filter(is_active=True).count()} global rules"
            ))
        except Exception:
            # Limpa o tmp se qualquer coisa deu errado antes do replace
            try:
                os.unlink(tmp_path)
            except FileNotFoundError:
                pass
            raise
