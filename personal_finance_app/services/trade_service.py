"""Trade hesabı ve bakiye takip servisi."""

from datetime import date
from typing import Dict, List, Optional, Tuple

from database.db import Database, get_db
from models.trade_account import TradeAccount
from models.trade_balance_snapshot import TradeBalanceSnapshot
from models.transaction import HAREKET_TIPLERI
from utils.date_utils import month_start, today, to_db_date


class TradeService:
    def __init__(self, db: Optional[Database] = None):
        self.db = db or get_db()

    # --- Trade Account CRUD ---

    def get_all_accounts(self, aktif_only: bool = False) -> List[TradeAccount]:
        sql = "SELECT * FROM trade_accounts"
        if aktif_only:
            sql += " WHERE aktif_mi = 1"
        sql += " ORDER BY hesap_adi"
        rows = self.db.fetchall(sql)
        return [TradeAccount.from_row(r) for r in rows]

    def get_account(self, account_id: int) -> Optional[TradeAccount]:
        row = self.db.fetchone(
            "SELECT * FROM trade_accounts WHERE id = ?", (account_id,)
        )
        return TradeAccount.from_row(row) if row else None

    def create_account(self, account: TradeAccount) -> int:
        data = account.to_dict()
        self.db.execute(
            """INSERT INTO trade_accounts
               (hesap_adi, araci_kurum, para_birimi, baslangic_tarihi,
                baslangic_sermayesi, aktif_mi, aciklama, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                data["hesap_adi"], data["araci_kurum"], data["para_birimi"],
                data["baslangic_tarihi"], data["baslangic_sermayesi"],
                data["aktif_mi"], data["aciklama"],
                data["created_at"], data["updated_at"],
            ),
        )
        self.db.commit()
        return self.db.last_insert_id()

    def update_account(self, account: TradeAccount) -> None:
        data = account.to_dict()
        self.db.execute(
            """UPDATE trade_accounts SET
               hesap_adi=?, araci_kurum=?, para_birimi=?, baslangic_tarihi=?,
               baslangic_sermayesi=?, aktif_mi=?, aciklama=?, updated_at=?
               WHERE id=?""",
            (
                data["hesap_adi"], data["araci_kurum"], data["para_birimi"],
                data["baslangic_tarihi"], data["baslangic_sermayesi"],
                data["aktif_mi"], data["aciklama"], data["updated_at"],
                account.id,
            ),
        )
        self.db.commit()

    def delete_account(self, account_id: int) -> None:
        self.db.execute(
            "DELETE FROM trade_balance_snapshots WHERE trade_account_id = ?",
            (account_id,),
        )
        self.db.execute("DELETE FROM trade_accounts WHERE id = ?", (account_id,))
        self.db.commit()

    def toggle_active(self, account_id: int) -> None:
        self.db.execute(
            "UPDATE trade_accounts SET aktif_mi = CASE aktif_mi WHEN 1 THEN 0 ELSE 1 END WHERE id = ?",
            (account_id,),
        )
        self.db.commit()

    # --- Balance Snapshots ---

    def get_snapshot_for_date(
        self, trade_account_id: int, tarih: date
    ) -> Optional[TradeBalanceSnapshot]:
        row = self.db.fetchone(
            """SELECT * FROM trade_balance_snapshots
               WHERE trade_account_id = ? AND tarih = ?""",
            (trade_account_id, to_db_date(tarih)),
        )
        return TradeBalanceSnapshot.from_row(row) if row else None

    def get_snapshots(
        self, trade_account_id: int, limit: int = 100
    ) -> List[TradeBalanceSnapshot]:
        rows = self.db.fetchall(
            """SELECT * FROM trade_balance_snapshots
               WHERE trade_account_id = ?
               ORDER BY tarih DESC LIMIT ?""",
            (trade_account_id, limit),
        )
        return [TradeBalanceSnapshot.from_row(r) for r in rows]

    def get_latest_snapshot(
        self, trade_account_id: int
    ) -> Optional[TradeBalanceSnapshot]:
        row = self.db.fetchone(
            """SELECT * FROM trade_balance_snapshots
               WHERE trade_account_id = ?
               ORDER BY tarih DESC LIMIT 1""",
            (trade_account_id,),
        )
        return TradeBalanceSnapshot.from_row(row) if row else None

    def get_previous_snapshot(
        self, trade_account_id: int, before_date: date
    ) -> Optional[TradeBalanceSnapshot]:
        row = self.db.fetchone(
            """SELECT * FROM trade_balance_snapshots
               WHERE trade_account_id = ? AND tarih < ?
               ORDER BY tarih DESC LIMIT 1""",
            (trade_account_id, to_db_date(before_date)),
        )
        return TradeBalanceSnapshot.from_row(row) if row else None

    def get_month_start_snapshot(
        self, trade_account_id: int, ref_date: date
    ) -> Optional[TradeBalanceSnapshot]:
        ms = month_start(ref_date)
        row = self.db.fetchone(
            """SELECT * FROM trade_balance_snapshots
               WHERE trade_account_id = ? AND tarih <= ?
               ORDER BY tarih DESC LIMIT 1""",
            (trade_account_id, to_db_date(ms)),
        )
        if row:
            return TradeBalanceSnapshot.from_row(row)
        row = self.db.fetchone(
            """SELECT * FROM trade_balance_snapshots
               WHERE trade_account_id = ? AND tarih >= ?
               ORDER BY tarih ASC LIMIT 1""",
            (trade_account_id, to_db_date(ms)),
        )
        return TradeBalanceSnapshot.from_row(row) if row else None

    def _calc_net_flows(self, trade_account_id: int) -> Tuple[float, float]:
        rows = self.db.fetchall(
            """SELECT hareket_tipi, SUM(tutar) AS total
               FROM transactions
               WHERE ilgili_trade_hesap_id = ?
               AND hareket_tipi IN (?, ?)
               GROUP BY hareket_tipi""",
            (
                trade_account_id,
                "Trade Hesabına Para Gönderme",
                "Trade Hesabından Para Çekme",
            ),
        )
        deposited = 0.0
        withdrawn = 0.0
        for r in rows:
            if r["hareket_tipi"] == "Trade Hesabına Para Gönderme":
                deposited = float(r["total"])
            elif r["hareket_tipi"] == "Trade Hesabından Para Çekme":
                withdrawn = float(r["total"])
        return deposited, withdrawn

    def save_balance(
        self,
        trade_account_id: int,
        tarih: date,
        bakiye: float,
        not_: str = "",
        force_update: bool = False,
    ) -> Tuple[bool, str]:
        existing = self.get_snapshot_for_date(trade_account_id, tarih)
        if existing and not force_update:
            return False, "Bu tarih için zaten bakiye kaydı var. Güncellemek ister misiniz?"

        account = self.get_account(trade_account_id)
        if not account:
            return False, "Trade hesabı bulunamadı."

        prev = self.get_previous_snapshot(trade_account_id, tarih)
        month_snap = self.get_month_start_snapshot(trade_account_id, tarih)
        net_dep, net_wd = self._calc_net_flows(trade_account_id)

        gunluk = bakiye - (prev.bakiye if prev else account.baslangic_sermayesi)
        aylik = bakiye - (
            month_snap.bakiye if month_snap else account.baslangic_sermayesi
        )
        toplam = bakiye - account.baslangic_sermayesi

        snapshot = TradeBalanceSnapshot(
            id=existing.id if existing else None,
            trade_account_id=trade_account_id,
            tarih=tarih,
            bakiye=bakiye,
            net_yatirilan_para=net_dep,
            net_cekilen_para=net_wd,
            gunluk_degisim=gunluk,
            aylik_degisim=aylik,
            toplam_degisim=toplam,
            not_=not_,
            created_at=existing.created_at if existing else None,
        )
        data = snapshot.to_dict()

        if existing:
            self.db.execute(
                """UPDATE trade_balance_snapshots SET
                   bakiye=?, net_yatirilan_para=?, net_cekilen_para=?,
                   gunluk_degisim=?, aylik_degisim=?, toplam_degisim=?,
                   notlar=?, updated_at=?
                   WHERE id=?""",
                (
                    data["bakiye"], data["net_yatirilan_para"],
                    data["net_cekilen_para"], data["gunluk_degisim"],
                    data["aylik_degisim"], data["toplam_degisim"],
                    data["notlar"], data["updated_at"], existing.id,
                ),
            )
        else:
            self.db.execute(
                """INSERT INTO trade_balance_snapshots
                   (trade_account_id, tarih, bakiye, net_yatirilan_para,
                    net_cekilen_para, gunluk_degisim, aylik_degisim,
                    toplam_degisim, notlar, created_at, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    data["trade_account_id"], data["tarih"], data["bakiye"],
                    data["net_yatirilan_para"], data["net_cekilen_para"],
                    data["gunluk_degisim"], data["aylik_degisim"],
                    data["toplam_degisim"], data["notlar"],
                    data["created_at"], data["updated_at"],
                ),
            )
        self.db.commit()
        return True, "Bakiye kaydedildi."

    def get_performance(self, trade_account_id: int) -> Dict[str, float]:
        account = self.get_account(trade_account_id)
        if not account:
            return {}
        latest = self.get_latest_snapshot(trade_account_id)
        if not latest:
            return {
                "baslangic_sermayesi": account.baslangic_sermayesi,
                "son_bakiye": 0.0,
                "net_yatirilan": 0.0,
                "net_cekilen": 0.0,
                "nominal_degisim": 0.0,
                "duzeltilmis_performans": 0.0,
                "gunluk_degisim": 0.0,
                "aylik_degisim": 0.0,
            }

        net_dep, net_wd = self._calc_net_flows(trade_account_id)
        nominal = latest.bakiye - account.baslangic_sermayesi
        adjusted = nominal - net_dep + net_wd

        return {
            "baslangic_sermayesi": account.baslangic_sermayesi,
            "son_bakiye": latest.bakiye,
            "net_yatirilan": net_dep,
            "net_cekilen": net_wd,
            "nominal_degisim": nominal,
            "duzeltilmis_performans": adjusted,
            "gunluk_degisim": latest.gunluk_degisim,
            "aylik_degisim": latest.aylik_degisim,
        }

    def get_dashboard_trade_summary(self) -> Dict[str, float]:
        accounts = self.get_all_accounts(aktif_only=True)
        if not accounts:
            return {"son_bakiye": 0.0, "aylik_degisim": 0.0}

        total_balance = 0.0
        total_monthly = 0.0
        for acc in accounts:
            perf = self.get_performance(acc.id)
            total_balance += perf.get("son_bakiye", 0.0)
            total_monthly += perf.get("aylik_degisim", 0.0)

        return {"son_bakiye": total_balance, "aylik_degisim": total_monthly}
