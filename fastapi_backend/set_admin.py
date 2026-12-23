"""
Make an existing account an admin, or take that away. Admin is only ever granted here, by someone
who can reach the database; nothing about an account's email address grants it.

    python set_admin.py person@example.com
    python set_admin.py person@example.com --remove
"""
import argparse
import asyncio
import sys

from app.db import get_database


async def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("email")
    parser.add_argument("--remove", action="store_true")
    args = parser.parse_args()
    role = "user" if args.remove else "admin"
    result = await get_database()["users"].update_one({"email": args.email}, {"$set": {"role": role}})
    if not result.matched_count:
        print("No account with that email.")
        return 1
    print(f"Role is now: {role}")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
