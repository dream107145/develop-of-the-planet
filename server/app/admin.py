"""Maintenance commands: python -m app.admin create-planet --name "Nova Terra" --seed 1"""

import argparse
import asyncio

import asyncpg

from app.services.planets import add_computers, create_planet, update_rules
from app.settings import load_settings


async def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    create = commands.add_parser("create-planet")
    create.add_argument("--name", required=True)
    create.add_argument("--seed", type=int, required=True)
    create.add_argument("--slots", type=int, default=48)
    commands.add_parser("update-rules", help="move every planet to the rules of this version")
    commands.add_parser("add-computers", help="give every planet enough computer-run countries to trade with")
    args = parser.parse_args()
    conn = await asyncpg.connect(load_settings().database_url, timeout=10)
    try:
        if args.command == "update-rules":
            for name, old, new in await update_rules(conn):
                print(f"{name}: rules {old} -> {new}")
        elif args.command == "add-computers":
            for row in await conn.fetch("SELECT id, name FROM planets ORDER BY started_at"):
                if count := await add_computers(conn, row["id"]):
                    print(f"{row['name']}: {count} computer-run countries joined")
        else:
            planet_id = await create_planet(conn, args.name, args.seed, args.slots)
            await add_computers(conn, planet_id)
            print("created planet", planet_id)
    finally:
        await conn.close()


if __name__ == "__main__":
    asyncio.run(main())
