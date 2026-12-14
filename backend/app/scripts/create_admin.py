"""Create or promote an admin:  python -m app.scripts.create_admin --email you@example.com --name "Your Name" """
import argparse
import getpass
import uuid

from app.container import container
from app.core.passwords import hash_password, validate_password_strength
from app.metadata.models import utc_now_iso


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--email", required=True)
    ap.add_argument("--name", default="Administrator")
    a = ap.parse_args()
    email = a.email.strip().lower()
    users = container.db.users
    existing = users.get_by_email(email)
    if existing:
        users.update(existing["id"], tier=4, is_active=1)
        print(f"Promoted existing account {email} to admin (tier 4).")
        return
    pw = getpass.getpass("Password (10+ chars, letter and number): ")
    validate_password_strength(pw)
    if pw != getpass.getpass("Repeat password: "):
        raise SystemExit("Passwords do not match")
    users.create({"id": uuid.uuid4().hex, "email": email, "full_name": a.name, "password_hash": hash_password(pw),
                  "tier": 4, "is_active": 1, "created_at": utc_now_iso()})
    print(f"Created admin {email}.")


if __name__ == "__main__":
    main()
