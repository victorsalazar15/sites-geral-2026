"""CLI de administracao -- substituto temporario do painel web (Fase 6) para
cadastrar dispositivos, regras e categorias, e consultar logs, enquanto a
API/painel nao existem.

Exemplos:
    python -m cli.manage device add "iPhone da Julia" --owner "pai"
    python -m cli.manage device list

    python -m cli.manage rule add bet365.com --action block
    python -m cli.manage rule add pornhub.com --action redirect --path /brasileiras \
        --redirect-target https://www.khanacademy.org
    python -m cli.manage rule add youtube.com --action allow --device-id 1
    python -m cli.manage rule list
    python -m cli.manage rule delete 3

    python -m cli.manage category add adultos
    python -m cli.manage category add-domain 1 xvideos.com
    python -m cli.manage category toggle 1 --disable

    python -m cli.manage logs --domain pornhub --limit 20
"""
import argparse
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from db import database as db


def _print_table(rows: list[dict]):
    if not rows:
        print("(nenhum registro)")
        return
    cols = list(rows[0].keys())
    widths = {c: max(len(c), max(len(str(r.get(c, ""))) for r in rows)) for c in cols}
    header = "  ".join(c.ljust(widths[c]) for c in cols)
    print(header)
    print("-" * len(header))
    for r in rows:
        print("  ".join(str(r.get(c, "")).ljust(widths[c]) for c in cols))


async def cmd_device_add(args):
    dev = await db.add_device(args.name, owner=args.owner)
    print("Dispositivo criado:")
    _print_table([dev])
    print(f"\nToken (usar na URL DoH do perfil): {dev['token']}")


async def cmd_device_list(args):
    _print_table(await db.list_devices())


async def cmd_device_deactivate(args):
    await db.set_device_active(args.id, active=False)
    print(f"Dispositivo {args.id} desativado.")


async def cmd_device_activate(args):
    await db.set_device_active(args.id, active=True)
    print(f"Dispositivo {args.id} ativado.")


async def cmd_rule_add(args):
    rule_id = await db.add_rule(
        domain=args.domain,
        action=args.action,
        device_id=args.device_id,
        path=args.path,
        redirect_target=args.redirect_target,
        category_id=args.category_id,
        notes=args.notes,
    )
    print(f"Regra criada (id={rule_id}).")


async def cmd_rule_list(args):
    _print_table(await db.list_rules())


async def cmd_rule_delete(args):
    await db.delete_rule(args.id)
    print(f"Regra {args.id} removida.")


async def cmd_rule_enable(args):
    await db.set_rule_enabled(args.id, enabled=True)
    print(f"Regra {args.id} habilitada.")


async def cmd_rule_disable(args):
    await db.set_rule_enabled(args.id, enabled=False)
    print(f"Regra {args.id} desabilitada.")


async def cmd_category_add(args):
    cat_id = await db.add_category(args.name)
    print(f"Categoria '{args.name}' (id={cat_id}).")


async def cmd_category_add_domain(args):
    await db.add_domain_to_category(args.category_id, args.domain)
    print(f"Dominio '{args.domain}' adicionado a categoria {args.category_id}.")


async def cmd_category_list(args):
    _print_table(await db.list_categories())


async def cmd_category_toggle(args):
    await db.toggle_category(args.id, enabled=not args.disable)
    estado = "desabilitada" if args.disable else "habilitada"
    print(f"Categoria {args.id} {estado}.")


async def cmd_logs(args):
    rows = await db.query_logs(device_id=args.device, domain_like=args.domain, limit=args.limit)
    _print_table(rows)


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="manage", description="Administracao do controle parental via DNS")
    sub = p.add_subparsers(dest="group", required=True)

    dev = sub.add_parser("device", help="gerenciar dispositivos")
    dev_sub = dev.add_subparsers(dest="action", required=True)

    a = dev_sub.add_parser("add", help="cadastrar novo dispositivo")
    a.add_argument("name")
    a.add_argument("--owner", default=None)
    a.set_defaults(func=cmd_device_add)

    a = dev_sub.add_parser("list", help="listar dispositivos")
    a.set_defaults(func=cmd_device_list)

    a = dev_sub.add_parser("deactivate", help="desativar dispositivo")
    a.add_argument("id", type=int)
    a.set_defaults(func=cmd_device_deactivate)

    a = dev_sub.add_parser("activate", help="reativar dispositivo")
    a.add_argument("id", type=int)
    a.set_defaults(func=cmd_device_activate)

    rule = sub.add_parser("rule", help="gerenciar regras")
    rule_sub = rule.add_subparsers(dest="action", required=True)

    a = rule_sub.add_parser("add", help="criar regra (dominio inteiro ou URL especifica)")
    a.add_argument("domain", help="dominio alvo, ex: pornhub.com")
    a.add_argument("--action", required=True, choices=["block", "redirect", "allow"])
    a.add_argument("--path", default=None, help="prefixo de URL, ex: /brasileiras (omitir = dominio inteiro)")
    a.add_argument("--redirect-target", default=None, help="URL de destino (obrigatorio se --action redirect)")
    a.add_argument("--device-id", type=int, default=None, help="restringe a um dispositivo (omitir = regra global)")
    a.add_argument("--category-id", type=int, default=None)
    a.add_argument("--notes", default=None)
    a.set_defaults(func=cmd_rule_add)

    a = rule_sub.add_parser("list", help="listar regras")
    a.set_defaults(func=cmd_rule_list)

    a = rule_sub.add_parser("delete", help="remover regra")
    a.add_argument("id", type=int)
    a.set_defaults(func=cmd_rule_delete)

    a = rule_sub.add_parser("enable", help="habilitar regra")
    a.add_argument("id", type=int)
    a.set_defaults(func=cmd_rule_enable)

    a = rule_sub.add_parser("disable", help="desabilitar regra sem apagar")
    a.add_argument("id", type=int)
    a.set_defaults(func=cmd_rule_disable)

    cat = sub.add_parser("category", help="gerenciar categorias")
    cat_sub = cat.add_subparsers(dest="action", required=True)

    a = cat_sub.add_parser("add", help="criar categoria")
    a.add_argument("name")
    a.set_defaults(func=cmd_category_add)

    a = cat_sub.add_parser("add-domain", help="adicionar dominio a categoria")
    a.add_argument("category_id", type=int)
    a.add_argument("domain")
    a.set_defaults(func=cmd_category_add_domain)

    a = cat_sub.add_parser("list", help="listar categorias")
    a.set_defaults(func=cmd_category_list)

    a = cat_sub.add_parser("toggle", help="ligar/desligar categoria inteira")
    a.add_argument("id", type=int)
    a.add_argument("--disable", action="store_true", help="desabilita (padrao: habilita)")
    a.set_defaults(func=cmd_category_toggle)

    a = sub.add_parser("logs", help="consultar historico de consultas")
    a.add_argument("--device", type=int, default=None)
    a.add_argument("--domain", default=None, help="filtro parcial de dominio")
    a.add_argument("--limit", type=int, default=50)
    a.set_defaults(func=cmd_logs)

    return p


async def _main():
    await db.init_db()
    parser = build_parser()
    args = parser.parse_args()
    await args.func(args)


if __name__ == "__main__":
    asyncio.run(_main())
