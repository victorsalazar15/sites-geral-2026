"""Popula o banco padrao (config.DB_PATH) com regras de exemplo para teste manual."""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from db import database as db


async def main():
    await db.init_db()
    await db.add_rule("bet365.com", action="block")
    cat_id = await db.add_category("adultos")
    await db.add_domain_to_category(cat_id, "xvideos.com")
    await db.add_rule(
        "pornhub.com", action="redirect", path="/brasileiras",
        redirect_target="https://www.khanacademy.org",
    )
    print("Seed aplicado em", db.config.DB_PATH if hasattr(db, "config") else "config.DB_PATH")
    for r in await db.list_rules():
        print(r)


if __name__ == "__main__":
    asyncio.run(main())
