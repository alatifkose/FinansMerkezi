import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from database.db import Database, get_db
from database.schema import run_migrations, _financial_products_fk_target
from models.financial_product import FinancialProduct
from services.finance_service import FinanceService

# Force fresh migration run
db = Database()
conn = db.connect()
for sql in __import__("database.schema", fromlist=["CREATE_TABLES"]).CREATE_TABLES:
    conn.execute(sql)
run_migrations(conn)
conn.commit()

print("FK target after migration:", _financial_products_fk_target(conn))

svc = FinanceService(db)
accounts = svc.get_all_bank_accounts()
print("accounts:", [(a.id, a.bank_name) for a in accounts])
if accounts:
    p = FinancialProduct(
        product_type="KMH",
        product_name="Test KMH FK Fix",
        linked_account_id=accounts[-1].id,
        limit_amount=5000,
        used_amount=100,
        statement_day=10,
        due_day=20,
    )
    pid = svc.create_financial_product(p)
    print("KMH insert OK, id=", pid)
    svc.delete_financial_product(pid)
    print("cleanup OK")
