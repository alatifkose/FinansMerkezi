"""Veritabanı tablo şemaları ve migration."""

CREATE_BANK_ACCOUNTS = """
    CREATE TABLE IF NOT EXISTS bank_accounts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        bank_name TEXT NOT NULL,
        account_type TEXT NOT NULL,
        account_name TEXT NOT NULL,
        currency TEXT NOT NULL DEFAULT 'TRY',
        cash_balance REAL NOT NULL DEFAULT 0,
        description TEXT,
        is_active INTEGER NOT NULL DEFAULT 1,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL
    )
"""

CREATE_FINANCIAL_PRODUCTS = """
    CREATE TABLE IF NOT EXISTS financial_products (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        product_type TEXT NOT NULL,
        bank_name TEXT NOT NULL,
        linked_account_id INTEGER,
        product_name TEXT NOT NULL,
        currency TEXT NOT NULL DEFAULT 'TRY',
        limit_amount REAL NOT NULL DEFAULT 0,
        used_amount REAL NOT NULL DEFAULT 0,
        debt_amount REAL NOT NULL DEFAULT 0,
        available_amount REAL NOT NULL DEFAULT 0,
        cash_advance_limit REAL NOT NULL DEFAULT 0,
        cash_advance_used REAL NOT NULL DEFAULT 0,
        interest_rate REAL NOT NULL DEFAULT 0,
        statement_day INTEGER,
        due_day INTEGER,
        installment_amount REAL NOT NULL DEFAULT 0,
        installment_day INTEGER,
        principal_amount REAL NOT NULL DEFAULT 0,
        remaining_debt REAL NOT NULL DEFAULT 0,
        credit_type TEXT,
        start_date TEXT,
        maturity_date TEXT,
        statement_date TEXT,
        due_date TEXT,
        installment_date TEXT,
        description TEXT,
        total_repayment_amount REAL NOT NULL DEFAULT 0,
        remaining_principal_amount REAL NOT NULL DEFAULT 0,
        remaining_repayment_amount REAL NOT NULL DEFAULT 0,
        installment_count INTEGER NOT NULL DEFAULT 0,
        paid_installment_count INTEGER NOT NULL DEFAULT 0,
        linked_kmh_product_id INTEGER,
        disbursement_date TEXT,
        monthly_interest_rate REAL NOT NULL DEFAULT 0,
        schedule_complete INTEGER NOT NULL DEFAULT 0,
        is_active INTEGER NOT NULL DEFAULT 1,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        FOREIGN KEY (linked_account_id) REFERENCES bank_accounts(id)
    )
"""

CREATE_PAYMENT_TEMPLATES = """
    CREATE TABLE IF NOT EXISTS payment_templates (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        template_name TEXT NOT NULL,
        institution TEXT NOT NULL,
        description TEXT,
        category TEXT NOT NULL,
        amount REAL NOT NULL,
        person TEXT,
        recurrence_type TEXT NOT NULL DEFAULT 'Aylık',
        payment_day INTEGER NOT NULL,
        start_date TEXT NOT NULL,
        end_date TEXT,
        related_financial_product_id INTEGER,
        note TEXT,
        is_active INTEGER NOT NULL DEFAULT 1,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        FOREIGN KEY (related_financial_product_id) REFERENCES financial_products(id)
    )
"""

CREATE_FINANCIAL_PRODUCT_INSTALLMENTS = """
    CREATE TABLE IF NOT EXISTS financial_product_installments (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        financial_product_id INTEGER NOT NULL,
        installment_no INTEGER NOT NULL,
        due_date TEXT NOT NULL,
        installment_amount REAL NOT NULL,
        principal_amount REAL NOT NULL,
        interest_amount REAL NOT NULL DEFAULT 0,
        kkdf_amount REAL NOT NULL DEFAULT 0,
        bsmv_amount REAL NOT NULL DEFAULT 0,
        other_cost_amount REAL NOT NULL DEFAULT 0,
        remaining_principal_after REAL NOT NULL DEFAULT 0,
        status TEXT NOT NULL DEFAULT 'Bekliyor',
        paid_date TEXT,
        actual_paid_amount REAL,
        actual_principal_paid REAL,
        note TEXT,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        FOREIGN KEY (financial_product_id) REFERENCES financial_products(id),
        UNIQUE (financial_product_id, installment_no)
    )
"""

