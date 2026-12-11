import argparse
from getpass import getpass

from sqlalchemy import select

from app.core.security import hash_password
from app.db.models import User
from app.db.session import SessionLocal


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--if-missing",
        action="store_true",
        help="Do not prompt if an administrator account already exists",
    )
    args = parser.parse_args()
    if args.if_missing:
        with SessionLocal() as db:
            if db.scalar(select(User.id).where(User.role == "admin")):
                print("Administrator already exists; leaving accounts unchanged.")
                return

    username = input("Initial administrator username: ").strip().lower()
    full_name = input("Administrator full name: ").strip()
    password = getpass("Password (minimum 12 characters): ")
    confirmation = getpass("Confirm password: ")
    if len(password) < 12 or password != confirmation:
        raise SystemExit("Password must be at least 12 characters and both entries must match.")
    with SessionLocal() as db:
        if db.scalar(select(User.id).where(User.username == username)):
            raise SystemExit("That username already exists.")
        db.add(
            User(
                username=username,
                full_name=full_name,
                role="admin",
                password_hash=hash_password(password),
            )
        )
        db.commit()
    print("Administrator created. Store the password securely.")


if __name__ == "__main__":
    main()
