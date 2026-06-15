import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from database.db import get_db
from services.installment_overdraft_service import InstallmentOverdraftService

db = get_db()
rows = db.fetchall(
    "SELECT id, product_type, product_name, bank_name, linked_account_id, "
    "is_active, limit_amount FROM financial_products WHERE product_type='KMH'"
)
print("KMH products:")
for r in rows:
    print(dict(r))

accounts = db.fetchall("SELECT id, bank_name, account_name FROM bank_accounts")
print("Bank accounts:")
for a in accounts:
    print(dict(a))

svc = InstallmentOverdraftService(db)
for a in accounts:
    if "AKBANK" in a["bank_name"]:
        kmhs = svc.get_kmh_products_for_bank(a["id"])
        print(f"KMH for account {a['id']} ({a['bank_name']}):", [(k.id, k.product_name, k.linked_account_id) for k in kmhs])