CREATE_TABLES = [
    CREATE_BANK_ACCOUNTS,
    CREATE_FINANCIAL_PRODUCTS,
    CREATE_FINANCIAL_PRODUCT_INSTALLMENTS,
    CREATE_PAYMENT_TEMPLATES,
    """
    CREATE TABLE IF NOT EXISTS payments (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        tarih TEXT NOT NULL,
        kurum TEXT NOT NULL,
        aciklama TEXT,
        kategori TEXT NOT NULL,
        tutar REAL NOT NULL,
        kisi TEXT,
        durum TEXT NOT NULL DEFAULT 'Bekliyor',
        odeme_tipi TEXT NOT NULL DEFAULT 'Tek Seferlik',
        ilgili_hesap_id INTEGER,
        related_financial_product_id INTEGER,
        related_installment_id INTEGER,
        template_id INTEGER,
        notlar TEXT,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        FOREIGN KEY (ilgili_hesap_id) REFERENCES bank_accounts(id),
        FOREIGN KEY (related_financial_product_id) REFERENCES financial_products(id),
        FOREIGN KEY (template_id) REFERENCES payment_templates(id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS debts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        borc_tipi TEXT NOT NULL,
        alacakli_borclu_adi TEXT NOT NULL,
        borc_cinsi TEXT NOT NULL DEFAULT 'TL',
        ana_tutar REAL NOT NULL,
        odenen_tutar REAL NOT NULL DEFAULT 0,
        kalan_tutar REAL NOT NULL,
        baslangic_tarihi TEXT,
        vade_tarihi TEXT,
        faizli_mi INTEGER NOT NULL DEFAULT 0,
        faiz_orani REAL DEFAULT 0,
        durum TEXT NOT NULL DEFAULT 'Açık',
        aciklama TEXT,
        notlar TEXT,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS transactions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        tarih TEXT NOT NULL,
        hareket_tipi TEXT NOT NULL,
        kaynak_hesap_id INTEGER,
        hedef_hesap_id INTEGER,
        kisi_kurum TEXT,
        tutar REAL NOT NULL,
        para_birimi TEXT NOT NULL DEFAULT 'TRY',
        aciklama TEXT,
        ilgili_borc_id INTEGER,
        ilgili_trade_hesap_id INTEGER,
        notlar TEXT,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        FOREIGN KEY (kaynak_hesap_id) REFERENCES bank_accounts(id),
        FOREIGN KEY (hedef_hesap_id) REFERENCES bank_accounts(id),
        FOREIGN KEY (ilgili_borc_id) REFERENCES debts(id),
        FOREIGN KEY (ilgili_trade_hesap_id) REFERENCES trade_accounts(id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS expenses (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        tarih TEXT NOT NULL,
        kategori TEXT NOT NULL,
        alt_kategori TEXT,
        tutar REAL NOT NULL,
        odeme_hesabi_id INTEGER,
        aciklama TEXT,
        notlar TEXT,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        FOREIGN KEY (odeme_hesabi_id) REFERENCES bank_accounts(id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS trade_accounts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        hesap_adi TEXT NOT NULL,
        araci_kurum TEXT,
        para_birimi TEXT NOT NULL DEFAULT 'TRY',
        baslangic_tarihi TEXT,
        baslangic_sermayesi REAL NOT NULL DEFAULT 0,
        aktif_mi INTEGER NOT NULL DEFAULT 1,
        aciklama TEXT,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS trade_balance_snapshots (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        trade_account_id INTEGER NOT NULL,
        tarih TEXT NOT NULL,
        bakiye REAL NOT NULL,
        net_yatirilan_para REAL NOT NULL DEFAULT 0,
        net_cekilen_para REAL NOT NULL DEFAULT 0,
        gunluk_degisim REAL NOT NULL DEFAULT 0,
        aylik_degisim REAL NOT NULL DEFAULT 0,
        toplam_degisim REAL NOT NULL DEFAULT 0,
        notlar TEXT,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        FOREIGN KEY (trade_account_id) REFERENCES trade_accounts(id),
        UNIQUE(trade_account_id, tarih)
    )
    """,
]

