"""Ponto de entrada unico: sobe o servidor DNS + proxy HTTP + proxy TLS juntos,
compartilhando o mesmo RuleStore em memoria (um so ciclo de recarga de regras).

Comportamento depende do ambiente de execucao:

  - **Rodando como root numa VPS com systemd** (producao): chama o
    `scripts.bootstrap_services.ensure_services()` que instala/habilita/inicia
    os 3 systemd units (doh-confiaro, redirect-http, redirect-tls) de forma
    idempotente, e termina. Os servicos cuidam do resto, sobrevivem a reboot,
    e nao ha risco de rodar dois processos competindo pelas mesmas portas.

  - **Rodando em desenvolvimento** (nao-root, ou sem systemd): o bootstrap loga
    "pulado" e o processo roda DNS + HTTP + TLS inline no mesmo asyncio event
    loop, como sempre fez. Util pra testes locais no Windows/Mac/Linux dev.

Uso:
    python main.py
"""
import asyncio
import logging
import os
import sys

import config
from db import database as db
from dns_engine.resolver import rule_store
from dns_engine.server import run_dns_server
from proxy.http_redirect import run_http_proxy
from proxy.tls_proxy import run_tls_proxy
from scripts.bootstrap_services import ensure_services

logger = logging.getLogger("main")


def _running_as_root_with_systemd() -> bool:
    """True quando pode instalar systemd units (ambiente de producao)."""
    if not hasattr(os, "geteuid"):
        return False  # Windows/Mac dev: sem geteuid
    if os.geteuid() != 0:
        return False  # root-check e necessario
    return os.path.isdir("/etc/systemd/system")


async def _rules_reload_loop():
    while True:
        try:
            await rule_store.reload()
        except Exception:
            logger.exception("falha ao recarregar regras")
        await asyncio.sleep(config.RULES_RELOAD_INTERVAL)


async def main():
    await db.init_db()
    await rule_store.reload()
    asyncio.create_task(_rules_reload_loop())

    logger.info("Iniciando DNS (%s:%d), HTTP proxy (%s:%d) e TLS proxy (%s:%d)...",
                config.DNS_BIND_HOST, config.DNS_BIND_PORT,
                config.HTTP_PROXY_HOST, config.HTTP_PROXY_PORT,
                config.TLS_PROXY_HOST, config.TLS_PROXY_PORT)

    await asyncio.gather(
        run_dns_server(manage_rule_reload=False),
        run_http_proxy(manage_rule_reload=False),
        run_tls_proxy(manage_rule_reload=False),
    )


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    if _running_as_root_with_systemd():
        # Producao: so garante os systemd units e sai. Nao roda inline pra
        # nao competir por portas com os services que acabou de garantir.
        ensure_services()
        logger.info("bootstrap concluido - os systemd units cuidam do resto")
        sys.exit(0)
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
