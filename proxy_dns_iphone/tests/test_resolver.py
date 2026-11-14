"""Teste manual rapido do motor de decisao (nao e pytest, e um script direto).

Monta um SQLite temporario com o MESMO formato de tabelas que o backend
Django usa (core_childdevice / core_siterule), pra testar o resolver sem
precisar do backend real rodando do lado. A integracao com o banco real do
backend ja foi validada manualmente (ver conversa/commits) -- este script
cobre a logica de casamento de dominio/subdominio/path continuar correta.
"""
import asyncio
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config

TEST_DB = str(Path(__file__).resolve().parent / "django_test.db")

_SCHEMA = """
CREATE TABLE core_childdevice (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    device_identifier VARCHAR(200) NOT NULL,
    name VARCHAR(100) NOT NULL
);
CREATE TABLE core_siterule (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    device_id INTEGER NOT NULL,
    domain VARCHAR(253) NOT NULL,
    path VARCHAR(500) NOT NULL DEFAULT '',
    rule_type VARCHAR(10) NOT NULL,
    redirect_to VARCHAR(253) NOT NULL DEFAULT '',
    redirect_to_path VARCHAR(500) NOT NULL DEFAULT '',
    is_active BOOL NOT NULL DEFAULT 1
);
CREATE TABLE core_globalsiterule (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    domain VARCHAR(253) NOT NULL,
    path VARCHAR(500) NOT NULL DEFAULT '',
    rule_type VARCHAR(10) NOT NULL,
    redirect_to VARCHAR(253) NOT NULL DEFAULT '',
    redirect_to_path VARCHAR(500) NOT NULL DEFAULT '',
    is_active BOOL NOT NULL DEFAULT 1
);
"""


def build_fake_django_db():
    Path(TEST_DB).unlink(missing_ok=True)
    conn = sqlite3.connect(TEST_DB)
    conn.executescript(_SCHEMA)

    conn.execute(
        "INSERT INTO core_childdevice (id, device_identifier, name) VALUES (1, 'iphone-teste123', 'iPhone teste')"
    )
    conn.execute(
        "INSERT INTO core_childdevice (id, device_identifier, name) VALUES (2, 'ANDROID_ID_qualquer', 'Android (nao deve entrar)')"
    )

    rules = [
        # device_id, domain, path, rule_type, redirect_to, redirect_to_path, is_active
        (1, "bet365.com", "", "block", "", "", 1),
        (1, "pornhub.com", "/brasileiras", "redirect", "khanacademy.org", "", 1),
        (1, "xvideos.com", "", "block", "", "", 0),  # desativada -> nao deve valer
        (2, "bet365.com", "", "allow", "", "", 1),  # aparelho Android, deve ser ignorado
    ]
    conn.executemany(
        """INSERT INTO core_siterule
           (device_id, domain, path, rule_type, redirect_to, redirect_to_path, is_active)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        rules,
    )

    global_rules = [
        # domain, path, rule_type, redirect_to, redirect_to_path, is_active
        ("adultworks.com", "", "block", "", "", 1),
        ("desativado-global.com", "", "block", "", "", 0),  # desativada -> nao deve valer
    ]
    conn.executemany(
        """INSERT INTO core_globalsiterule
           (domain, path, rule_type, redirect_to, redirect_to_path, is_active)
           VALUES (?, ?, ?, ?, ?, ?)""",
        global_rules,
    )
    conn.commit()
    conn.close()


async def main():
    build_fake_django_db()
    config.DJANGO_DB_PATH = TEST_DB

    from dns_engine.resolver import rule_store

    await rule_store.reload()

    TOKEN = "iphone-teste123"

    checks = [
        ("bet365.com", TOKEN, "block (regra explicita)"),
        ("www.bet365.com", TOKEN, "block (subdominio deve herdar)"),
        ("pornhub.com", TOKEN, "inspect (tem regra por path)"),
        ("cdn.pornhub.com", TOKEN, "inspect (subdominio herda regra por path)"),
        ("google.com", TOKEN, "allow (sem regra)"),
        ("xvideos.com", TOKEN, "allow (regra desativada nao conta)"),
        ("google.com", None, "allow (sem token, sem regra global tambem)"),
        ("bet365.com", "iphone-naoexiste", "allow (token desconhecido = so global, sem regra de device)"),
        ("adultworks.com", None, "block (sem token, mas bate regra GLOBAL -- fallback IPv4)"),
        ("www.adultworks.com", None, "block (subdominio deve herdar regra global)"),
        ("desativado-global.com", None, "allow (regra global desativada nao conta)"),
    ]
    print("--- decide_dns ---")
    ok = True
    for domain, token, expected in checks:
        d = rule_store.decide_dns(domain, token)
        status = "OK" if expected.startswith(d.kind) else "FALHOU"
        if status == "FALHOU":
            ok = False
        print(f"{domain!r:22} token={token!s:20} -> {d.kind:10} [{status}] (esperado: {expected})")

    print("\n--- decide_full (com path) ---")
    full_checks = [
        ("pornhub.com", "/brasileiras", "redirect"),
        ("pornhub.com", "/brasileiras/pagina2", "redirect"),
        ("pornhub.com", "/outracoisa", "allow"),
    ]
    for domain, path, expected in full_checks:
        d = rule_store.decide_full(domain, path, TOKEN)
        status = "OK" if d.kind == expected else "FALHOU"
        if status == "FALHOU":
            ok = False
        target = d.redirect_target or ""
        print(f"{domain}{path!r:25} -> {d.kind:10} {target} [{status}]")

    Path(TEST_DB).unlink(missing_ok=True)
    print("\nRESULTADO:", "TUDO OK" if ok else "TEM FALHA ACIMA")


if __name__ == "__main__":
    asyncio.run(main())
