"""One-time local provisioning for an empty installation. Never exposed over HTTP."""
import argparse

from company_api import CompanyCreate, init_companies, new_company
from database import get_db, init_db


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("clerk_user_id", help="Verified user_… ID from your Clerk dashboard")
    parser.add_argument("company")
    args = parser.parse_args()
    if not args.clerk_user_id.startswith("user_") or not args.clerk_user_id[5:].isalnum():
        parser.error("Expected a Clerk user ID")
    init_db()
    init_companies()
    with get_db() as db:
        if db.execute("SELECT 1 FROM csr_companies LIMIT 1").fetchone():
            parser.error("This installation already has a company. Sign in as its existing owner.")
    new_company(CompanyCreate(name=args.company), {"user_id": args.clerk_user_id})
    print("Owner created. Sign in and connect customers when policies are ready.")


if __name__ == "__main__":
    main()
