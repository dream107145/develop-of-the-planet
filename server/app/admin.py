"""Maintenance commands: python -m app.admin create-planet --name "Nova Terra" --seed 1"""

import argparse
import asyncio

import asyncpg

from app.services import reviews
from app.services.planet_time import set_speed
from app.services.planets import add_computers, create_planet, update_rules
from app.settings import load_settings


async def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    create = commands.add_parser("create-planet")
    create.add_argument("--name", required=True)
    create.add_argument("--seed", type=int, required=True)
    create.add_argument("--slots", type=int, default=48)
    create.add_argument(
        "--computers",
        type=int,
        help="computer-run countries, at most half (default: what trade needs)",
    )
    create.add_argument("--speed", type=int, default=1, choices=range(1, 241), metavar="1..240")
    commands.add_parser("update-rules", help="move every planet to the rules of this version")
    commands.add_parser("add-computers", help="give every planet enough computer-run countries to trade with")
    speed = commands.add_parser(
        "set-speed", help="planet hours per real hour, from now on; missed hours are skipped"
    )
    speed.add_argument("times", type=int, choices=range(1, 241), metavar="1..240")
    show = commands.add_parser("reviews", help="unusual trade between players that waits for your decision")
    show.add_argument("--all", action="store_true", help="also show decided cases")
    judge = commands.add_parser(
        "review", help="decide a case; its contracts count for the score again if fine"
    )
    judge.add_argument("case", help="as printed by the reviews command")
    judge.add_argument("decision", choices=("fine", "unfair"))
    args = parser.parse_args()
    conn = await asyncpg.connect(load_settings().database_url, timeout=10)
    try:
        if args.command == "update-rules":
            for name, old, new in await update_rules(conn):
                print(f"{name}: rules {old} -> {new}")
        elif args.command == "set-speed":
            for name in await set_speed(conn, args.times):
                print(f"{name}: {args.times} planet hours in a real hour")
        elif args.command == "reviews":
            print("\n".join(await reviews.listing(conn, args.all)) or "Nothing waits for a decision.")
        elif args.command == "review":
            await reviews.decide(conn, args.case, args.decision == "fine")
            print("Saved. Both players get a message.")
        elif args.command == "add-computers":
            for row in await conn.fetch(
                "SELECT id, name FROM planets WHERE practice_user IS NULL ORDER BY started_at"
            ):
                if count := await add_computers(conn, row["id"]):
                    print(f"{row['name']}: {count} computer-run countries joined")
        else:
            planet_id = await create_planet(
                conn, args.name, args.seed, args.slots, computers=args.computers, speed=args.speed
            )
            await add_computers(conn, planet_id)
            print("created planet", planet_id)
    finally:
        await conn.close()


if __name__ == "__main__":
    asyncio.run(main())