LEGACY_PRODUCT_TYPES = {"KMH", "Kredi Kartı", "Kredi Hesabı"}
LEGACY_BALANCE_TYPES = {
    "Vadesiz Hesap", "Vadesiz TL Hesabı", "Vadesiz Döviz Hesabı",
    "Altın Hesabı", "Banka Kartı", "Diğer",
}


def _table_exists(conn, name: str) -> bool:
    row = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name=?",
        (name,),
    ).fetchone()
    return row is not None


def _get_columns(conn, table: str) -> set:
    return {
        row[1] for row in conn.execute(f"PRAGMA table_info({table})").fetchall()
    }


def _is_legacy_bank_accounts(conn) -> bool:
    if not _table_exists(conn, "bank_accounts"):
        return False
    cols = _get_columns(conn, "bank_accounts")
    return "nakit_bakiye" in cols or "kredi_karti_limiti" in cols


def _migrate_legacy_to_v2(conn) -> None:
    """Eski bank_accounts verisini yeni bank_accounts + financial_products yapısına taşır."""
    if _table_exists(conn, "bank_accounts_legacy"):
        return
    if not _is_legacy_bank_accounts(conn):
        return

    create_v2 = CREATE_BANK_ACCOUNTS.replace(
        "CREATE TABLE IF NOT EXISTS bank_accounts",
        "CREATE TABLE bank_accounts_v2",
    )
    conn.execute(create_v2)
    if not _table_exists(conn, "financial_products"):
        conn.execute(CREATE_FINANCIAL_PRODUCTS)

    rows = conn.execute("SELECT * FROM bank_accounts").fetchall()

    for row in rows:
        data = dict(row)
        hesap_tipi = data.get("hesap_tipi", "")
        now = data.get("updated_at") or data.get("created_at")

        if hesap_tipi in LEGACY_PRODUCT_TYPES:
            _insert_legacy_product(conn, data, now)
        else:
            account_type = hesap_tipi
            if hesap_tipi == "Vadesiz Hesap":
                account_type = "Vadesiz TL Hesabı"
            conn.execute(
                """INSERT INTO bank_accounts_v2
                   (id, bank_name, account_type, account_name, currency,
                    cash_balance, description, is_active, created_at, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    data["id"],
                    data.get("banka_adi", ""),
                    account_type,
                    data.get("hesap_adi", ""),
                    data.get("para_birimi", "TRY"),
                    float(data.get("nakit_bakiye") or 0),
                    data.get("aciklama") or "",
                    int(data.get("aktif_mi", 1)),
                    data.get("created_at", now),
                    now,
                ),
            )
            _extract_embedded_products(conn, data, now)

    conn.execute("ALTER TABLE bank_accounts RENAME TO bank_accounts_legacy")
    conn.execute("ALTER TABLE bank_accounts_v2 RENAME TO bank_accounts")


def _extract_embedded_products(conn, data: dict, now: str) -> None:
    """Eski tek tabloda birleşik tutulan KMH/kart/kredi verisini financial_products'a taşır."""
    bank = data.get("banka_adi", "")
    hesap = data.get("hesap_adi", "")
    linked = data.get("id")
    currency = data.get("para_birimi", "TRY")
    active = int(data.get("aktif_mi", 1))
    created = data.get("created_at", now)

    kmh_limit = float(data.get("kmh_limiti") or 0)
    kmh_used = float(data.get("kmh_kullanilan") or 0)
    if kmh_limit > 0 or kmh_used > 0:
        _insert_product_row(
            conn,
            product_type="KMH",
            bank_name=bank,
            product_name=f"{hesap} KMH",
            linked_account_id=linked,
            currency=currency,
            limit_amount=kmh_limit,
            used_amount=kmh_used,
            is_active=active,
            created_at=created,
            updated_at=now,
        )

    kart_limit = float(data.get("kredi_karti_limiti") or 0)
    kart_borc = float(data.get("kredi_karti_borcu") or 0)
    avans_limit = float(data.get("nakit_avans_limiti") or 0)
    avans_used = float(data.get("nakit_avans_kullanilan") or 0)
    if kart_limit > 0 or kart_borc > 0 or avans_limit > 0 or avans_used > 0:
        _insert_product_row(
            conn,
            product_type="Kredi Kartı",
            bank_name=bank,
            product_name=f"{hesap} Kredi Kartı",
            currency=currency,
            limit_amount=kart_limit,
            debt_amount=kart_borc,
            cash_advance_limit=avans_limit,
            cash_advance_used=avans_used,
            is_active=active,
            created_at=created,
            updated_at=now,
        )

    kredi_ana = float(data.get("kredi_ana_para") or 0)
    kredi_kalan = float(data.get("kredi_kalan_borc") or 0)
    kredi_taksit = float(data.get("kredi_taksit_tutari") or 0)
    if kredi_ana > 0 or kredi_kalan > 0 or kredi_taksit > 0:
        _insert_product_row(
            conn,
            product_type="Kredi",
            bank_name=bank,
            product_name=f"{hesap} Kredi",
            currency=currency,
            principal_amount=kredi_ana,
            remaining_debt=kredi_kalan,
            installment_amount=kredi_taksit,
            maturity_date=data.get("kredi_vade_tarihi"),
            credit_type="Diğer",
            is_active=active,
            created_at=created,
            updated_at=now,
        )


def _insert_product_row(conn, **kwargs) -> None:
    limit_amount = float(kwargs.get("limit_amount") or 0)
    used_amount = float(kwargs.get("used_amount") or 0)
    debt_amount = float(kwargs.get("debt_amount") or 0)
    product_type = kwargs["product_type"]
    if product_type == "KMH":
        available = max(0.0, limit_amount - used_amount)
    elif product_type == "Kredi Kartı":
        available = max(0.0, limit_amount - debt_amount)
    else:
        available = max(0.0, limit_amount - used_amount)

    conn.execute(
        """INSERT INTO financial_products
           (product_type, bank_name, linked_account_id, product_name, currency,
            limit_amount, used_amount, debt_amount, available_amount,
            cash_advance_limit, cash_advance_used, interest_rate,
            statement_day, due_day, statement_date, due_date, installment_date,
            installment_amount, installment_day,
            principal_amount, remaining_debt, credit_type, start_date,
            maturity_date, description, is_active, created_at, updated_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            product_type,
            kwargs.get("bank_name", ""),
            kwargs.get("linked_account_id"),
            kwargs.get("product_name", ""),
            kwargs.get("currency", "TRY"),
            limit_amount,
            used_amount,
            debt_amount,
            available,
            float(kwargs.get("cash_advance_limit") or 0),
            float(kwargs.get("cash_advance_used") or 0),
            float(kwargs.get("interest_rate") or 0),
            kwargs.get("statement_day"),
            kwargs.get("due_day"),
            kwargs.get("statement_date"),
            kwargs.get("due_date"),
            kwargs.get("installment_date"),
            float(kwargs.get("installment_amount") or 0),
            kwargs.get("installment_day"),
            float(kwargs.get("principal_amount") or 0),
            float(kwargs.get("remaining_debt") or 0),
            kwargs.get("credit_type"),
            kwargs.get("start_date"),
            kwargs.get("maturity_date"),
            kwargs.get("description") or "",
            int(kwargs.get("is_active", 1)),
            kwargs.get("created_at"),
            kwargs.get("updated_at"),
        ),
    )


def _insert_legacy_product(conn, data: dict, now: str) -> None:
    hesap_tipi = data.get("hesap_tipi", "")
    product_type = "Kredi" if hesap_tipi == "Kredi Hesabı" else hesap_tipi

    limit_amount = 0.0
    used_amount = 0.0
    debt_amount = 0.0
    cash_advance_limit = 0.0
    cash_advance_used = 0.0
    principal_amount = 0.0
    remaining_debt = 0.0
    installment_amount = 0.0
    maturity_date = None
    credit_type = None

    if product_type == "KMH":
        limit_amount = float(data.get("kmh_limiti") or 0)
        used_amount = float(data.get("kmh_kullanilan") or 0)
    elif product_type == "Kredi Kartı":
        limit_amount = float(data.get("kredi_karti_limiti") or 0)
        debt_amount = float(data.get("kredi_karti_borcu") or 0)
        cash_advance_limit = float(data.get("nakit_avans_limiti") or 0)
        cash_advance_used = float(data.get("nakit_avans_kullanilan") or 0)
    elif product_type == "Kredi":
        principal_amount = float(data.get("kredi_ana_para") or 0)
        remaining_debt = float(data.get("kredi_kalan_borc") or 0)
        installment_amount = float(data.get("kredi_taksit_tutari") or 0)
        maturity_date = data.get("kredi_vade_tarihi")
        credit_type = "Diğer"

    _insert_product_row(
        conn,
        product_type=product_type,
        bank_name=data.get("banka_adi", ""),
        product_name=data.get("hesap_adi", ""),
        currency=data.get("para_birimi", "TRY"),
        limit_amount=limit_amount,
        used_amount=used_amount,
        debt_amount=debt_amount,
        cash_advance_limit=cash_advance_limit,
        cash_advance_used=cash_advance_used,
        installment_amount=installment_amount,
        principal_amount=principal_amount,
        remaining_debt=remaining_debt,
        maturity_date=maturity_date,
        credit_type=credit_type,
        description=data.get("aciklama") or "",
        is_active=int(data.get("aktif_mi", 1)),
        created_at=data.get("created_at", now),
        updated_at=now,
    )


def _migrate_embedded_from_legacy(conn) -> None:
    """İlk migration'da kaçırılan gömülü ürün verisini legacy tablodan çıkarır."""
    if not _table_exists(conn, "bank_accounts_legacy"):
        return
    count = conn.execute("SELECT COUNT(*) FROM financial_products").fetchone()[0]
    if count > 0:
        return
    rows = conn.execute("SELECT * FROM bank_accounts_legacy").fetchall()
    for row in rows:
        data = dict(row)
        now = data.get("updated_at") or data.get("created_at")
        if data.get("hesap_tipi") not in LEGACY_PRODUCT_TYPES:
            _extract_embedded_products(conn, data, now)


def run_migrations(conn) -> None:
    """Mevcut SQLite veritabanını bozmadan şema güncellemelerini uygular."""
    if not _table_exists(conn, "financial_products"):
        conn.execute(CREATE_FINANCIAL_PRODUCTS)

    if _is_legacy_bank_accounts(conn) and not _table_exists(conn, "bank_accounts_legacy"):
        _migrate_legacy_to_v2(conn)

    _migrate_embedded_from_legacy(conn)
    _migrate_product_date_columns(conn)
    _migrate_payment_templates(conn)
    _migrate_payment_template_columns(conn)
    _migrate_installment_schema(conn)
    _migrate_cash_advance_schema(conn)
    _migrate_card_purchase_schema(conn)
    _migrate_credit_card_schema(conn)
    _migrate_expense_schema(conn)
    _migrate_fix_financial_products_fk(conn)
    _backfill_product_linked_account_ids(conn)


def _backfill_product_linked_account_ids(conn) -> None:
    """linked_account_id boş KMH / kredi kartı ürünlerini banka hesabına bağlar."""
    if not _table_exists(conn, "financial_products"):
        return
    rows = conn.execute(
        """SELECT id, product_type, bank_name, product_name, linked_account_id
           FROM financial_products
           WHERE product_type IN ('KMH', 'Kredi Kartı')
             AND (linked_account_id IS NULL OR linked_account_id = 0)
             AND bank_name IS NOT NULL AND bank_name != ''"""
    ).fetchall()
    for row in rows:
        accounts = conn.execute(
            "SELECT id, account_name FROM bank_accounts WHERE bank_name = ?",
            (row["bank_name"],),
        ).fetchall()
        if not accounts:
            continue
        target_id = accounts[0]["id"]
        if len(accounts) > 1:
            for acc in accounts:
                if acc["account_name"] and acc["account_name"] in (row["product_name"] or ""):
                    target_id = acc["id"]
                    break
        conn.execute(
            "UPDATE financial_products SET linked_account_id = ? WHERE id = ?",
            (target_id, row["id"]),
        )


def _financial_products_fk_target(conn) -> str:
    if not _table_exists(conn, "financial_products"):
        return ""
    rows = conn.execute("PRAGMA foreign_key_list(financial_products)").fetchall()
    if not rows:
        return ""
    return rows[0][2]


def _migrate_fix_financial_products_fk(conn) -> None:
    """linked_account_id FK'si bank_accounts_legacy'ye işaret ediyorsa düzelt."""
    if not _table_exists(conn, "financial_products"):
        return
    if not _table_exists(conn, "bank_accounts"):
        return

    fk_target = _financial_products_fk_target(conn)
    if fk_target == "bank_accounts":
        return

    conn.execute("PRAGMA foreign_keys=OFF")

    col_rows = conn.execute("PRAGMA table_info(financial_products)").fetchall()
    col_defs = []
    for row in col_rows:
        name, ctype, notnull, default_val, pk = (
            row[1], row[2], row[3], row[4], row[5]
        )
        if pk:
            col_defs.append(f"{name} INTEGER PRIMARY KEY AUTOINCREMENT")
            continue
        part = f"{name} {ctype or 'TEXT'}"
        if notnull:
            part += " NOT NULL"
        if default_val is not None:
            part += f" DEFAULT {default_val}"
        col_defs.append(part)

    create_sql = (
        "CREATE TABLE financial_products_fk_fix (\n"
        + ",\n".join(col_defs)
        + ",\nFOREIGN KEY (linked_account_id) REFERENCES bank_accounts(id)\n)"
    )
    conn.execute(create_sql)

    columns = [row[1] for row in col_rows]
    col_csv = ", ".join(columns)
    conn.execute(
        f"INSERT INTO financial_products_fk_fix ({col_csv}) "
        f"SELECT {col_csv} FROM financial_products"
    )
    conn.execute("DROP TABLE financial_products")
    conn.execute("ALTER TABLE financial_products_fk_fix RENAME TO financial_products")
    conn.execute("PRAGMA foreign_keys=ON")


INSTALLMENT_PRODUCT_MIGRATIONS = [
    ("total_repayment_amount", "REAL NOT NULL DEFAULT 0"),
    ("remaining_principal_amount", "REAL NOT NULL DEFAULT 0"),
    ("remaining_repayment_amount", "REAL NOT NULL DEFAULT 0"),
    ("installment_count", "INTEGER NOT NULL DEFAULT 0"),
    ("paid_installment_count", "INTEGER NOT NULL DEFAULT 0"),
    ("linked_kmh_product_id", "INTEGER"),
    ("disbursement_date", "TEXT"),
    ("monthly_interest_rate", "REAL NOT NULL DEFAULT 0"),
    ("schedule_complete", "INTEGER NOT NULL DEFAULT 0"),
]


def _migrate_installment_schema(conn) -> None:
    conn.execute(CREATE_FINANCIAL_PRODUCT_INSTALLMENTS)
    if _table_exists(conn, "financial_products"):
        columns = _get_columns(conn, "financial_products")
        for col_name, col_def in INSTALLMENT_PRODUCT_MIGRATIONS:
            if col_name not in columns:
                conn.execute(
                    f"ALTER TABLE financial_products ADD COLUMN {col_name} {col_def}"
                )
        conn.execute(
            """UPDATE financial_products
               SET remaining_repayment_amount = remaining_debt,
                   schedule_complete = 0
               WHERE product_type = 'Kredi'
                 AND (remaining_repayment_amount IS NULL OR remaining_repayment_amount = 0)
                 AND remaining_debt > 0"""
        )
        conn.execute(
            """UPDATE financial_products
               SET remaining_principal_amount = principal_amount,
                   schedule_complete = 0
               WHERE product_type = 'Kredi'
                 AND (remaining_principal_amount IS NULL OR remaining_principal_amount = 0)
                 AND principal_amount > 0"""
        )
    if _table_exists(conn, "payments"):
        columns = _get_columns(conn, "payments")
        if "related_installment_id" not in columns:
            conn.execute(
                "ALTER TABLE payments ADD COLUMN related_installment_id INTEGER"
            )


CASH_ADVANCE_PRODUCT_MIGRATIONS = [
    ("linked_credit_card_product_id", "INTEGER"),
    ("blocked_cash_advance_amount", "REAL NOT NULL DEFAULT 0"),
    ("remaining_blocked_cash_advance_amount", "REAL NOT NULL DEFAULT 0"),
]

INSTALLMENT_CASH_ADVANCE_MIGRATIONS = [
    ("cash_advance_limit_release_amount", "REAL NOT NULL DEFAULT 0"),
]


def _migrate_cash_advance_schema(conn) -> None:
    if _table_exists(conn, "financial_products"):
        columns = _get_columns(conn, "financial_products")
        for col_name, col_def in CASH_ADVANCE_PRODUCT_MIGRATIONS:
            if col_name not in columns:
                conn.execute(
                    f"ALTER TABLE financial_products ADD COLUMN {col_name} {col_def}"
                )
    if _table_exists(conn, "financial_product_installments"):
        columns = _get_columns(conn, "financial_product_installments")
        for col_name, col_def in INSTALLMENT_CASH_ADVANCE_MIGRATIONS:
            if col_name not in columns:
                conn.execute(
                    f"ALTER TABLE financial_product_installments ADD COLUMN {col_name} {col_def}"
                )


CARD_PURCHASE_PRODUCT_MIGRATIONS = [
    ("purchase_type", "TEXT"),
    ("purchase_category", "TEXT"),
    ("total_interest_fee", "REAL NOT NULL DEFAULT 0"),
    ("card_debt_includes_installments", "INTEGER NOT NULL DEFAULT 1"),
]


def _migrate_card_purchase_schema(conn) -> None:
    if not _table_exists(conn, "financial_products"):
        return
    columns = _get_columns(conn, "financial_products")
    for col_name, col_def in CARD_PURCHASE_PRODUCT_MIGRATIONS:
        if col_name not in columns:
            conn.execute(
                f"ALTER TABLE financial_products ADD COLUMN {col_name} {col_def}"
            )
    conn.execute(
        """UPDATE financial_products
           SET card_debt_includes_installments = 1
           WHERE product_type = 'Kredi Kartı'
             AND (card_debt_includes_installments IS NULL)"""
    )


CREATE_CREDIT_CARD_TRANSACTIONS = """
    CREATE TABLE IF NOT EXISTS credit_card_transactions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        credit_card_product_id INTEGER NOT NULL,
        transaction_date TEXT NOT NULL,
        description TEXT,
        category TEXT,
        amount REAL NOT NULL DEFAULT 0,
        transaction_type TEXT NOT NULL DEFAULT 'Harcama',
        status TEXT NOT NULL DEFAULT 'Dönem İçi',
        statement_id INTEGER,
        note TEXT,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        FOREIGN KEY (credit_card_product_id) REFERENCES financial_products(id)
    )
"""

CREATE_CREDIT_CARD_STATEMENTS = """
    CREATE TABLE IF NOT EXISTS credit_card_statements (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        credit_card_product_id INTEGER NOT NULL,
        statement_date TEXT NOT NULL,
        due_date TEXT NOT NULL,
        statement_amount REAL NOT NULL DEFAULT 0,
        status TEXT NOT NULL DEFAULT 'Bekliyor',
        payment_id INTEGER,
        note TEXT,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        FOREIGN KEY (credit_card_product_id) REFERENCES financial_products(id)
    )
"""


def _migrate_credit_card_schema(conn) -> None:
    conn.execute(CREATE_CREDIT_CARD_STATEMENTS)
    conn.execute(CREATE_CREDIT_CARD_TRANSACTIONS)
    if _table_exists(conn, "payments"):
        columns = _get_columns(conn, "payments")
        if "related_statement_id" not in columns:
            conn.execute(
                "ALTER TABLE payments ADD COLUMN related_statement_id INTEGER"
            )
    _migrate_legacy_card_debt_to_statements(conn)


def _migrate_legacy_card_debt_to_statements(conn) -> None:
    """Eski debt_amount değerlerini açık ekstre kaydına taşır (tek seferlik)."""
    if not _table_exists(conn, "financial_products"):
        return
    from datetime import datetime

    from utils.date_utils import compute_statement_due_date, today, to_db_date

    rows = conn.execute(
        """SELECT id, debt_amount, due_day
           FROM financial_products
           WHERE product_type = 'Kredi Kartı' AND debt_amount > 0"""
    ).fetchall()
    now = datetime.now().isoformat()
    for row in rows:
        card_id = row["id"]
        existing = conn.execute(
            "SELECT COUNT(*) FROM credit_card_statements WHERE credit_card_product_id = ?",
            (card_id,),
        ).fetchone()[0]
        if existing:
            continue
        stmt_date = today()
        due = compute_statement_due_date(stmt_date, row["due_day"])
        conn.execute(
            """INSERT INTO credit_card_statements
               (credit_card_product_id, statement_date, due_date, statement_amount,
                status, note, created_at, updated_at)
               VALUES (?, ?, ?, ?, 'Bekliyor', ?, ?, ?)""",
            (
                card_id,
                to_db_date(stmt_date),
                to_db_date(due),
                float(row["debt_amount"]),
                "Mevcut kart borcundan taşındı",
                now,
                now,
            ),
        )
        conn.execute(
            "UPDATE financial_products SET debt_amount = 0, updated_at = ? WHERE id = ?",
            (now, card_id),
        )


def _migrate_expense_schema(conn) -> None:
    if not _table_exists(conn, "expenses"):
        return
    columns = _get_columns(conn, "expenses")
    if "deduct_from_balance" not in columns:
        conn.execute(
            "ALTER TABLE expenses ADD COLUMN deduct_from_balance INTEGER NOT NULL DEFAULT 0"
        )
        columns = _get_columns(conn, "expenses")
    if "affects_balance" not in columns:
        conn.execute(
            "ALTER TABLE expenses ADD COLUMN affects_balance INTEGER NOT NULL DEFAULT 0"
        )
        columns = _get_columns(conn, "expenses")
    if "balance_effect_amount" not in columns:
        conn.execute(
            "ALTER TABLE expenses ADD COLUMN balance_effect_amount REAL NOT NULL DEFAULT 0"
        )
    if "deduct_from_balance" in columns:
        conn.execute(
            """UPDATE expenses
               SET affects_balance = deduct_from_balance
               WHERE affects_balance = 0 AND deduct_from_balance = 1"""
        )
    conn.execute(
        """UPDATE expenses
           SET balance_effect_amount = tutar
           WHERE affects_balance = 1
             AND (balance_effect_amount IS NULL OR balance_effect_amount = 0)"""
    )


def _migrate_payment_templates(conn) -> None:
    conn.execute(CREATE_PAYMENT_TEMPLATES)


PAYMENT_TEMPLATE_COLUMN_MIGRATIONS = [
    ("related_financial_product_id", "INTEGER"),
    ("template_id", "INTEGER"),
]


def _migrate_payment_template_columns(conn) -> None:
    if not _table_exists(conn, "payments"):
        return
    columns = _get_columns(conn, "payments")
    for col_name, col_def in PAYMENT_TEMPLATE_COLUMN_MIGRATIONS:
        if col_name not in columns:
            conn.execute(
                f"ALTER TABLE payments ADD COLUMN {col_name} {col_def}"
            )


PRODUCT_DATE_MIGRATIONS = [
    ("statement_date", "TEXT"),
    ("due_date", "TEXT"),
    ("installment_date", "TEXT"),
]


def _migrate_product_date_columns(conn) -> None:
    if not _table_exists(conn, "financial_products"):
        return
    columns = _get_columns(conn, "financial_products")
    for col_name, col_def in PRODUCT_DATE_MIGRATIONS:
        if col_name not in columns:
            conn.execute(
                f"ALTER TABLE financial_products ADD COLUMN {col_name} {col_def}"
            )
