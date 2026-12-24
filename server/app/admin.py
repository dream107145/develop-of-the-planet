"""Maintenance commands: python -m app.admin create-planet --name "Nova Terra" --seed 1"""

import argparse
import asyncio

import asyncpg

from app.domain.errors import RuleError
from app.services import accounts, moderation, reviews, second_step
from app.services.planet_time import set_speed
from app.services.planets import add_computers, create_planet, update_rules, want_computers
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
    more = commands.add_parser(
        "add-computers", help="give every planet enough computer-run countries to trade with"
    )
    more.add_argument("--planet", help="only this planet, by name")
    more.add_argument("--total", type=int, help="with --planet: its computer-run countries, at most half")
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
    invite = commands.add_parser("invite", help="new invitation codes; each makes one account")
    invite.add_argument("--count", type=int, default=1, choices=range(1, 101), metavar="1..100")
    invite.add_argument("--note", default="", help="for your own list, for example for whom it is")
    commands.add_parser("invitations", help="which invitations are used")
    commands.add_parser("withdraw-invitation").add_argument("number", type=int)
    for name, text in (
        ("make-admin", "give an account the administrator role and its second sign-in step"),
        ("remove-admin", "take the administrator role away"),
        ("recovery-code", "a code for a new password, for a player you know who cannot get the email"),
    ):
        commands.add_parser(name, help=text).add_argument("email")
    seen = commands.add_parser("reports", help="reported names and appeals that wait for your decision")
    seen.add_argument("--all", action="store_true", help="also show everything decided so far")
    judge = commands.add_parser("report", help="decide a report; the player reads your reason and can appeal")
    judge.add_argument("number", type=int)
    judge.add_argument("decision", choices=("rename", "suspend", "dismiss"))
    judge.add_argument("--reason", required=True)
    judge.add_argument("--to", help="the new name; without it a neutral one")
    judge.add_argument("--days", type=int, choices=range(1, 366), metavar="1..365", help="else until undone")
    judge = commands.add_parser("appeal", help="answer an appeal; accepting undoes the decision")
    judge.add_argument("decision", type=int, help="number of the decision")
    judge.add_argument("answer", choices=("accept", "refuse"))
    judge.add_argument("--reason", required=True)
    back = commands.add_parser("undo", help="undo a decision")
    back.add_argument("decision", type=int)
    back.add_argument("--reason", required=True)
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
        elif args.command == "reports":
            found = moderation.in_words(await moderation.waiting(conn, args.all))
            print("\n".join(found) or "Nothing waits for a decision.")
        elif args.command == "report":
            done = await moderation.decide(conn, args.number, args.decision, args.reason, args.to, args.days)
            print(f"Saved as decision {done}. To take it back: undo {done} --reason ...")
        elif args.command == "appeal":
            await moderation.answer(conn, args.decision, args.answer == "accept", args.reason)
            print("Saved. The player can read your answer.")
        elif args.command == "undo":
            await moderation.undo(conn, args.decision, args.reason)
            print("Undone. The first decision stays in the list, together with this one.")
        elif args.command == "invite":
            print("\n".join(await accounts.invite(conn, args.count, args.note)))
            print("Write these codes down now. They cannot be shown again.")
        elif args.command == "invitations":
            print("\n".join(await accounts.invitations(conn)) or "There are no invitations yet.")
        elif args.command == "withdraw-invitation":
            await accounts.withdraw_invitation(conn, args.number)
            print("Withdrawn. This code no longer works.")
        elif args.command == "make-admin":
            secret = await accounts.make_admin(conn, args.email)
            print("Add this key to an authenticator app now. It cannot be shown again.")
            print(secret)
            print(second_step.address(secret, args.email))
        elif args.command == "remove-admin":
            await accounts.remove_admin(conn, args.email)
            print("Done. All sessions of this account have ended.")
        elif args.command == "recovery-code":
            print(await accounts.recovery_code(conn, args.email))
            print("It works for one hour, with the button 'Forgot your password?' in the game.")
        elif args.command == "add-computers":
            if args.total is not None:
                if not args.planet:
                    parser.error("--total needs --planet")
                await want_computers(conn, args.planet, args.total)
            for row in await conn.fetch(
                """SELECT id, name FROM planets WHERE practice_user IS NULL AND name = coalesce($1, name)
                   ORDER BY started_at""",
                args.planet,
            ):
                if count := await add_computers(conn, row["id"]):
                    print(f"{row['name']}: {count} computer-run countries joined")
        else:
            planet_id = await create_planet(
                conn, args.name, args.seed, args.slots, computers=args.computers, speed=args.speed
            )
            await add_computers(conn, planet_id)
            print("created planet", planet_id)
    except RuleError as error:
        raise SystemExit(error.detail or error.code) from None
    finally:
        await conn.close()


if __name__ == "__main__":
    asyncio.run(main())
