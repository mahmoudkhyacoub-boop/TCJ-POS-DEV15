import sys
import sys
import os
import shutil
import sqlite3

def resource_path(relative_path):
    """ Get absolute path to resource, works for dev and for PyInstaller """
    try:
        # PyInstaller creates a temp folder and stores path in _MEIPASS
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relative_path)
import datetime
import re
import webbrowser
import urllib.parse
import io
import pandas as pd
from pathlib import Path
from contextlib import closing
from reportlab.lib import colors
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle

APP_VERSION = "V130 (Purchase Funding & Report Fix Edition)"
MAX_BACKUPS = 10

# matplotlib is intentionally not required: the dashboard uses native Tk Canvas charts.
import customtkinter as ctk

FONT_NORMAL = ("Arial", 14, "bold")
FONT_NORMAL_BOLD = ("Arial", 14, "bold")
FONT_BOLD = ("Arial", 14, "bold")
FONT_TITLE = ("Arial", 14, "bold")
FONT_SMALL = ("Arial", 14, "bold")

from tkinter import ttk, messagebox
from PIL import Image, ImageDraw, ImageFont
import arabic_reshaper
from bidi.algorithm import get_display

# Branding & Elegant Config
SHOP_NAME = "ترند سنتر الأردن"
LOCATION = "الزرقاء - جبل طارق"
PHONE = "0787779095"
CURRENCY = "د.أ"
DB_NAME = "trend_center_v57.db"  # Keep the existing database filename to preserve V57 data.

# V118 visual-only web dashboard styling: preserve all handlers, accounting, database, and Arabic text logic.
# The shell uses Royal Crimson navigation, quiet neutral surfaces, and card-based spacing.
COLOR_CRIMSON = "#A52A2A"      # Primary Royal Crimson
COLOR_CRIMSON_DARK = "#650E13" # Deep crimson sidebar
COLOR_CRIMSON_DEEP = "#4A0E0E" # Login and active-state depth
COLOR_CRIMSON_SOFT = "#F8E9EA" # Subtle crimson surface
COLOR_WHITE = "#FFFFFF"
COLOR_BG_LIGHT = "#F3F5F7"
COLOR_SURFACE = "#FFFFFF"
COLOR_BORDER = "#E4E8EC"
COLOR_TEXT_DARK = "#1F2933"
COLOR_TEXT_MUTED = "#68737D"

# UI Constants - Using Arial Bold size 14 as requested
FONT_BOLD = ("Arial", 14, "bold")
FONT_NORMAL_BOLD = ("Arial", 14, "bold")
HEADER_FONT_WHITE = ("Arial", 22, "bold")

ctk.set_appearance_mode("Light")
ctk.set_default_color_theme("blue")

def fix_arabic(text, for_ui=True, is_title=False):
    if not text: return ""
    # Windows Title Bars handle Arabic correctly without reshaping/bidi
    if is_title: return str(text)
    if not any('\u0600' <= c <= '\u06FF' for c in str(text)):
        return text
    try:
        reshaped_text = arabic_reshaper.reshape(str(text))
        return get_display(reshaped_text)
    except:
        return text

def clean_float(text):
    try:
        match = re.search(r"[-+]?\d*\.\d+|\d+", str(text))
        return float(match.group()) if match else 0.0
    except: return 0.0

class Database:
    def __init__(self):
        self.db_path = self._resolve_db_path()
        self._backup_existing_database()
        self.conn = sqlite3.connect(str(self.db_path), timeout=15)
        self.conn.execute("PRAGMA foreign_keys = ON")
        self.cursor = self.conn.cursor()
        self.create_tables()

    def _resolve_db_path(self):
        default_db = DB_NAME
        cfg_file = Path("tcj_paths.cfg")
        target_path = default_db
        if cfg_file.exists():
            try:
                content = cfg_file.read_text(encoding="utf-8").strip()
                if content:
                    p = Path(content)
                    p.parent.mkdir(parents=True, exist_ok=True)
                    target_path = content
            except Exception:
                pass
        return Path(target_path).resolve()

    def _backup_existing_database(self):
        """Create a safe startup copy before any schema migration or write."""
        if not self.db_path.exists() or self.db_path.stat().st_size == 0:
            return
        backup_dir = self.db_path.parent / "backups"
        backup_dir.mkdir(exist_ok=True)
        stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_path = backup_dir / f"{self.db_path.stem}_{stamp}.db"
        try:
            shutil.copy2(self.db_path, backup_path)
            backups = sorted(backup_dir.glob(f"{self.db_path.stem}_*.db"), key=lambda p: p.stat().st_mtime, reverse=True)
            for old in backups[MAX_BACKUPS:]:
                try:
                    old.unlink()
                except OSError:
                    pass
        except OSError:
            # A backup must never prevent the POS from opening.
            pass

    def _ensure_column(self, table, column, definition):
        existing = {row[1] for row in self.cursor.execute(f"PRAGMA table_info({table})").fetchall()}
        if column not in existing:
            self.cursor.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")

    def create_tables(self):
        self.cursor.execute('''CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY, username TEXT UNIQUE, password TEXT, role TEXT)''')
        self.cursor.execute('''CREATE TABLE IF NOT EXISTS products (id INTEGER PRIMARY KEY, code TEXT UNIQUE, name TEXT, buy_price REAL, sell_price REAL, stock INTEGER, description TEXT, min_stock INTEGER DEFAULT 3)''')
        self.cursor.execute('''CREATE TABLE IF NOT EXISTS customers (id INTEGER PRIMARY KEY, phone TEXT UNIQUE, name TEXT, points INTEGER DEFAULT 0)''')
        self.cursor.execute('''CREATE TABLE IF NOT EXISTS customer_notes (phone TEXT PRIMARY KEY, note TEXT, updated_at TEXT)''')
        self.cursor.execute('''CREATE TABLE IF NOT EXISTS sales (id INTEGER PRIMARY KEY, code TEXT, name TEXT, qty INTEGER, price REAL, total REAL, buy_cost REAL, date TEXT, time TEXT, user TEXT, customer_phone TEXT)''')
        self.cursor.execute('''CREATE TABLE IF NOT EXISTS expenses (id INTEGER PRIMARY KEY, desc TEXT, amount REAL, date TEXT, time TEXT, user TEXT)''')
        self.cursor.execute('''CREATE TABLE IF NOT EXISTS purchases (id INTEGER PRIMARY KEY, code TEXT, name TEXT, qty INTEGER, cost REAL, supplier TEXT, date TEXT, time TEXT, description TEXT)''')
        self._ensure_column("purchases", "funding_source", "TEXT DEFAULT 'صندوق المحل (نقدي)'")
        self._ensure_column("purchases", "funding_source", "TEXT DEFAULT 'صندوق المحل (نقدي)'")
        self.cursor.execute('''CREATE TABLE IF NOT EXISTS maintenance (id INTEGER PRIMARY KEY, device_name TEXT, repair_desc TEXT, client_name TEXT, client_phone TEXT, revenue REAL, internal_cost REAL DEFAULT 0, date TEXT, time TEXT, user TEXT)''')
        self.cursor.execute('''CREATE TABLE IF NOT EXISTS transfers (id INTEGER PRIMARY KEY, type TEXT, client_name TEXT, client_phone TEXT, amount REAL, commission REAL, reference TEXT, provider TEXT, date TEXT, time TEXT, user TEXT)''')
        self.cursor.execute('''CREATE TABLE IF NOT EXISTS suppliers (id INTEGER PRIMARY KEY, name TEXT, phone TEXT UNIQUE, address TEXT, balance REAL DEFAULT 0, notes TEXT)''')
        self.cursor.execute('''CREATE TABLE IF NOT EXISTS audit_logs (id INTEGER PRIMARY KEY, username TEXT, action TEXT, entity TEXT, details TEXT, date TEXT, time TEXT)''')
        self.cursor.execute('''CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT)''')
        self.cursor.execute('''CREATE TABLE IF NOT EXISTS maintenance_parts (id INTEGER PRIMARY KEY, part_name TEXT, phone_model TEXT, cost_price REAL, sell_price REAL, stock INTEGER)''')
        self.cursor.execute('''CREATE TABLE IF NOT EXISTS customer_debts (id INTEGER PRIMARY KEY, customer_phone TEXT, customer_name TEXT, total_debt REAL, paid_amount REAL, status TEXT, date TEXT, notes TEXT)''')
        self.cursor.execute('''CREATE TABLE IF NOT EXISTS supplier_debts (id INTEGER PRIMARY KEY, supplier_name TEXT, total_debt REAL, paid_amount REAL, status TEXT, date TEXT, notes TEXT)''')
        self._ensure_column("supplier_debts", "debt_reference", "TEXT")
        self.cursor.execute('''CREATE TABLE IF NOT EXISTS debt_payments (id INTEGER PRIMARY KEY, debt_id INTEGER, debt_type TEXT, amount REAL, date TEXT, time TEXT, notes TEXT)''')
        self.cursor.execute('''CREATE TABLE IF NOT EXISTS balance_reconciliations (
            id INTEGER PRIMARY KEY,
            from_date TEXT NOT NULL,
            to_date TEXT NOT NULL,
            opening_cash REAL NOT NULL DEFAULT 0,
            opening_visa REAL NOT NULL DEFAULT 0,
            opening_cliq REAL NOT NULL DEFAULT 0,
            opening_bank REAL NOT NULL DEFAULT 0,
            expected_cash REAL NOT NULL DEFAULT 0,
            actual_cash REAL NOT NULL DEFAULT 0,
            expected_visa REAL NOT NULL DEFAULT 0,
            actual_visa REAL NOT NULL DEFAULT 0,
            expected_cliq REAL NOT NULL DEFAULT 0,
            actual_cliq REAL NOT NULL DEFAULT 0,
            expected_bank REAL NOT NULL DEFAULT 0,
            actual_bank REAL NOT NULL DEFAULT 0,
            receivables_total REAL NOT NULL DEFAULT 0,
            payables_total REAL NOT NULL DEFAULT 0,
            cycle_locked INTEGER NOT NULL DEFAULT 0,
            notes TEXT,
            status TEXT NOT NULL DEFAULT 'saved',
            user TEXT,
            created_at TEXT
        )''')
        self.cursor.execute('''CREATE TABLE IF NOT EXISTS internal_transfers (
            id INTEGER PRIMARY KEY,
            source_acc TEXT NOT NULL,
            dest_acc TEXT NOT NULL,
            amount REAL NOT NULL,
            reference TEXT,
            date TEXT NOT NULL,
            time TEXT NOT NULL,
            notes TEXT,
            user TEXT
        )''')
        self.cursor.execute('''CREATE TABLE IF NOT EXISTS financial_cycles (
            id INTEGER PRIMARY KEY,
            from_date TEXT NOT NULL,
            to_date TEXT NOT NULL,
            cycle_type TEXT NOT NULL DEFAULT 'monthly_5_to_4',
            opening_cash REAL NOT NULL DEFAULT 0,
            opening_visa REAL NOT NULL DEFAULT 0,
            opening_cliq REAL NOT NULL DEFAULT 0,
            opening_bank REAL NOT NULL DEFAULT 0,
            receivables_balance REAL NOT NULL DEFAULT 0,
            payables_balance REAL NOT NULL DEFAULT 0,
            notes TEXT,
            locked INTEGER NOT NULL DEFAULT 1,
            user TEXT,
            created_at TEXT,
            UNIQUE(from_date, to_date)
        )''')
        self.cursor.execute('''CREATE TABLE IF NOT EXISTS financial_position_snapshots (
            id INTEGER PRIMARY KEY,
            snapshot_date TEXT NOT NULL,
            period_label TEXT,
            snapshot_type TEXT NOT NULL DEFAULT 'current',
            cash REAL NOT NULL DEFAULT 0,
            visa REAL NOT NULL DEFAULT 0,
            cliq REAL NOT NULL DEFAULT 0,
            bank REAL NOT NULL DEFAULT 0,
            inventory_value REAL NOT NULL DEFAULT 0,
            customer_receivables REAL NOT NULL DEFAULT 0,
            supplier_payables REAL NOT NULL DEFAULT 0,
            other_assets REAL NOT NULL DEFAULT 0,
            other_liabilities REAL NOT NULL DEFAULT 0,
            total_assets REAL NOT NULL DEFAULT 0,
            total_liabilities REAL NOT NULL DEFAULT 0,
            net_position REAL NOT NULL DEFAULT 0,
            notes TEXT,
            user TEXT,
            created_at TEXT
        )''')
        self._ensure_column("financial_position_snapshots", "snapshot_date", "TEXT")
        self._ensure_column("financial_position_snapshots", "period_label", "TEXT")
        self._ensure_column("financial_position_snapshots", "snapshot_type", "TEXT DEFAULT 'current'")
        self._ensure_column("financial_position_snapshots", "cash", "REAL DEFAULT 0")
        self._ensure_column("financial_position_snapshots", "visa", "REAL DEFAULT 0")
        self._ensure_column("financial_position_snapshots", "cliq", "REAL DEFAULT 0")
        self._ensure_column("financial_position_snapshots", "bank", "REAL DEFAULT 0")
        self._ensure_column("financial_position_snapshots", "inventory_value", "REAL DEFAULT 0")
        self._ensure_column("financial_position_snapshots", "customer_receivables", "REAL DEFAULT 0")
        self._ensure_column("financial_position_snapshots", "supplier_payables", "REAL DEFAULT 0")
        self._ensure_column("financial_position_snapshots", "other_assets", "REAL DEFAULT 0")
        self._ensure_column("financial_position_snapshots", "other_liabilities", "REAL DEFAULT 0")
        self._ensure_column("financial_position_snapshots", "total_assets", "REAL DEFAULT 0")
        self._ensure_column("financial_position_snapshots", "total_liabilities", "REAL DEFAULT 0")
        self._ensure_column("financial_position_snapshots", "net_position", "REAL DEFAULT 0")
        self._ensure_column("financial_position_snapshots", "notes", "TEXT")
        self._ensure_column("financial_position_snapshots", "user", "TEXT")
        self._ensure_column("financial_position_snapshots", "created_at", "TEXT")
        self._ensure_column("balance_reconciliations", "opening_cash", "REAL DEFAULT 0")
        self._ensure_column("balance_reconciliations", "opening_visa", "REAL DEFAULT 0")
        self._ensure_column("balance_reconciliations", "opening_cliq", "REAL DEFAULT 0")
        self._ensure_column("balance_reconciliations", "opening_bank", "REAL DEFAULT 0")
        self._ensure_column("expenses", "payment_source", "TEXT DEFAULT 'Cash'")
        self._ensure_column("expenses", "status", "TEXT DEFAULT 'paid'")
        self._ensure_column("debt_payments", "payment_source", "TEXT DEFAULT 'Cash'")
        self._ensure_column("balance_reconciliations", "receivables_total", "REAL DEFAULT 0")
        self._ensure_column("balance_reconciliations", "payables_total", "REAL DEFAULT 0")
        self._ensure_column("balance_reconciliations", "cycle_locked", "INTEGER DEFAULT 0")
        self._ensure_column("balance_reconciliations", "pdf_path", "TEXT")
        self._ensure_column("balance_reconciliations", "closed_at", "TEXT")
        self._ensure_column("balance_reconciliations", "closed_by", "TEXT")
        self._ensure_column("customer_debts", "last_payment_date", "TEXT")
        self._ensure_column("supplier_debts", "last_payment_date", "TEXT")

        # Migrate databases created by V57 without discarding existing records.
        self._ensure_column("sales", "payment_method", "TEXT DEFAULT 'Cash'")
        self._ensure_column("maintenance", "payment_method", "TEXT DEFAULT 'Cash'")
        self._ensure_column("transfers", "payment_method", "TEXT DEFAULT 'Cash'")
        self._ensure_column("expenses", "user", "TEXT")
        self._ensure_column("purchases", "supplier", "TEXT")
        self._ensure_column("purchases", "description", "TEXT")
        self._ensure_column("purchases", "user", "TEXT")
        self._ensure_column("products", "min_stock", "INTEGER DEFAULT 3")

        self.cursor.execute("INSERT OR REPLACE INTO users (id, username, password, role) VALUES (1, 'admin', 'Mk@262711', 'admin')")
        self.cursor.execute("INSERT OR IGNORE INTO users (id, username, password, role) VALUES (2, 'user', '123', 'employee')")
        default_settings = [
            ('shop_name', SHOP_NAME), ('phone', PHONE), ('location', LOCATION), ('currency', CURRENCY), ('reg_points', '20'),
            ('comm_limit1', '50'), ('comm_val1', '0.5'),
            ('comm_limit2', '100'), ('comm_val2', '1.0'),
            ('comm_val3', '1.5'),
            ('points_sale', '10'), ('points_maint', '5'), ('points_transfer', '2')
        ]
        for k, v in default_settings:
            self.cursor.execute("INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)", (k, v))
        self.cursor.execute("INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)", ('opening_balance', '0'))
        
        # Performance Indexing for Speed (V106)
        self.cursor.execute("CREATE INDEX IF NOT EXISTS idx_sales_date ON sales (date)")
        self.cursor.execute("CREATE INDEX IF NOT EXISTS idx_sales_phone ON sales (customer_phone)")
        self.cursor.execute("CREATE INDEX IF NOT EXISTS idx_maintenance_date ON maintenance (date)")
        self.cursor.execute("CREATE INDEX IF NOT EXISTS idx_maintenance_phone ON maintenance (client_phone)")
        self.cursor.execute("CREATE INDEX IF NOT EXISTS idx_transfers_date ON transfers (date)")
        self.cursor.execute("CREATE INDEX IF NOT EXISTS idx_transfers_phone ON transfers (client_phone)")
        self.cursor.execute("CREATE INDEX IF NOT EXISTS idx_expenses_date ON expenses (date)")
        self.cursor.execute("CREATE INDEX IF NOT EXISTS idx_purchases_date ON purchases (date)")
        self.cursor.execute("CREATE INDEX IF NOT EXISTS idx_products_code ON products (code)")
        self.cursor.execute("CREATE INDEX IF NOT EXISTS idx_customer_debts_phone ON customer_debts (customer_phone)")
        self.cursor.execute("CREATE INDEX IF NOT EXISTS idx_debt_payments_id ON debt_payments (debt_id, debt_type)")
        self.cursor.execute("CREATE INDEX IF NOT EXISTS idx_internal_transfers_date ON internal_transfers (date)")
        self.cursor.execute("CREATE INDEX IF NOT EXISTS idx_financial_cycles_period ON financial_cycles (from_date, to_date)")
        self.cursor.execute("CREATE INDEX IF NOT EXISTS idx_financial_position_date ON financial_position_snapshots (snapshot_date)")
        self.cursor.execute("CREATE INDEX IF NOT EXISTS idx_financial_position_type ON financial_position_snapshots (snapshot_type)")

        self.conn.commit()



    def log_action(self, username, action, entity="", details=""):
        now = datetime.datetime.now()
        self.cursor.execute("INSERT INTO audit_logs (username, action, entity, details, date, time) VALUES (?,?,?,?,?,?)", (username or "system", action, entity, details, now.strftime("%Y-%m-%d"), now.strftime("%H:%M:%S")))
        self.conn.commit()

class TrendCenterApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.db = Database()
        self.current_user = None
        self.current_role = None
        self.title(fix_arabic(SHOP_NAME, is_title=True))
        self.geometry("1350x950")
        
        # Windows Taskbar Icon Fix
        try:
            import ctypes
            myappid = f'trendcenter.pos.{APP_VERSION}' 
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(myappid)
        except:
            pass

        try:
            self.state("zoomed")
        except Exception:
            pass
            
        # UI Styles setup
        style = ttk.Style()
        style.theme_use("default")
        style.configure("Treeview", font=("Arial", 13, "bold"), rowheight=38, background=COLOR_SURFACE, fieldbackground=COLOR_SURFACE, foreground=COLOR_TEXT_DARK, borderwidth=0)
        style.configure("Treeview.Heading", font=("Arial", 14, "bold"), rowheight=40, background=COLOR_CRIMSON, foreground=COLOR_WHITE, relief="flat")
        style.map("Treeview", background=[('selected', COLOR_CRIMSON_SOFT)], foreground=[('selected', COLOR_TEXT_DARK)])
        
        # Icon loading - Refined for V118 Final Fix
        try:
            icon_ico = resource_path("icon.ico")
            icon_png = resource_path("icon.png")
            if os.path.exists(icon_ico):
                self.iconbitmap(icon_ico)
            if os.path.exists(icon_png):
                # Using standard tkinter PhotoImage for wm_iconphoto as it's more reliable for taskbar
                from tkinter import PhotoImage
                from PIL import ImageTk
                img_pil = Image.open(icon_png).resize((32, 32))
                icon_photo = ImageTk.PhotoImage(img_pil)
                self.wm_iconphoto(True, icon_photo)
                # Keep a reference to prevent garbage collection
                self._icon_ref = icon_photo
        except Exception as e:
            print(f"Icon error: {e}")
            
        self.show_login()

    def _set_icon_safe(self, path):
        # Deprecated in V115 as logic moved to __init__
        pass

    def clear_screen(self):
        for widget in self.winfo_children(): widget.destroy()

    def show_msg(self, title, message):
        # Fallback to native for better reliability if needed, but here we fix the custom one too
        msg_box = ctk.CTkToplevel(self)
        msg_box.title(fix_arabic(title, is_title=True))
        msg_box.geometry("450x300")
        msg_box.attributes("-topmost", True)
        msg_box.lift()
        msg_box.focus_force()
        msg_box.grab_set()
        # Disable the 'X' close button to force clicking 'OK'
        msg_box.protocol("WM_DELETE_WINDOW", lambda: None)
        
        frame = ctk.CTkFrame(msg_box, corner_radius=20, fg_color=COLOR_WHITE, border_color=COLOR_CRIMSON, border_width=2)
        frame.pack(expand=True, fill="both", padx=10, pady=10)
        ctk.CTkLabel(frame, text=fix_arabic(message, for_ui=True), font=FONT_BOLD, text_color=COLOR_TEXT_DARK, wraplength=400).pack(pady=40)
        ctk.CTkButton(frame, text=fix_arabic("موافق", for_ui=True), command=msg_box.destroy, font=FONT_BOLD, width=180, height=50, fg_color=COLOR_CRIMSON, hover_color=COLOR_CRIMSON_DARK).pack(pady=15)

    def log_action(self, action, entity="", details=""):
        try:
            self.db.log_action(self.current_user, action, entity, details)
        except sqlite3.Error:
            # Logging must not interrupt a sale or service transaction.
            pass

    def positive_number(self, value, field_name, allow_zero=False):
        try:
            number = float(str(value).strip().replace(",", "."))
        except (TypeError, ValueError):
            raise ValueError(f"{field_name} يجب أن يكون رقماً")
        if (number < 0) or (number == 0 and not allow_zero):
            raise ValueError(f"{field_name} يجب أن يكون أكبر من صفر")
        return number

    def positive_integer(self, value, field_name):
        number = self.positive_number(value, field_name)
        if int(number) != number:
            raise ValueError(f"{field_name} يجب أن يكون رقماً صحيحاً")
        return int(number)

    def date_filter(self, date_column, start, end):
        start, end = (start or "").strip(), (end or "").strip()
        if not start and not end:
            return "", []
        try:
            if start:
                datetime.datetime.strptime(start, "%Y-%m-%d")
            if end:
                datetime.datetime.strptime(end, "%Y-%m-%d")
            if start and end and start > end:
                raise ValueError("تاريخ البداية يجب أن يسبق تاريخ النهاية")
        except ValueError:
            raise ValueError("صيغة التاريخ الصحيحة هي YYYY-MM-DD")
        clauses, params = [], []
        if start:
            clauses.append(f"{date_column} >= ?"); params.append(start)
        if end:
            clauses.append(f"{date_column} <= ?"); params.append(end)
        return "WHERE " + " AND ".join(clauses), params

    def show_login(self):
        self.clear_screen()
        self.configure(fg_color="#4A0E0E") # Deep luxurious crimson background
        
        # Outer container for centering
        outer_frame = ctk.CTkFrame(self, fg_color="transparent")
        outer_frame.place(relx=0.5, rely=0.5, anchor="center")
        
        card = ctk.CTkFrame(outer_frame, width=480, height=540, corner_radius=24, fg_color=COLOR_WHITE, border_color="#E0E0E0", border_width=1)
        card.pack(padx=20, pady=20)
        card.pack_propagate(False)
        
        # Top banner inside card
        banner = ctk.CTkFrame(card, height=120, fg_color=COLOR_CRIMSON, corner_radius=20)
        banner.pack(fill="x", padx=10, pady=10)
        banner.pack_propagate(False)
        
        # Logo Integration
        try:
            logo_p = resource_path("icon.png")
            if os.path.exists(logo_p):
                logo_img = ctk.CTkImage(light_image=Image.open(logo_p), size=(80, 80))
                ctk.CTkLabel(banner, image=logo_img, text="").pack(side="right", padx=20)
        except:
            pass
        ctk.CTkLabel(banner, text=fix_arabic(SHOP_NAME, for_ui=True), font=("Arial", 26, "bold"), text_color=COLOR_WHITE).pack(side="right", padx=20, expand=True)
        ctk.CTkLabel(card, text=fix_arabic("نظام إدارة المبيعات والمستودعات الاحترافي", for_ui=True), font=("Arial", 13, "bold"), text_color="#757575").pack(pady=(15, 25))
        
        self.u_entry = ctk.CTkEntry(card, placeholder_text=fix_arabic("اسم المستخدم", for_ui=True), width=360, height=50, font=FONT_NORMAL_BOLD, justify="right", corner_radius=12, border_color="#BDBDBD")
        self.u_entry.pack(pady=10)
        
        self.p_entry = ctk.CTkEntry(card, placeholder_text=fix_arabic("كلمة المرور", for_ui=True), show="*", width=360, height=50, font=FONT_NORMAL_BOLD, justify="right", corner_radius=12, border_color="#BDBDBD")
        self.p_entry.pack(pady=10)
        
        ctk.CTkButton(card, text=fix_arabic("تسجيل الدخول", for_ui=True), command=self.login, width=360, font=FONT_BOLD, height=50, corner_radius=12, fg_color=COLOR_CRIMSON, hover_color=COLOR_CRIMSON_DARK).pack(pady=25)

    def login(self):
        u = self.u_entry.get().strip().lower(); p = self.p_entry.get().strip()
        self.db.cursor.execute("SELECT username, role FROM users WHERE username=? AND password=?", (u, p))
        res = self.db.cursor.fetchone()
        if res:
            self.current_user, self.current_role = res
            self.log_action("تسجيل دخول", "users", f"المستخدم: {u}")
            self.show_dashboard()
        else:
            self.show_msg("خطأ", "بيانات الدخول غير صحيحة")

    def show_dashboard(self):
        # Appearance-only shell redesign: all commands and data operations remain unchanged.
        self.clear_screen()
        self.configure(fg_color=COLOR_BG_LIGHT)

        # Persistent web-style right navigation rail.
        self.sidebar = ctk.CTkFrame(self, width=300, corner_radius=0, fg_color=COLOR_CRIMSON_DARK)
        self.sidebar.pack(side="right", fill="y")
        self.sidebar.pack_propagate(False)

        self.db.cursor.execute("SELECT value FROM settings WHERE key='shop_name'")
        s_name = self.db.cursor.fetchone()[0]
        brand = ctk.CTkFrame(self.sidebar, fg_color=COLOR_CRIMSON_DEEP, corner_radius=0, height=142)
        brand.pack(fill="x")
        brand.pack_propagate(False)
        try:
            logo_p = resource_path("icon.png")
            if os.path.exists(logo_p):
                self._sidebar_logo = ctk.CTkImage(light_image=Image.open(logo_p), size=(54, 54))
                ctk.CTkLabel(brand, image=self._sidebar_logo, text="").pack(pady=(18, 5))
        except Exception:
            pass
        ctk.CTkLabel(brand, text=fix_arabic(s_name, for_ui=True), font=("Arial", 16, "bold"), text_color=COLOR_WHITE, wraplength=260).pack(pady=(0, 3))
        role_caption = "واجهة المدير" if self.current_role == "admin" else "واجهة الموظف"
        ctk.CTkLabel(brand, text=fix_arabic(f"V130 • {role_caption}", for_ui=True), font=("Arial", 11, "bold"), text_color="#F4C6C8").pack()

        # Pinned bottom actions frame (commands unchanged).
        bottom_frame = ctk.CTkFrame(self.sidebar, fg_color=COLOR_CRIMSON_DEEP, corner_radius=0)
        bottom_frame.pack(side="bottom", fill="x", pady=0, padx=0)
        ctk.CTkLabel(bottom_frame, text=fix_arabic(f"المستخدم: {self.current_user or ''}", for_ui=True), font=("Arial", 12, "bold"), text_color="#F4C6C8").pack(pady=(12, 3))
        if self.current_role == "employee":
            ctk.CTkButton(bottom_frame, text=fix_arabic("تغيير كلمة السر", for_ui=True), fg_color="#245B9C", hover_color="#1B4779", command=self.change_own_password, font=FONT_BOLD, height=42, corner_radius=10).pack(fill="x", pady=5, padx=14)
        ctk.CTkButton(bottom_frame, text=fix_arabic("تسجيل خروج", for_ui=True), fg_color="#D77A1F", hover_color="#B85E12", command=self.show_login, font=FONT_BOLD, height=42, corner_radius=10).pack(fill="x", pady=5, padx=14)
        if self.current_role == "admin":
            ctk.CTkButton(bottom_frame, text=fix_arabic("إغلاق البرنامج", for_ui=True), fg_color="#B52B34", hover_color="#8E2028", command=self.quit, font=FONT_BOLD, height=42, corner_radius=10).pack(fill="x", pady=(5, 14), padx=14)

        # Professional grouped navigation. Access is role-specific; callbacks and business logic are unchanged.
        nav_title = ctk.CTkLabel(self.sidebar, text=fix_arabic("مساحة العمل", for_ui=True), font=("Arial", 12, "bold"), text_color="#F4C6C8")
        nav_title.pack(anchor="e", padx=22, pady=(18, 5))
        nav_scroll = ctk.CTkScrollableFrame(self.sidebar, fg_color="transparent", scrollbar_button_color=COLOR_CRIMSON, scrollbar_button_hover_color="#C44A52")
        nav_scroll.pack(side="top", fill="both", expand=True, padx=7, pady=(0, 7))

        # Small transparent service icons are loaded from nav_icons and kept referenced for Tk.
        self._nav_buttons = {}
        self._nav_icon_refs = {}
        icon_files = {
            "نقطة البيع": "sales.png",
            "قسم الصيانة": "maintenance.png",
            "حوالات وفواتير": "transfers.png",
            "استعلام نقاط الولاء": "loyalty.png",
            "نظام الولاء": "loyalty.png",
            "إدارة المخزون": "inventory.png",
            "المشتريات": "purchases.png",
            "إدارة قطع الصيانة": "parts.png",
            "إدارة العملاء": "customers.png",
            "إدارة الموردين": "suppliers.png",
            "إدارة الديون والذمم ⚖️": "debts.png",
            "لوحة التحكم والتحليلات": "analytics.png",
            "إدارة العمليات": "operations.png",
            "التقارير المتقدمة": "reports.png",
            "التقارير والأرباح": "reports.png",
            "التحويلات الداخلية": "transfers.png",
            "المصاريف": "debts.png",
            "سجل الرقابة": "audit.png",
            "إعدادات النظام": "settings.png",
            "مطابقة الأرصدة والسيولة": "debts.png",
            "تثبيت ومقارنة الوضع المالي": "financial_position.png",
        }
        def get_nav_icon(label):
            filename = icon_files.get(label)
            if not filename:
                return None
            try:
                icon_path = resource_path(os.path.join("nav_icons", filename))
                if not os.path.exists(icon_path):
                    return None
                icon = ctk.CTkImage(light_image=Image.open(icon_path), size=(27, 27))
                self._nav_icon_refs[label] = icon
                return icon
            except Exception:
                return None
        def set_active_nav(label):
            for button_label, button in self._nav_buttons.items():
                if button_label == label:
                    button.configure(fg_color=COLOR_CRIMSON, border_color="#F4C6C8")
                else:
                    button.configure(fg_color="#7E171D", border_color="#B84A50")

        def add_nav_group(title, entries):
            ctk.CTkLabel(nav_scroll, text=fix_arabic(title, for_ui=True), font=("Arial", 11, "bold"), text_color="#F4C6C8").pack(anchor="e", padx=14, pady=(12, 4))
            for label, callback in entries:
                nav_icon = get_nav_icon(label)
                button = ctk.CTkButton(
                    nav_scroll,
                    text=fix_arabic(label, for_ui=True),
                    image=nav_icon,
                    compound="right",
                    command=lambda name=label, action=callback: (set_active_nav(name), action()),
                    font=FONT_BOLD,
                    height=44,
                    corner_radius=10,
                    fg_color="#7E171D",
                    border_width=1,
                    border_color="#B84A50",
                    hover_color=COLOR_CRIMSON,
                    anchor="e"
                )
                button.pack(pady=3, padx=7, fill="x")
                self._nav_buttons[label] = button

        daily_operations = [("نقطة البيع", self.ui_pos), ("قسم الصيانة", self.ui_maintenance), ("حوالات وفواتير", self.ui_transfers)]
        if self.current_role == "employee":
            add_nav_group("العمليات اليومية", daily_operations)
            add_nav_group("الصيانة وخدمة العملاء", [("تسعيرة قطع الصيانة", self.ui_maintenance_parts), ("استعلام نقاط الولاء", self.ui_loyalty)])
        else:
            add_nav_group("العمليات اليومية", daily_operations)
            add_nav_group("المخزون والمشتريات", [("إدارة المخزون", self.ui_inventory), ("المشتريات", self.ui_purchases), ("إدارة قطع الصيانة", self.ui_maintenance_parts)])
            add_nav_group("العملاء والذمم", [("إدارة العملاء", self.ui_customers), ("إدارة الديون والذمم ⚖️", self.ui_debts), ("نظام الولاء", self.ui_loyalty)])
            add_nav_group("التقارير والإدارة", [("لوحة التحكم والتحليلات", self.ui_analytics), ("إدارة العمليات", self.ui_operations_management), ("التقارير المتقدمة", self.ui_advanced_reports), ("التقارير والأرباح", self.ui_reports), ("التحويلات الداخلية", self.ui_internal_transfers), ("مطابقة الأرصدة والسيولة", self.ui_balance_reconciliation), ("تثبيت ومقارنة الوضع المالي", self.ui_financial_position), ("المصاريف", self.ui_expenses), ("سجل الرقابة", self.ui_audit_logs), ("إعدادات النظام", self.ui_settings)])

        # Content shell: top bar plus a card-like scrollable workspace.
        self.content_shell = ctk.CTkFrame(self, fg_color=COLOR_BG_LIGHT, corner_radius=0)
        self.content_shell.pack(side="left", fill="both", expand=True)
        topbar = ctk.CTkFrame(self.content_shell, height=70, fg_color=COLOR_SURFACE, corner_radius=16, border_width=1, border_color=COLOR_BORDER)
        topbar.pack(fill="x", padx=22, pady=(18, 8))
        topbar.pack_propagate(False)
        ctk.CTkLabel(topbar, text=fix_arabic("Trend Center Jordan", for_ui=True), font=("Arial", 16, "bold"), text_color=COLOR_CRIMSON).pack(side="right", padx=22)
        ctk.CTkLabel(topbar, text=fix_arabic("مساحة تشغيل آمنة • بيانات SQLite المحلية", for_ui=True), font=("Arial", 12, "bold"), text_color=COLOR_TEXT_MUTED).pack(side="left", padx=22)

        self.main_view_scroll = ctk.CTkScrollableFrame(self.content_shell, corner_radius=18, fg_color=COLOR_SURFACE, border_width=1, border_color=COLOR_BORDER, scrollbar_button_color=COLOR_CRIMSON, scrollbar_button_hover_color=COLOR_CRIMSON_DARK)
        self.main_view_scroll.pack(side="left", fill="both", expand=True, padx=22, pady=(8, 20))
        
        # Optimize mousewheel scrolling smoothness for main scrollable view
        def _on_mouse_wheel(event):
            try:
                canvas = self.main_view_scroll._parent_canvas
                if event.delta:
                    canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
                elif event.num == 4:
                    canvas.yview_scroll(-1, "units")
                elif event.num == 5:
                    canvas.yview_scroll(1, "units")
            except Exception:
                pass

        def _bind_widget_recursive(widget):
            try:
                widget.bind("<MouseWheel>", _on_mouse_wheel, add="+")
                widget.bind("<Button-4>", _on_mouse_wheel, add="+")
                widget.bind("<Button-5>", _on_mouse_wheel, add="+")
            except Exception:
                pass
            for child in widget.winfo_children():
                _bind_widget_recursive(child)

        _bind_widget_recursive(self.main_view_scroll)

        self.main_view = self.main_view_scroll
        self.ui_pos()

    def change_own_password(self):
        if not self.current_user:
            return
        win = ctk.CTkToplevel(self)
        win.title(fix_arabic("تغيير كلمة السر", is_title=True))
        win.geometry("460x430")
        win.attributes("-topmost", True)
        win.grab_set()
        ctk.CTkLabel(win, text=fix_arabic("تغيير كلمة السر للمستخدم الحالي فقط", for_ui=True), font=FONT_BOLD, text_color=COLOR_CRIMSON).pack(pady=20)
        fields = {}
        for key, label in [("current", "كلمة السر الحالية"), ("new", "كلمة السر الجديدة"), ("confirm", "تأكيد كلمة السر الجديدة")]:
            ctk.CTkLabel(win, text=fix_arabic(label, for_ui=True), font=FONT_NORMAL_BOLD).pack(anchor="e", padx=30, pady=(8, 2))
            entry = ctk.CTkEntry(win, font=FONT_NORMAL_BOLD, justify="right", show="*", height=42)
            entry.pack(fill="x", padx=25)
            fields[key] = entry
        def save_password():
            current, new, confirm = (fields[k].get().strip() for k in ("current", "new", "confirm"))
            if not current or not new or not confirm:
                self.show_msg("تنبيه", "يرجى تعبئة جميع خانات كلمة السر")
                return
            if new != confirm:
                self.show_msg("خطأ", "تأكيد كلمة السر غير مطابق")
                return
            if len(new) < 3:
                self.show_msg("خطأ", "كلمة السر يجب أن تتكون من 3 رموز على الأقل")
                return
            try:
                row = self.db.cursor.execute("SELECT password FROM users WHERE username=?", (self.current_user,)).fetchone()
                if not row or row[0] != current:
                    self.show_msg("خطأ", "كلمة السر الحالية غير صحيحة")
                    return
                self.db.cursor.execute("UPDATE users SET password=? WHERE username=?", (new, self.current_user))
                self.db.conn.commit()
                self.log_action("تغيير كلمة السر", "users", f"المستخدم: {self.current_user}")
                win.destroy()
                self.show_msg("نجاح", "تم تغيير كلمة السر الخاصة بك فقط بنجاح")
            except sqlite3.Error as exc:
                self.db.conn.rollback()
                self.show_msg("تعذر تغيير كلمة السر", str(exc))
        ctk.CTkButton(win, text=fix_arabic("حفظ كلمة السر", for_ui=True), command=save_password, font=FONT_BOLD, fg_color=COLOR_CRIMSON, height=45).pack(fill="x", padx=25, pady=25)

    def create_header(self, text):
        # Appearance-only section header: existing callers and section logic are untouched.
        header = ctk.CTkFrame(self.main_view, height=78, fg_color=COLOR_CRIMSON, corner_radius=16)
        header.pack(fill="x", padx=18, pady=(0, 18))
        header.pack_propagate(False)
        ctk.CTkLabel(header, text=fix_arabic("V118 • مساحة العمل", for_ui=True), font=("Arial", 11, "bold"), text_color="#F4C6C8").pack(pady=(10, 0))
        ctk.CTkLabel(header, text=fix_arabic(text, for_ui=True), font=("Arial", 22, "bold"), text_color=COLOR_WHITE).pack(expand=True, pady=(0, 8))

    def lookup_customer_name(self, phone_entry, name_entry):
        phone = str(phone_entry.get()).strip()
        phone_entry.configure(border_color="#BDBDBD", border_width=1)
        
        if not phone or len(phone) < 3:
            self._last_alert_phone = None
            return

        # Smart Phone Normalization: Check both with and without leading zero
        p_alt = phone[1:] if phone.startswith('0') else '0' + phone
        
        self.db.cursor.execute("SELECT name FROM customers WHERE phone=? OR phone=?", (phone, p_alt))
        res = self.db.cursor.fetchone()
        if res:
            name_entry.delete(0, 'end')
            name_entry.insert(0, res[0])
            
            # Check for note using the same smart normalization
            self.db.cursor.execute("SELECT note FROM customer_notes WHERE phone=? OR phone=?", (phone, p_alt))
            note_res = self.db.cursor.fetchone()
            if note_res and note_res[0]:
                phone_entry.configure(border_color="#FF0000", border_width=2)
                # Trigger alert immediately for the matched phone
                self.check_customer_note(phone)
        else:
            self._last_alert_phone = None

    def check_customer_note(self, phone):
        ph = str(phone).strip()
        if not ph: return
        
        # Prevent showing the same alert multiple times for the same interaction
        if hasattr(self, "_last_alert_phone") and self._last_alert_phone == ph:
            return
            
        try:
            # Use smart normalization in check as well
            p_alt = ph[1:] if ph.startswith('0') else '0' + ph
            self.db.cursor.execute("SELECT note FROM customer_notes WHERE phone=? OR phone=?", (ph, p_alt))
            res = self.db.cursor.fetchone()
            if res and res[0]:
                self._last_alert_phone = ph
                note_content = res[0]
                # Aggressive alert: Native Windows MessageBox
                # For native Windows dialogs, we pass raw strings as Windows handles RTL/Arabic correctly.
                messagebox.showwarning(
                    str("تنبيه ملاحظة العميل"),
                    str(f"تنبيه مهم بخصوص العميل ({ph}):\n\n{note_content}")
                )
        except Exception:
            pass

    def ui_maintenance_parts(self):
        for w in self.main_view.winfo_children(): w.destroy()
        self.create_header("إدارة قطع الصيانة")
        top = ctk.CTkFrame(self.main_view, fg_color="transparent"); top.pack(fill="x", padx=20, pady=10)
        self.mp_search = ctk.CTkEntry(top, placeholder_text=fix_arabic("ابحث عن موديل الهاتف...", for_ui=True), height=45, justify="right", corner_radius=10, font=FONT_NORMAL_BOLD); self.mp_search.pack(side="right", padx=10, expand=True, fill="x")
        self.mp_search.bind("<KeyRelease>", lambda e: self.refresh_maintenance_parts(self.mp_search.get()))
        ctk.CTkButton(top, text=fix_arabic("بحث", for_ui=True), command=lambda: self.refresh_maintenance_parts(self.mp_search.get()), font=FONT_BOLD, width=100, height=45, fg_color=COLOR_CRIMSON).pack(side="right", padx=5)
        ctk.CTkButton(top, text=str("إدخال بيانات القطع 🔐"), command=self.open_parts_entry_manager, font=FONT_BOLD, height=45, fg_color="#2e7d32").pack(side="left", padx=5)
        self.mp_tree = ttk.Treeview(self.main_view, columns=("stock", "sell_price", "model", "part"), show="headings")
        for col, head in zip(self.mp_tree["columns"], ["المتبقي", "سعر البيع (شامل التركيب)", "موديل الهاتف", "بيان القطعة"]):
            self.mp_tree.heading(col, text=fix_arabic(head, for_ui=True)); self.mp_tree.column(col, anchor="center")
        self.mp_tree.pack(fill="both", expand=True, padx=25, pady=10)
        self.refresh_maintenance_parts()

    def refresh_maintenance_parts(self, query=None):
        for i in self.mp_tree.get_children(): self.mp_tree.delete(i)
        if query:
            self.db.cursor.execute("SELECT stock, sell_price, phone_model, part_name FROM maintenance_parts WHERE phone_model LIKE ? OR part_name LIKE ?", (f"%{query}%", f"%{query}%"))
        else:
            self.db.cursor.execute("SELECT stock, sell_price, phone_model, part_name FROM maintenance_parts")
        for r in self.db.cursor.fetchall():
            self.mp_tree.insert("", "end", values=(r[0], f"{float(r[1] or 0):.2f} {CURRENCY}", fix_arabic(r[2], for_ui=True), fix_arabic(r[3], for_ui=True)))

    def open_parts_entry_manager(self):
        if self.current_role == "employee":
            self.show_msg("صلاحيات مقيدة", "شاشة إدخال وتعديل تكاليف قطع الصيانة متاح للمدير فقط. يمكنك الاستعلام عن أسعار قطع الصيانة من الجدول مباشرة.")
            return
        # Admin password protection - Use raw strings for native input dialog to prevent mirroring
        pwd = ctk.CTkInputDialog(text=str("أدخل كلمة سر الإدارة للوصول:"), title=str("حماية البيانات")).get_input()
        if pwd != "Mk@262711":
            self.show_msg("خطأ", "كلمة السر غير صحيحة")
            return
            
        win = ctk.CTkToplevel(self); win.title(fix_arabic("إدارة بيانات قطع الصيانة", is_title=True)); win.geometry("600x750"); win.attributes("-topmost", True); win.grab_set()
        
        scroll = ctk.CTkScrollableFrame(win, fg_color="transparent"); scroll.pack(fill="both", expand=True, padx=10, pady=10)
        
        ctk.CTkLabel(scroll, text=fix_arabic("إضافة / تعديل قطعة صيانة", for_ui=True), font=FONT_BOLD, text_color=COLOR_CRIMSON).pack(pady=10)
        
        self.mp_e_part = ctk.CTkEntry(scroll, placeholder_text=fix_arabic("بيان القطعة (مثلاً: شاشة أصلية)", for_ui=True), height=45, justify="right", font=FONT_NORMAL_BOLD); self.mp_e_part.pack(fill="x", pady=5, padx=20)
        self.mp_e_model = ctk.CTkEntry(scroll, placeholder_text=fix_arabic("موديل الهاتف (مثلاً: iPhone 13 Pro)", for_ui=True), height=45, justify="right", font=FONT_NORMAL_BOLD); self.mp_e_model.pack(fill="x", pady=5, padx=20)
        self.mp_e_cost = ctk.CTkEntry(scroll, placeholder_text=fix_arabic("تكلفة القطعة", for_ui=True), height=45, justify="right", font=FONT_NORMAL_BOLD); self.mp_e_cost.pack(fill="x", pady=5, padx=20)
        self.mp_e_sell = ctk.CTkEntry(scroll, placeholder_text=fix_arabic("سعر البيع شامل التركيب", for_ui=True), height=45, justify="right", font=FONT_NORMAL_BOLD); self.mp_e_sell.pack(fill="x", pady=5, padx=20)
        self.mp_e_stock = ctk.CTkEntry(scroll, placeholder_text=fix_arabic("الكمية في المخزن", for_ui=True), height=45, justify="right", font=FONT_NORMAL_BOLD); self.mp_e_stock.pack(fill="x", pady=5, padx=20)
        
        def save_part():
            part, model = self.mp_e_part.get().strip(), self.mp_e_model.get().strip()
            try:
                cost = self.positive_number(self.mp_e_cost.get(), "التكلفة", allow_zero=True)
                sell = self.positive_number(self.mp_e_sell.get(), "سعر البيع", allow_zero=True)
                stock = self.positive_integer(self.mp_e_stock.get(), "الكمية")
                if not part or not model: raise ValueError("يرجى ملء جميع الحقول")
                
                if hasattr(self, "_editing_mp_id") and self._editing_mp_id:
                    self.db.cursor.execute("UPDATE maintenance_parts SET part_name=?, phone_model=?, cost_price=?, sell_price=?, stock=? WHERE id=?", (part, model, cost, sell, stock, self._editing_mp_id))
                    self.log_action("تعديل قطعة صيانة", "maintenance_parts", f"ID: {self._editing_mp_id}")
                    self._editing_mp_id = None
                    btn_save.configure(text=str("حفظ القطعة الجديدة"), fg_color="#2e7d32")
                else:
                    self.db.cursor.execute("INSERT INTO maintenance_parts (part_name, phone_model, cost_price, sell_price, stock) VALUES (?,?,?,?,?)", (part, model, cost, sell, stock))
                    self.log_action("إضافة قطعة صيانة", "maintenance_parts", f"{part} - {model}")
                
                self.db.conn.commit(); self.show_msg("نجاح", "تم الحفظ بنجاح")
                self.refresh_maintenance_parts(); refresh_mini()
                self.mp_e_part.delete(0, 'end'); self.mp_e_model.delete(0, 'end'); self.mp_e_cost.delete(0, 'end'); self.mp_e_sell.delete(0, 'end'); self.mp_e_stock.delete(0, 'end')
            except Exception as e: self.show_msg("خطأ", str(e))
        
        # Mini table to show existing for easy deletion/viewing
        ctk.CTkLabel(scroll, text=fix_arabic("القطع المسجلة حالياً (اضغط للحذف):", for_ui=True), font=FONT_NORMAL_BOLD).pack(pady=(20, 5))
        self.mp_mini_tree = ttk.Treeview(scroll, columns=("id", "model", "part"), show="headings", height=8)
        self.mp_mini_tree.heading("id", text="ID"); self.mp_mini_tree.heading("model", text=fix_arabic("الموديل", for_ui=True)); self.mp_mini_tree.heading("part", text=fix_arabic("القطعة", for_ui=True))
        self.mp_mini_tree.column("id", width=40); self.mp_mini_tree.pack(fill="x", padx=10)
        
        def refresh_mini():
            for i in self.mp_mini_tree.get_children(): self.mp_mini_tree.delete(i)
            self.db.cursor.execute("SELECT id, phone_model, part_name FROM maintenance_parts ORDER BY id DESC")
            for r in self.db.cursor.fetchall(): self.mp_mini_tree.insert("", "end", values=(r[0], fix_arabic(r[1], for_ui=True), fix_arabic(r[2], for_ui=True)))
        
        def load_for_edit():
            sel = self.mp_mini_tree.selection()
            if not sel: return
            pid = self.mp_mini_tree.item(sel[0])['values'][0]
            self.db.cursor.execute("SELECT part_name, phone_model, cost_price, sell_price, stock FROM maintenance_parts WHERE id=?", (pid,))
            r = self.db.cursor.fetchone()
            if r:
                self.mp_e_part.delete(0, 'end'); self.mp_e_part.insert(0, r[0])
                self.mp_e_model.delete(0, 'end'); self.mp_e_model.insert(0, r[1])
                self.mp_e_cost.delete(0, 'end'); self.mp_e_cost.insert(0, str(r[2]))
                self.mp_e_sell.delete(0, 'end'); self.mp_e_sell.insert(0, str(r[3]))
                self.mp_e_stock.delete(0, 'end'); self.mp_e_stock.insert(0, str(r[4]))
                self._editing_mp_id = pid
                btn_save.configure(text=str("حفظ التعديلات"), fg_color="#f57c00")

        ctk.CTkButton(scroll, text=str("تعديل القطعة المختارة"), command=load_for_edit, font=FONT_BOLD, fg_color="#f57c00", height=40).pack(pady=5, padx=20, fill="x")
        ctk.CTkButton(scroll, text=fix_arabic("حذف القطعة المختارة", for_ui=True), command=lambda: self.delete_record("maintenance_parts", self.mp_mini_tree, callback=lambda: (refresh_mini(), self.refresh_maintenance_parts()), id_index=0), font=FONT_BOLD, fg_color="#C62828", height=40).pack(pady=5, padx=20, fill="x")
        refresh_mini()
        self._editing_mp_id = None
        btn_save = ctk.CTkButton(scroll, text=fix_arabic("حفظ القطعة الجديدة", for_ui=True), command=save_part, font=FONT_BOLD, fg_color="#2e7d32", height=45)
        btn_save.pack(pady=20, padx=20, fill="x")

    def ui_pos(self):
        for w in self.main_view.winfo_children(): w.destroy()
        self.create_header("نقطة البيع")
        
        # Row 1: Customer details
        top = ctk.CTkFrame(self.main_view, fg_color="transparent"); top.pack(fill="x", padx=10, pady=5)
        ctk.CTkLabel(top, text=fix_arabic("هاتف العميل:", for_ui=True), font=FONT_BOLD, text_color=COLOR_CRIMSON).pack(side="right", padx=5)
        self.pos_cust_phone = ctk.CTkEntry(top, font=FONT_NORMAL_BOLD, width=150, justify="right", corner_radius=8); self.pos_cust_phone.pack(side="right", padx=5)
        self.pos_cust_phone.bind("<KeyRelease>", lambda e: self.lookup_customer_name(self.pos_cust_phone, self.pos_cust_name))
        ctk.CTkLabel(top, text=fix_arabic("الاسم:", for_ui=True), font=FONT_BOLD, text_color=COLOR_CRIMSON).pack(side="right", padx=5)
        self.pos_cust_name = ctk.CTkEntry(top, font=FONT_NORMAL_BOLD, width=150, justify="right", corner_radius=8); self.pos_cust_name.pack(side="right", padx=5)
        ctk.CTkLabel(top, text=fix_arabic("الدفع:", for_ui=True), font=FONT_BOLD, text_color=COLOR_CRIMSON).pack(side="right", padx=5)
        self.payment_method = ctk.CTkComboBox(top, values=["Cash", "Visa", "CLIQ", "Credit"], width=100, height=38, font=FONT_NORMAL_BOLD, justify="center")
        self.payment_method.pack(side="right", padx=5); self.payment_method.set("Cash")
        
        # Row 2: Barcode and Search by Name
        top2 = ctk.CTkFrame(self.main_view, fg_color="transparent"); top2.pack(fill="x", padx=10, pady=5)
        ctk.CTkButton(top2, text=fix_arabic("بحث بالاسم", for_ui=True), command=self.open_product_search_window, font=FONT_BOLD, width=110, fg_color="#1565C0", hover_color="#0D47A1", height=40).pack(side="right", padx=5)
        ctk.CTkLabel(top2, text=fix_arabic("الباركود:", for_ui=True), font=FONT_BOLD, text_color=COLOR_CRIMSON).pack(side="right", padx=5)
        self.code_entry = ctk.CTkEntry(top2, font=FONT_NORMAL_BOLD, width=220, height=40, justify="right", corner_radius=8); self.code_entry.pack(side="right", padx=5)
        self.code_entry.bind("<Return>", lambda e: self.add_to_cart())
        self.code_entry.focus_set()
        ctk.CTkButton(top2, text=fix_arabic("إضافة", for_ui=True), command=self.add_to_cart, font=FONT_BOLD, width=90, height=40, fg_color=COLOR_CRIMSON, hover_color=COLOR_CRIMSON_DARK).pack(side="right", padx=5)

        self.cart_tree = ttk.Treeview(self.main_view, columns=("total", "price", "qty", "name", "code"), show="headings")
        for col, head in zip(self.cart_tree["columns"], ["الإجمالي", "السعر", "الكمية", "الاسم", "الكود"]): self.cart_tree.heading(col, text=fix_arabic(head, for_ui=True))
        self.cart_tree.pack(fill="both", expand=True, padx=15, pady=10)
        
        act_btns = ctk.CTkFrame(self.main_view, fg_color="transparent")
        act_btns.pack(fill="x", padx=15, pady=5)
        ctk.CTkButton(act_btns, text=fix_arabic("خصم / تعديل السعر", for_ui=True), command=self.show_discount_ui, font=FONT_BOLD, fg_color="#f57c00", hover_color="#e64a19", height=40).pack(side="right", padx=5)
        ctk.CTkButton(act_btns, text=fix_arabic("حذف من السلة", for_ui=True), command=self.remove_from_cart, font=FONT_BOLD, fg_color="#d32f2f", hover_color="#b71c1c", height=40).pack(side="right", padx=5)

        bottom = ctk.CTkFrame(self.main_view, fg_color="transparent"); bottom.pack(fill="x", padx=20, pady=20)
        self.total_lbl = ctk.CTkLabel(bottom, text=fix_arabic(f"المجموع: 0.00 {CURRENCY}", for_ui=True), font=("Arial", 24, "bold"), text_color=COLOR_CRIMSON_DARK); self.total_lbl.pack(side="right")
        ctk.CTkButton(bottom, text=fix_arabic("إتمام العملية + فاتورة", for_ui=True), fg_color="#2e7d32", hover_color="#1b5e20", command=self.checkout, font=FONT_BOLD, height=60, width=250, corner_radius=12).pack(side="left")
        self.cart = []

    def open_product_search_window(self):
        sw = ctk.CTkToplevel(self)
        sw.title(fix_arabic("البحث عن منتج بالاسم", is_title=True))
        sw.geometry("600x450")
        sw.attributes("-topmost", True)
        sw.grab_set()
        
        f_search = ctk.CTkFrame(sw, fg_color="transparent")
        f_search.pack(fill="x", padx=15, pady=15)
        
        s_entry = ctk.CTkEntry(f_search, placeholder_text=fix_arabic("اكتب جزءاً من اسم المنتج...", for_ui=True), width=400, height=45, font=FONT_NORMAL_BOLD, justify="right")
        s_entry.pack(side="right", padx=5)
        s_entry.focus_set()
        
        # Results tree
        tree = ttk.Treeview(sw, columns=("stock", "price", "name", "code"), show="headings")
        for col, head in zip(tree["columns"], ["الكمية", "السعر", "اسم المنتج", "الكود"]):
            tree.heading(col, text=fix_arabic(head, for_ui=True))
        tree.pack(fill="both", expand=True, padx=15, pady=10)
        
        def run_search(event=None):
            for i in tree.get_children(): tree.delete(i)
            q = s_entry.get().strip()
            self.db.cursor.execute("SELECT code, name, sell_price, stock FROM products WHERE name LIKE ?", (f"%{q}%",))
            for r in self.db.cursor.fetchall():
                tree.insert("", "end", values=(r[3], f"{r[2]:.2f}", fix_arabic(r[1], for_ui=True), r[0]))
                
        s_entry.bind("<KeyRelease>", run_search)
        run_search() # load all initially
        
        def select_product(event=None):
            selected = tree.selection()
            if not selected: return
            vals = tree.item(selected[0])['values']
            code = vals[3]
            sw.destroy()
            self.code_entry.delete(0, 'end')
            self.code_entry.insert(0, str(code))
            self.add_to_cart()
            
        tree.bind("<Double-1>", select_product)
        ctk.CTkButton(sw, text=fix_arabic("إضافة للسلة", for_ui=True), command=select_product, font=FONT_BOLD, fg_color="#2e7d32", height=45, width=200).pack(pady=15)

    def add_to_cart(self):
        code = self.code_entry.get().strip()
        if not code:
            return
        self.db.cursor.execute("SELECT code, name, sell_price, buy_price, stock FROM products WHERE code=?", (code,))
        p = self.db.cursor.fetchone()
        if p:
            already = sum(item["qty"] for item in self.cart if item["code"] == p[0])
            if p[4] <= already:
                self.show_msg("تنبيه", "الكمية المطلوبة تتجاوز المخزون المتوفر")
                return
            self.cart.append({"code": p[0], "name": p[1], "price": float(p[2] or 0), "buy_cost": float(p[3] or 0), "qty": 1, "total": float(p[2] or 0)})
            self.refresh_cart(); self.code_entry.delete(0, "end"); self.code_entry.focus_set()
        else:
            self.show_msg("خطأ", "باركود المنتج غير موجود")

    def refresh_cart(self):
        for i in self.cart_tree.get_children(): self.cart_tree.delete(i)
        total = sum(item['total'] for item in self.cart)
        for item in self.cart: self.cart_tree.insert("", "end", values=(f"{item['total']:.2f}", f"{item['price']:.2f}", item['qty'], fix_arabic(item['name'], for_ui=True), item['code']))
        self.total_lbl.configure(text=fix_arabic(f"المجموع: {total:.2f} {CURRENCY}", for_ui=True))

    def remove_from_cart(self):
        selected = self.cart_tree.selection()
        if not selected: return
        idx = self.cart_tree.index(selected[0])
        self.cart.pop(idx); self.refresh_cart()

    def show_discount_ui(self):
        selected = self.cart_tree.selection()
        if not selected: return
        idx = self.cart_tree.index(selected[0])
        item = self.cart[idx]
        ds = ctk.CTkToplevel(self); ds.title(fix_arabic("تعديل السعر / خصم", is_title=True)); ds.geometry("400x300"); ds.attributes("-topmost", True); ds.grab_set()
        ctk.CTkLabel(ds, text=fix_arabic(f"تعديل سعر: {item['name']}", for_ui=True), font=FONT_BOLD, text_color=COLOR_CRIMSON).pack(pady=20)
        price_entry = ctk.CTkEntry(ds, placeholder_text=fix_arabic("السعر الجديد", for_ui=True), font=FONT_NORMAL_BOLD, justify="center", height=45); price_entry.pack(pady=10, padx=40, fill="x")
        price_entry.insert(0, str(item['price']))
        def apply():
            new_p = clean_float(price_entry.get())
            if new_p >= 0:
                self.cart[idx]['price'] = new_p
                self.cart[idx]['total'] = new_p * self.cart[idx]['qty']
                self.refresh_cart(); ds.destroy()
        ctk.CTkButton(ds, text=fix_arabic("تطبيق السعر", for_ui=True), command=apply, font=FONT_BOLD, fg_color="#f57c00", height=45).pack(pady=20)

    def get_or_create_customer(self, phone, name="عميل جديد"):
        if not phone:
            return None
        self.db.cursor.execute("SELECT phone, points, name FROM customers WHERE phone=?", (phone,))
        res = self.db.cursor.fetchone()
        if res:
            if name != "عميل جديد" and res[2] != name:
                self.db.cursor.execute("UPDATE customers SET name=? WHERE phone=?", (name, phone))
            return res
        self.db.cursor.execute("SELECT value FROM settings WHERE key='reg_points'")
        reg_points = int(clean_float(self.db.cursor.fetchone()[0] or 20))
        self.db.cursor.execute("INSERT INTO customers (phone, name, points) VALUES (?,?,?)", (phone, name, reg_points))
        self.show_msg("عميل جديد", f"تم تسجيل العميل بنجاح!\nتم منح العميل {reg_points} نقطة هدية مجانية.")
        return (phone, reg_points, name)

    def checkout(self):
        if not self.cart:
            self.show_msg("تنبيه", "السلة فارغة")
            return
        phone = self.pos_cust_phone.get().strip()
        name = self.pos_cust_name.get().strip() or "عميل جديد"
        payment = self.payment_method.get() if hasattr(self, "payment_method") else fix_arabic("نقدي", for_ui=True)
        total = sum(float(i["total"]) for i in self.cart)
        now = datetime.datetime.now()
        try:
            # Re-check stock at commit time, protecting against stale screens.
            if payment == "Credit" and not phone:
                raise ValueError("يجب إدخال رقم هاتف العميل للبيع الآجل (Credit)")
            
            if payment == "Credit":
                self.db.cursor.execute("INSERT INTO customer_debts (customer_phone, customer_name, total_debt, paid_amount, status, date, notes) VALUES (?,?,?,?,?,?,?)", 
                                       (phone, name, total, 0, 'غير مسدد', now.strftime("%Y-%m-%d"), f'بيع آجل - فاتورة POS'))
            
            for item in self.cart:
                row = self.db.cursor.execute("SELECT stock FROM products WHERE code=?", (item["code"],)).fetchone()
                if not row or int(row[0]) < int(item["qty"]):
                    raise ValueError(f"المخزون غير كافٍ للمنتج: {item['name']}")
            customer = self.get_or_create_customer(phone, name) if phone else None
            
            for item in self.cart:
                self.db.cursor.execute("UPDATE products SET stock = stock - ? WHERE code=?", (item["qty"], item["code"]))
                self.db.cursor.execute("INSERT INTO sales (code, name, qty, price, total, buy_cost, date, time, user, customer_phone, payment_method) VALUES (?,?,?,?,?,?,?,?,?,?,?)", 
                                       (item["code"], item["name"], item["qty"], item["price"], item["total"], item["buy_cost"] * item["qty"], now.strftime("%Y-%m-%d"), now.strftime("%H:%M:%S"), self.current_user, phone, payment))
            mult = int(clean_float(self.db.cursor.execute("SELECT value FROM settings WHERE key='points_sale'").fetchone()[0] or 10))
            points_earned = int(total * mult) if customer else 0
            if customer and points_earned:
                self.db.cursor.execute("UPDATE customers SET points = points + ? WHERE phone=?", (points_earned, phone))
            self.db.conn.commit()
            self.log_action("بيع", "sales", f"المبلغ: {total:.2f}; الدفع: {payment}; العميل: {phone or 'نقدي'}")
            self.generate_invoice(total, "SALE", {"points": points_earned, "phone": phone, "client": name, "payment": payment})
            self.cart = []; self.refresh_cart(); self.code_entry.focus_set()
        except (ValueError, sqlite3.Error) as exc:
            self.db.conn.rollback()
            self.show_msg("تعذر إتمام البيع", str(exc))

    def open_maintenance_part_picker(self):
        """Open a dialog to pick a part from maintenance_parts inventory by name/model and add its cost."""
        pw = ctk.CTkToplevel(self)
        pw.title(fix_arabic("اختيار قطعة صيانة من المخزون", is_title=True))
        pw.geometry("620x480")
        pw.attributes("-topmost", True)
        pw.grab_set()

        ctk.CTkLabel(pw, text=fix_arabic("اختر قطة الغيار المستعملة من المخزون لربطها بالصيانة:", for_ui=True), font=FONT_BOLD, text_color=COLOR_CRIMSON).pack(pady=10)
        
        tf = ctk.CTkFrame(pw, fg_color="transparent"); tf.pack(fill="both", expand=True, padx=15, pady=5)
        ptree = ttk.Treeview(tf, columns=("stock", "sell", "cost", "model", "name", "id"), show="headings")
        for col, head in zip(ptree["columns"], ["المخزون", "سعر البيع", "التكلفة", "موديل الهاتف", "اسم القطعة", "ID"]):
            ptree.heading(col, text=fix_arabic(head, for_ui=True))
        ptree.pack(side="right", fill="both", expand=True)

        scrollbar = ttk.Scrollbar(tf, orient="vertical", command=ptree.yview)
        scrollbar.pack(side="left", fill="y")
        ptree.configure(yscrollcommand=scrollbar.set)

        def load_parts():
            for i in ptree.get_children(): ptree.delete(i)
            try:
                self.db.cursor.execute("SELECT stock, sell_price, cost_price, phone_model, part_name, id FROM maintenance_parts WHERE stock > 0 ORDER BY part_name")
                for row in self.db.cursor.fetchall():
                    ptree.insert("", "end", values=(row[0], f"{row[1]:.2f}", f"{row[2]:.2f}", fix_arabic(row[3], for_ui=True), fix_arabic(row[4], for_ui=True), row[5]))
            except Exception:
                pass

        load_parts()

        def confirm_part():
            sel = ptree.selection()
            if not sel:
                self.show_msg("تنبيه", "يرجى اختيار قطعة صيانة من القائمة أولاً"); return
            vals = ptree.item(sel[0], "values")
            # vals: stock, sell, cost, model, name, id
            part_stock, part_cost, part_name, part_id = int(vals[0]), float(vals[2]), vals[4], int(vals[5])
            
            if part_stock <= 0:
                self.show_msg("تنبيه", "هذه القطعة نفدت من المخزون"); return

            # Update selected part ID and cost in maintenance UI
            self.m_selected_part_id = part_id
            self.m_cost_in.delete(0, 'end'); self.m_cost_in.insert(0, str(part_cost))
            self.m_part_lbl.configure(text=fix_arabic(f"القطعة المحددة: {part_name} (تكلفة: {part_cost})", for_ui=True), text_color="#2E7D32")
            pw.destroy()

        ctk.CTkButton(pw, text=fix_arabic("تثبيت القطعة المتاحة", for_ui=True), command=confirm_part, font=FONT_BOLD, fg_color=COLOR_CRIMSON, height=42, width=220).pack(pady=10)
        ptree.bind("<Double-1>", lambda e: confirm_part())

    def ui_maintenance(self):
        for w in self.main_view.winfo_children(): w.destroy()
        self.create_header("قسم الصيانة")
        self.m_selected_part_id = None

        f1 = ctk.CTkFrame(self.main_view, fg_color="transparent"); f1.pack(fill="x", padx=15, pady=5)
        self.m_phone = ctk.CTkEntry(f1, placeholder_text=fix_arabic("رقم الهاتف", for_ui=True), height=45, font=FONT_NORMAL_BOLD, justify="right", corner_radius=10); self.m_phone.pack(side="right", padx=5)
        self.m_phone.bind("<KeyRelease>", lambda e: self.lookup_customer_name(self.m_phone, self.m_client))
        self.m_client = ctk.CTkEntry(f1, placeholder_text=fix_arabic("اسم العميل", for_ui=True), height=45, font=FONT_NORMAL_BOLD, justify="right", corner_radius=10); self.m_client.pack(side="right", padx=5, expand=True, fill="x")
        self.m_device = ctk.CTkEntry(f1, placeholder_text=fix_arabic("الجهاز", for_ui=True), height=45, font=FONT_NORMAL_BOLD, justify="right", corner_radius=10); self.m_device.pack(side="right", padx=5)
        
        f2 = ctk.CTkFrame(self.main_view, fg_color="transparent"); f2.pack(fill="x", padx=15, pady=5)
        self.m_desc = ctk.CTkEntry(f2, placeholder_text=fix_arabic("وصف الإصلاح", for_ui=True), height=45, font=FONT_NORMAL_BOLD, justify="right", corner_radius=10); self.m_desc.pack(side="right", padx=5, expand=True, fill="x")
        self.m_rev = ctk.CTkEntry(f2, placeholder_text=fix_arabic("المبلغ", for_ui=True), height=45, font=FONT_NORMAL_BOLD, width=120, justify="right", corner_radius=10); self.m_rev.pack(side="right", padx=5)
        ctk.CTkLabel(f2, text=fix_arabic("الدفع:", for_ui=True), font=FONT_BOLD, text_color=COLOR_CRIMSON).pack(side="right", padx=5)
        self.m_pay = ctk.CTkComboBox(f2, values=["Cash", "Visa", "CLIQ", "Credit"], width=100, height=45, font=FONT_NORMAL_BOLD, justify="center")
        self.m_pay.pack(side="right", padx=5); self.m_pay.set("Cash")
        ctk.CTkButton(f2, text=fix_arabic("تسجيل صيانة + فاتورة", for_ui=True), fg_color=COLOR_CRIMSON, hover_color=COLOR_CRIMSON_DARK, command=self.add_maintenance, font=FONT_BOLD, height=45, corner_radius=10).pack(side="right", padx=5)
        
        # إطار إدارة تكلفة وقطع الصيانة يُنشأ للمدير فقط حتى لا يترك مساحة فارغة للموظف.
        if self.current_role == "admin":
            admin_f = ctk.CTkFrame(self.main_view, fg_color="#E3F2FD", corner_radius=10)
            admin_f.pack(fill="x", padx=15, pady=5)
            ctk.CTkButton(admin_f, text=fix_arabic("حذف", for_ui=True), command=lambda: self.delete_record("maintenance", self.m_tree), font=FONT_BOLD, width=90, fg_color="#c62828").pack(side="left", padx=5)
            ctk.CTkButton(admin_f, text=fix_arabic("تعديل", for_ui=True), command=lambda: self.edit_record_ui("maintenance", self.m_tree), font=FONT_BOLD, width=90, fg_color="#1565C0").pack(side="left", padx=5)
            ctk.CTkButton(admin_f, text=fix_arabic("اختيار قطعة من السجل", for_ui=True), command=self.open_maintenance_part_picker, font=FONT_BOLD, width=160, fg_color="#2E7D32", hover_color="#1B5E20").pack(side="right", padx=8)
            self.m_part_lbl = ctk.CTkLabel(admin_f, text=fix_arabic("لم يتم اختيار قطعة", for_ui=True), font=FONT_NORMAL_BOLD, text_color="#555555")
            self.m_part_lbl.pack(side="right", padx=5)
            ctk.CTkLabel(admin_f, text=fix_arabic("تكلفة القطعة:", for_ui=True), font=FONT_BOLD, text_color=COLOR_CRIMSON_DARK).pack(side="right", padx=10)
            self.m_cost_in = ctk.CTkEntry(admin_f, placeholder_text=fix_arabic("التكلفة", for_ui=True), width=90, justify="right")
            self.m_cost_in.pack(side="right", padx=5)
            ctk.CTkButton(admin_f, text=fix_arabic("ربط القطعة بالصيانة", for_ui=True), command=self.update_m_cost, font=FONT_BOLD, width=140, fg_color=COLOR_CRIMSON_DARK).pack(side="right", padx=10)

        # Hidden or fallback ID selection for compatibility with existing cost update logic
        self.m_id_sel = None

        if self.current_role == "admin":
            maintenance_columns = ("cost", "revenue", "desc", "phone", "client", "id")
            maintenance_heads = ["تكلفة القطع", "المبلغ", "الوصف", "الهاتف", "العميل", "ID"]
        else:
            maintenance_columns = ("revenue", "desc", "phone", "client", "id")
            maintenance_heads = ["المبلغ", "الوصف", "الهاتف", "العميل", "ID"]
        self.m_tree = ttk.Treeview(self.main_view, columns=maintenance_columns, show="headings")
        for col, head in zip(self.m_tree["columns"], maintenance_heads): self.m_tree.heading(col, text=fix_arabic(head, for_ui=True))
        self.m_tree.pack(fill="both", expand=True, padx=15, pady=10)
        self.refresh_maintenance_tree()
    def refresh_maintenance_tree(self):
        for i in self.m_tree.get_children(): self.m_tree.delete(i)
        self.db.cursor.execute("SELECT internal_cost, revenue, repair_desc, client_phone, client_name, id FROM maintenance ORDER BY id DESC")
        for r in self.db.cursor.fetchall():
            if self.current_role == "admin":
                values = (r[0], r[1], fix_arabic(r[2], for_ui=True), r[3], fix_arabic(r[4], for_ui=True), r[5])
            else:
                values = (r[1], fix_arabic(r[2], for_ui=True), r[3], fix_arabic(r[4], for_ui=True), r[5])
            self.m_tree.insert("", "end", values=values)


    def update_m_cost(self):
        """Link selected maintenance part or manual cost to the latest or selected maintenance record, decrementing part stock."""
        cost_str = self.m_cost_in.get().strip()
        if not cost_str:
            self.show_msg("تنبيه", "يرجى تحديد تكلفة القطعة أولاً"); return
        try:
            cost_val = float(clean_float(cost_str))
            # Get latest maintenance record ID if m_id_sel is None or empty
            m_id = None
            if hasattr(self, "m_id_sel") and self.m_id_sel is not None:
                try:
                    m_id = int(self.m_id_sel.get().strip())
                except:
                    pass
            if not m_id:
                row = self.db.cursor.execute("SELECT id FROM maintenance ORDER BY id DESC LIMIT 1").fetchone()
                if not row:
                    self.show_msg("تنبيه", "لا توجد عمليات صيانة مسجلة لتحديث تكلفتها"); return
                m_id = row[0]

            # Decrement part stock if a part was selected from inventory
            if getattr(self, "m_selected_part_id", None):
                part_id = self.m_selected_part_id
                part_row = self.db.cursor.execute("SELECT stock, part_name FROM maintenance_parts WHERE id=?", (part_id,)).fetchone()
                if part_row:
                    current_stock, p_name = part_row[0], part_row[1]
                    if current_stock <= 0:
                        self.show_msg("تنبيه", f"القطعة ({p_name}) نفدت من المخزون ولا يمكن خصمها"); return
                    self.db.cursor.execute("UPDATE maintenance_parts SET stock = stock - 1 WHERE id=?", (part_id,))
                    self.log_action("استهلاك قطعة صيانة", "maintenance_parts", f"القطعة: {p_name} (ID: {part_id}); صيانة ID: {m_id}")

            self.db.cursor.execute("UPDATE maintenance SET internal_cost = ? WHERE id = ?", (cost_val, m_id))
            self.db.conn.commit()
            self.show_msg("نجاح", f"تم ربط تكلفة القطعة ({cost_val}) بصيانة رقم #{m_id} وخصمها من مخزون القطع بنجاح")
            self.m_selected_part_id = None
            if hasattr(self, "m_part_lbl"):
                self.m_part_lbl.configure(text=fix_arabic("تم الربط والخصم بنجاح", for_ui=True), text_color="#2E7D32")
            self.refresh_maintenance_tree()
        except (ValueError, sqlite3.Error) as exc:
            self.db.conn.rollback()
            self.show_msg("تعذر ربط القطعة", str(exc))

    def add_maintenance(self):
        c, ph, d, ds, r_raw = self.m_client.get().strip(), self.m_phone.get().strip(), self.m_device.get().strip(), self.m_desc.get().strip(), self.m_rev.get().strip()
        payment = self.m_pay.get()
        if not all([c, ph, d, ds, r_raw]):
            self.show_msg("تنبيه", "يرجى تعبئة اسم العميل والهاتف والجهاز ووصف الإصلاح والمبلغ")
            return
        try:
            rev = self.positive_number(r_raw, "مبلغ الصيانة")
            now = datetime.datetime.now()
            self.get_or_create_customer(ph, c)
            mult = int(clean_float(self.db.cursor.execute("SELECT value FROM settings WHERE key='points_maint'").fetchone()[0] or 5))
            points_earned = mult
            if ph:
                self.db.cursor.execute("UPDATE customers SET points = points + ? WHERE phone=?", (points_earned, ph))
            if payment == "Credit":
                self.db.cursor.execute("INSERT INTO customer_debts (customer_phone, customer_name, total_debt, paid_amount, status, date, notes) VALUES (?,?,?,?,?,?,?)", 
                                       (ph, c, rev, 0, 'غير مسدد', now.strftime("%Y-%m-%d"), f'صيانة آجلة - {d}'))
            
            self.db.cursor.execute("INSERT INTO maintenance (device_name, repair_desc, client_name, client_phone, revenue, payment_method, date, time, user) VALUES (?,?,?,?,?,?,?,?,?)", (d, ds, c, ph, rev, payment, now.strftime("%Y-%m-%d"), now.strftime("%H:%M:%S"), self.current_user))
            self.db.conn.commit()
            self.log_action("تسجيل صيانة", "maintenance", f"العميل: {c}; المبلغ: {rev:.2f}; الدفع: {payment}")
            self.generate_invoice(rev, "MAINTENANCE", {"client": c, "device": d, "desc": ds, "phone": ph, "points": points_earned, "payment": payment})
            self.ui_maintenance()
        except (ValueError, sqlite3.Error) as exc:
            self.db.conn.rollback(); self.show_msg("تعذر تسجيل الصيانة", str(exc))

    def ui_transfers(self):
        for w in self.main_view.winfo_children(): w.destroy()
        self.create_header("الحوالات والفواتير")
        f = ctk.CTkFrame(self.main_view, fg_color="transparent"); f.pack(fill="x", padx=15, pady=5)
        self.t_type_raws = ["خروج حوالة", "دخول حوالة", "دفع فاتورة"]
        self.t_type = ctk.CTkOptionMenu(f, values=[fix_arabic(x, for_ui=True) for x in self.t_type_raws], font=FONT_BOLD, width=180, fg_color=COLOR_CRIMSON); self.t_type.pack(side="right", padx=5)
        self.t_phone = ctk.CTkEntry(f, placeholder_text=fix_arabic("الهاتف", for_ui=True), height=40, justify="right"); self.t_phone.pack(side="right", padx=5)
        self.t_phone.bind("<KeyRelease>", lambda e: self.lookup_customer_name(self.t_phone, self.t_client))
        self.t_client = ctk.CTkEntry(f, placeholder_text=fix_arabic("اسم العميل (الاسم الأول ثم العائلة)", for_ui=True), height=40, justify="right", font=FONT_NORMAL_BOLD); self.t_client.pack(side="right", padx=5, expand=True, fill="x")
        f2 = ctk.CTkFrame(self.main_view, fg_color="transparent"); f2.pack(fill="x", padx=15, pady=5)
        self.t_amt = ctk.CTkEntry(f2, placeholder_text=fix_arabic("القيمة", for_ui=True), height=40, justify="right"); self.t_amt.pack(side="right", padx=5)
        self.t_amt.bind("<KeyRelease>", self.calc_commission)
        self.t_comm = ctk.CTkEntry(f2, placeholder_text=fix_arabic("العمولة", for_ui=True), width=100, height=40, justify="right"); self.t_comm.pack(side="right", padx=5)
        self.t_ref = ctk.CTkEntry(f2, placeholder_text=fix_arabic("المرجع", for_ui=True), height=40, justify="right"); self.t_ref.pack(side="right", padx=5)
        ctk.CTkLabel(f2, text=fix_arabic("الدفع:", for_ui=True), font=FONT_BOLD, text_color=COLOR_CRIMSON).pack(side="right", padx=5)
        self.t_pay = ctk.CTkComboBox(f2, values=["Cash", "Visa", "CLIQ"], width=90, height=38, font=FONT_NORMAL_BOLD, justify="center")
        self.t_pay.pack(side="right", padx=5); self.t_pay.set("Cash")
        ctk.CTkButton(f2, text=fix_arabic("تسجيل + فاتورة", for_ui=True), fg_color="#2e7d32", command=self.add_transfer, font=FONT_BOLD, height=40).pack(side="right", padx=5)
        if self.current_role == "admin":
            ctk.CTkButton(f2, text=fix_arabic("حذف", for_ui=True), command=lambda: self.delete_record("transfers", self.t_tree), font=FONT_BOLD, height=40, fg_color="#c62828").pack(side="left", padx=5)
            ctk.CTkButton(f2, text=fix_arabic("تعديل", for_ui=True), command=lambda: self.edit_record_ui("transfers", self.t_tree), font=FONT_BOLD, height=40, fg_color="#1565C0").pack(side="left", padx=5)
        self.t_tree = ttk.Treeview(self.main_view, columns=("comm", "amt", "ref", "client", "type", "id"), show="headings")
        for col, head in zip(self.t_tree["columns"], ["العمولة", "المبلغ", "المرجع", "العميل", "النوع", "ID"]): self.t_tree.heading(col, text=fix_arabic(head, for_ui=True))
        self.t_tree.pack(fill="both", expand=True, padx=15, pady=10)
        self.refresh_transfers_tree()

    def refresh_transfers_tree(self):
        for i in self.t_tree.get_children(): self.t_tree.delete(i)
        self.db.cursor.execute("SELECT commission, amount, reference, client_name, type, id FROM transfers ORDER BY id DESC")
        [self.t_tree.insert("", "end", values=(r[0], r[1], r[2], fix_arabic(r[3], for_ui=True), fix_arabic(r[4], for_ui=True), r[5])) for r in self.db.cursor.fetchall()]

    def calc_commission(self, event=None):
        try:
            amt = clean_float(self.t_amt.get())
            # Fetch settings
            s = {k: v for k, v in self.db.cursor.execute("SELECT key, value FROM settings WHERE key LIKE 'comm_%'").fetchall()}
            l1 = float(s.get('comm_limit1', 50))
            v1 = float(s.get('comm_val1', 0.5))
            l2 = float(s.get('comm_limit2', 100))
            v2 = float(s.get('comm_val2', 1.0))
            v3 = float(s.get('comm_val3', 1.5))
            
            comm = v1 if amt < l1 else (v2 if amt <= l2 else v3)
            self.t_comm.delete(0, 'end'); self.t_comm.insert(0, str(comm))
        except: pass

    def add_transfer(self):
        t_ui = self.t_type.get()
        t = next((raw for raw in self.t_type_raws if fix_arabic(raw, for_ui=True) == t_ui), "خروج حوالة")
        c, ph, a_raw, cm_raw, r = self.t_client.get().strip(), self.t_phone.get().strip(), self.t_amt.get().strip(), self.t_comm.get().strip(), self.t_ref.get().strip()
        payment = self.t_pay.get()
        if not c or not a_raw:
            self.show_msg("تنبيه", "يرجى إدخال اسم العميل وقيمة العملية")
            return
        try:
            amt = self.positive_number(a_raw, "قيمة العملية")
            comm = self.positive_number(cm_raw, "العمولة", allow_zero=True)
            now = datetime.datetime.now()
            self.get_or_create_customer(ph, c)
            mult = int(clean_float(self.db.cursor.execute("SELECT value FROM settings WHERE key='points_transfer'").fetchone()[0] or 2))
            points_earned = mult
            if ph:
                self.db.cursor.execute("UPDATE customers SET points = points + ? WHERE phone=?", (points_earned, ph))
            self.db.cursor.execute("INSERT INTO transfers (type, client_name, client_phone, amount, commission, reference, payment_method, date, time, user) VALUES (?,?,?,?,?,?,?,?,?,?)", (t, c, ph, amt, comm, r, payment, now.strftime("%Y-%m-%d"), now.strftime("%H:%M:%S"), self.current_user))
            self.db.conn.commit()
            self.log_action("تسجيل حوالة/فاتورة", "transfers", f"النوع: {t}; المبلغ: {amt:.2f}; العميل: {c}; الدفع: {payment}")
            
            # User rules for transfer invoice totals:
            # - دخول حوالة (Receive to Send): Invoice type = "ارسال حوالة", Total = amount + commission
            # - خروج حوالة (Pay out Received): Invoice type = "استلام حوالة", Total = amount - commission
            # - دفع فاتورة (Bill Payment): Invoice type = "دفع فاتورة", Total = amount + commission
            if t == "دخول حوالة":
                inv_total = amt + comm
            elif t == "خروج حوالة":
                inv_total = amt - comm
            else:
                inv_total = amt + comm
                
            self.generate_invoice(inv_total, "TRANSFER", {"client": c, "type": t, "ref": r, "phone": ph, "points": points_earned, "payment": payment})
            self.ui_transfers()
        except (ValueError, sqlite3.Error) as exc:
            self.db.conn.rollback(); self.show_msg("تعذر تسجيل العملية", str(exc))

    def delete_record(self, table, tree, callback=None, id_index=-1):
        selected = tree.selection()
        if not selected:
            self.show_msg("تنبيه", "حدد سجلاً أولاً")
            return
        item = tree.item(selected[0]); rid = item['values'][id_index]
        if messagebox.askyesno(str("تأكيد الحذف"), str("هل تريد حذف السجل؟")):
            try:
                self.db.cursor.execute(f"DELETE FROM {table} WHERE id=?", (rid,))
                self.db.conn.commit()
                self.log_action("حذف سجل", table, f"المعرف: {rid}")
                self.show_msg("نجاح", "تم الحذف")
                if callback: callback()
                elif table == "transfers": self.refresh_transfers_tree()
                elif table == "maintenance": self.refresh_maintenance_tree()
            except Exception as exc:
                self.db.conn.rollback(); self.show_msg("تعذر الحذف", str(exc))

    def edit_record_ui(self, table, tree):
        selected = tree.selection()
        if not selected: return
        item = tree.item(selected[0]); vals = item['values']; rid = vals[-1]
        ed = ctk.CTkToplevel(self); ed.title(fix_arabic("تعديل", is_title=True)); ed.geometry("400x500"); ed.attributes("-topmost", True); ed.grab_set()
        if table == "maintenance":
            e1 = ctk.CTkEntry(ed, justify="right"); e1.insert(0, vals[4]); e1.pack(pady=10, padx=20, fill="x")
            e2 = ctk.CTkEntry(ed, justify="right"); e2.insert(0, vals[2]); e2.pack(pady=10, padx=20, fill="x")
            e3 = ctk.CTkEntry(ed, justify="right"); e3.insert(0, vals[1]); e3.pack(pady=10, padx=20, fill="x")
            def save():
                try:
                    revenue = self.positive_number(e3.get(), "المبلغ")
                    self.db.cursor.execute("UPDATE maintenance SET client_name=?, repair_desc=?, revenue=? WHERE id=?", (e1.get().strip(), e2.get().strip(), revenue, rid))
                    self.db.conn.commit(); self.log_action("تعديل سجل", table, f"المعرف: {rid}"); ed.destroy(); self.refresh_maintenance_tree()
                except (ValueError, sqlite3.Error) as exc:
                    self.db.conn.rollback(); self.show_msg("تعذر الحفظ", str(exc))
        elif table == "transfers":
            e1 = ctk.CTkEntry(ed, justify="right"); e1.insert(0, vals[3]); e1.pack(pady=10, padx=20, fill="x")
            e2 = ctk.CTkEntry(ed, justify="right"); e2.insert(0, vals[1]); e2.pack(pady=10, padx=20, fill="x")
            def save():
                try:
                    amount = self.positive_number(e2.get(), "المبلغ")
                    self.db.cursor.execute("UPDATE transfers SET client_name=?, amount=? WHERE id=?", (e1.get().strip(), amount, rid))
                    self.db.conn.commit(); self.log_action("تعديل سجل", table, f"المعرف: {rid}"); ed.destroy(); self.refresh_transfers_tree()
                except (ValueError, sqlite3.Error) as exc:
                    self.db.conn.rollback(); self.show_msg("تعذر الحفظ", str(exc))
        ctk.CTkButton(ed, text=fix_arabic("حفظ", for_ui=True), command=save, fg_color=COLOR_CRIMSON).pack(pady=20)

    def ui_loyalty(self):
        for w in self.main_view.winfo_children(): w.destroy()
        self.create_header("نظام الولاء")
        f = ctk.CTkFrame(self.main_view, fg_color="transparent"); f.pack(fill="x", padx=20, pady=20)
        self.l_phone = ctk.CTkEntry(f, placeholder_text=fix_arabic("رقم الهاتف", for_ui=True), height=50, justify="right"); self.l_phone.pack(side="right", padx=10, expand=True, fill="x")
        ctk.CTkButton(f, text=fix_arabic("بحث", for_ui=True), command=self.search_loyalty, font=FONT_BOLD, height=50, fg_color=COLOR_CRIMSON).pack(side="right", padx=10)
        self.l_info = ctk.CTkLabel(self.main_view, text="", font=FONT_BOLD, text_color=COLOR_CRIMSON_DARK); self.l_info.pack(pady=20)
        
        if self.current_role in ("admin", "employee"):
            redeem_frame = ctk.CTkFrame(self.main_view, fg_color="#FFF9C4", corner_radius=20); redeem_frame.pack(pady=10, padx=50, fill="x")
            ctk.CTkLabel(redeem_frame, text=fix_arabic("النقاط للاستبدال:", for_ui=True), font=FONT_BOLD, text_color=COLOR_TEXT_DARK).pack(side="right", padx=20, pady=25)
            self.l_redeem_amt = ctk.CTkEntry(redeem_frame, placeholder_text="0", width=120, height=50, justify="center", font=FONT_BOLD); self.l_redeem_amt.pack(side="right", padx=10, pady=25)
            ctk.CTkButton(redeem_frame, text=fix_arabic("استبدال النقاط", for_ui=True), fg_color="#F57F17", command=self.redeem_points, font=FONT_BOLD, height=50, width=150).pack(side="right", padx=20)

    def search_loyalty(self):
        ph = self.l_phone.get().strip()
        self.db.cursor.execute("SELECT name, points FROM customers WHERE phone=?", (ph,))
        res = self.db.cursor.fetchone()
        if res: self.l_info.configure(text=fix_arabic(f"العميل: {res[0]}  |  رصيد النقاط: {res[1]} نقطة", for_ui=True))
        else: self.show_msg("تنبيه", "رقم الهاتف غير مسجل في نظام العملاء")

    def redeem_points(self):
        if self.current_role not in ("admin", "employee"):
            return
        ph = self.l_phone.get().strip()
        try:
            amt = self.positive_integer(self.l_redeem_amt.get(), "عدد النقاط")
            self.db.cursor.execute("SELECT points FROM customers WHERE phone=?", (ph,))
            res = self.db.cursor.fetchone()
            if not res or res[0] < amt:
                raise ValueError("رصيد النقاط غير كافٍ")
            self.db.cursor.execute("UPDATE customers SET points = points - ? WHERE phone=?", (amt, ph))
            self.db.conn.commit(); self.log_action("استبدال نقاط", "customers", f"الهاتف: {ph}; النقاط: {amt}"); self.show_msg("نجاح", "تم استبدال النقاط بنجاح"); self.search_loyalty()
        except (ValueError, sqlite3.Error) as exc:
            self.db.conn.rollback(); self.show_msg("تعذر الاستبدال", str(exc))

    def ui_inventory(self):
        for w in self.main_view.winfo_children(): w.destroy()
        self.create_header("إدارة المخزون")
        f1 = ctk.CTkFrame(self.main_view, fg_color="transparent"); f1.pack(fill="x", padx=15, pady=5)
        self.i_code = ctk.CTkEntry(f1, placeholder_text=fix_arabic("باركود", for_ui=True), height=45, font=FONT_NORMAL_BOLD, justify="right", corner_radius=10); self.i_code.pack(side="right", padx=5)
        self.i_code.bind("<Return>", lambda e: self.lookup_product_inventory())
        self.i_name = ctk.CTkEntry(f1, placeholder_text=fix_arabic("اسم المنتج", for_ui=True), height=45, font=FONT_NORMAL_BOLD, justify="right", corner_radius=10); self.i_name.pack(side="right", padx=5, expand=True, fill="x")
        
        f2 = ctk.CTkFrame(self.main_view, fg_color="transparent"); f2.pack(fill="x", padx=15, pady=5)
        self.i_buy = ctk.CTkEntry(f2, placeholder_text=fix_arabic("سعر الشراء", for_ui=True), height=45, font=FONT_NORMAL_BOLD, width=120, justify="right", corner_radius=10); self.i_buy.pack(side="right", padx=5)
        self.i_sell = ctk.CTkEntry(f2, placeholder_text=fix_arabic("سعر البيع", for_ui=True), height=45, font=FONT_NORMAL_BOLD, width=120, justify="right", corner_radius=10); self.i_sell.pack(side="right", padx=5)
        self.i_stock = ctk.CTkEntry(f2, placeholder_text=fix_arabic("الكمية", for_ui=True), height=45, font=FONT_NORMAL_BOLD, width=100, justify="right", corner_radius=10); self.i_stock.pack(side="right", padx=5)
        ctk.CTkButton(f2, text=fix_arabic("حفظ المنتج", for_ui=True), command=self.add_product, font=FONT_BOLD, height=45, corner_radius=10, fg_color=COLOR_CRIMSON).pack(side="right", padx=10)
        ctk.CTkButton(f2, text=fix_arabic("بحث بالاسم", for_ui=True), command=lambda: self.open_product_name_search("inventory"), font=FONT_BOLD, height=45, corner_radius=10, fg_color="#68737D", hover_color="#4E5964").pack(side="right", padx=10)
        ctk.CTkButton(f2, text=fix_arabic("تعريف بدون باركود", for_ui=True), command=self.open_no_barcode_window, font=FONT_BOLD, height=45, corner_radius=10, fg_color="#1565C0", hover_color="#0D47A1").pack(side="right", padx=10)

        v_frame = ctk.CTkFrame(self.main_view, fg_color="#E8F5E9", corner_radius=10); v_frame.pack(fill="x", padx=15, pady=5)
        self.val_buy_lbl = ctk.CTkLabel(v_frame, text=fix_arabic("قيمة المخزون (شراء): 0.00", for_ui=True), font=FONT_BOLD, text_color="#2E7D32"); self.val_buy_lbl.pack(side="right", padx=20, pady=5)
        self.val_sell_lbl = ctk.CTkLabel(v_frame, text=fix_arabic("القيمة المتوقعة (بيع): 0.00", for_ui=True), font=FONT_BOLD, text_color="#1565C0"); self.val_sell_lbl.pack(side="right", padx=20, pady=5)

        self.inv_tree = ttk.Treeview(self.main_view, columns=("stock", "sell", "buy", "name", "code"), show="headings")
        for col, head in zip(self.inv_tree["columns"], ["المخزون", "البيع", "الشراء", "الاسم", "الكود"]): self.inv_tree.heading(col, text=fix_arabic(head, for_ui=True))
        self.inv_tree.pack(fill="both", expand=True, padx=15, pady=10)
        self.refresh_inventory_tree()

    def open_product_name_search(self, target_screen="inventory"):
        """Open a local product-name search dialog with direct editing of Name, Stock, Buy Price, and Sell Price for inventory."""
        sw = ctk.CTkToplevel(self)
        sw.title(fix_arabic("بحث عن منتج بالاسم وتعديله", is_title=True))
        sw.geometry("680X620" if target_screen == "inventory" else "600x480")
        sw.attributes("-topmost", True)
        sw.grab_set()

        ctk.CTkLabel(sw, text=fix_arabic("ابحث عن منتج في المخزون المحلي بالاسم أو الكود", for_ui=True), font=FONT_BOLD, text_color=COLOR_CRIMSON).pack(pady=8)
        
        sf = ctk.CTkFrame(sw, fg_color="transparent"); sf.pack(fill="x", padx=15, pady=5)
        e_query = ctk.CTkEntry(sf, placeholder_text=fix_arabic("اكتب اسم المنتج للبحث...", for_ui=True), height=42, font=FONT_NORMAL_BOLD, justify="right")
        e_query.pack(side="right", padx=5, expand=True, fill="x")

        tree_frame = ctk.CTkFrame(sw, fg_color="transparent"); tree_frame.pack(fill="both", expand=True, padx=15, pady=5)
        stree = ttk.Treeview(tree_frame, columns=("stock", "sell", "buy", "name", "code"), show="headings", height=8)
        for col, head in zip(stree["columns"], ["المخزون", "البيع", "الشراء", "الاسم", "الكود"]):
            stree.heading(col, text=fix_arabic(head, for_ui=True))
        stree.pack(side="right", fill="both", expand=True)

        scrollbar = ttk.Scrollbar(tree_frame, orient="vertical", command=stree.yview)
        scrollbar.pack(side="left", fill="y")
        stree.configure(yscrollcommand=scrollbar.set)

        def do_search(event=None):
            for i in stree.get_children(): stree.delete(i)
            q = f"%{e_query.get().strip()}%"
            try:
                self.db.cursor.execute("SELECT stock, sell_price, buy_price, name, code FROM products WHERE name LIKE ? OR code LIKE ? ORDER BY name LIMIT 100", (q, q))
                for row in self.db.cursor.fetchall():
                    stree.insert("", "end", values=(row[0], f"{row[1]:.2f}", f"{row[2]:.2f}", fix_arabic(row[3], for_ui=True), row[4]))
            except Exception:
                pass

        e_query.bind("<KeyRelease>", do_search)
        do_search()

        # If inventory screen, provide direct editable fields below selection
        edit_frame = None
        e_ed_name = None
        e_ed_stock = None
        e_ed_buy = None
        e_ed_sell = None
        selected_code_holder = {"code": None}

        if target_screen == "inventory":
            edit_frame = ctk.CTkFrame(sw, fg_color="#F8E9EA", corner_radius=10)
            edit_frame.pack(fill="x", padx=15, pady=8)
            
            ctk.CTkLabel(edit_frame, text=fix_arabic("تعديل بيانات المنتج المختار:", for_ui=True), font=FONT_BOLD, text_color=COLOR_CRIMSON).pack(anchor="e", padx=10, pady=5)
            
            ef1 = ctk.CTkFrame(edit_frame, fg_color="transparent"); ef1.pack(fill="x", padx=10, pady=2)
            e_ed_name = ctk.CTkEntry(ef1, placeholder_text=fix_arabic("اسم المنتج", for_ui=True), height=38, font=FONT_NORMAL_BOLD, justify="right")
            e_ed_name.pack(side="right", padx=5, expand=True, fill="x")

            ef2 = ctk.CTkFrame(edit_frame, fg_color="transparent"); ef2.pack(fill="x", padx=10, pady=5)
            e_ed_stock = ctk.CTkEntry(ef2, placeholder_text=fix_arabic("الكمية", for_ui=True), height=38, font=FONT_NORMAL_BOLD, width=100, justify="right")
            e_ed_stock.pack(side="right", padx=5)
            e_ed_buy = ctk.CTkEntry(ef2, placeholder_text=fix_arabic("تكلفة الشراء", for_ui=True), height=38, font=FONT_NORMAL_BOLD, width=120, justify="right")
            e_ed_buy.pack(side="right", padx=5)
            e_ed_sell = ctk.CTkEntry(ef2, placeholder_text=fix_arabic("سعر البيع", for_ui=True), height=38, font=FONT_NORMAL_BOLD, width=120, justify="right")
            e_ed_sell.pack(side="right", padx=5)

            def on_tree_select(event):
                sel = stree.selection()
                if not sel: return
                vals = stree.item(sel[0], "values")
                # vals: stock, sell, buy, name, code
                selected_code_holder["code"] = vals[4]
                e_ed_name.delete(0, 'end'); e_ed_name.insert(0, vals[3])
                e_ed_stock.delete(0, 'end'); e_ed_stock.insert(0, vals[0])
                e_ed_buy.delete(0, 'end'); e_ed_buy.insert(0, vals[2])
                e_ed_sell.delete(0, 'end'); e_ed_sell.insert(0, vals[1])

            stree.bind("<<TreeviewSelect>>", on_tree_select)

        def select_item():
            sel = stree.selection()
            if not sel:
                self.show_msg("تنبيه", "يرجى اختيار منتج من القائمة أولاً"); return
            vals = stree.item(sel[0], "values")
            stock, sell, buy, name, code = vals[0], vals[1], vals[2], vals[3], vals[4]
            
            if target_screen == "inventory":
                # If editing frame is active, save modified values to database
                if e_ed_name and selected_code_holder["code"]:
                    try:
                        new_name = e_ed_name.get().strip()
                        new_stock = self.positive_integer(e_ed_stock.get().strip(), "الكمية")
                        new_buy = self.positive_number(e_ed_buy.get().strip(), "تكلفة الشراء")
                        new_sell = self.positive_number(e_ed_sell.get().strip(), "سعر البيع")
                        target_code = selected_code_holder["code"]

                        if not new_name:
                            self.show_msg("تنبيه", "اسم المنتج لا يمكن أن يكون فارغاً"); return

                        self.db.cursor.execute("UPDATE products SET name=?, stock=?, buy_price=?, sell_price=? WHERE code=?", (new_name, new_stock, new_buy, new_sell, target_code))
                        self.db.conn.commit()
                        self.log_action("تعديل منتج", "products", f"الكود: {target_code}; الاسم: {new_name}; المخزون: {new_stock}")
                        self.refresh_inventory_tree()
                        self.show_msg("نجاح", "تم تحديث بيانات المنتج بنجاح")
                        sw.destroy(); return
                    except (ValueError, sqlite3.Error) as exc:
                        self.db.conn.rollback(); self.show_msg("تعذر تحديث المنتج", str(exc)); return

                self.i_code.delete(0, 'end'); self.i_code.insert(0, code)
                self.i_name.delete(0, 'end'); self.i_name.insert(0, name)
                self.i_buy.delete(0, 'end'); self.i_buy.insert(0, buy)
                self.i_sell.delete(0, 'end'); self.i_sell.insert(0, sell)
                self.i_stock.delete(0, 'end'); self.i_stock.insert(0, stock)
            else:
                self.p_code.delete(0, 'end'); self.p_code.insert(0, code)
                self.p_name.delete(0, 'end'); self.p_name.insert(0, name)
                self.p_cost.delete(0, 'end'); self.p_cost.insert(0, buy)
                self.p_sell.delete(0, 'end'); self.p_sell.insert(0, sell)
                if hasattr(self, "p_qty") and not self.p_qty.get().strip():
                    self.p_qty.insert(0, "1")
            sw.destroy()

        btn_text = "حفظ التعديلات وتحديث المخزون" if target_screen == "inventory" else "اختيار المنتج المحدد"
        ctk.CTkButton(sw, text=fix_arabic(btn_text, for_ui=True), command=select_item, font=FONT_BOLD, fg_color=COLOR_CRIMSON, height=42, width=260).pack(pady=10)
        stree.bind("<Double-1>", lambda e: select_item())

    def open_no_barcode_window(self):
        nw = ctk.CTkToplevel(self)
        nw.title(fix_arabic("تعريف منتج بدون باركود وإدخاله في المشتريات", is_title=True))
        nw.geometry("450x420")
        nw.attributes("-topmost", True)
        nw.grab_set()
        
        ctk.CTkLabel(nw, text=fix_arabic("تعريف منتج بدون باركود وتعبئته مباشرة للشراء", for_ui=True), font=FONT_BOLD, text_color=COLOR_CRIMSON).pack(pady=12)
        
        e_name = ctk.CTkEntry(nw, placeholder_text=fix_arabic("اسم المنتج", for_ui=True), width=350, height=42, font=FONT_NORMAL_BOLD, justify="right"); e_name.pack(pady=8)
        e_buy = ctk.CTkEntry(nw, placeholder_text=fix_arabic("التكلفة الفردية (سعر الشراء)", for_ui=True), width=350, height=42, font=FONT_NORMAL_BOLD, justify="right"); e_buy.pack(pady=8)
        e_sell = ctk.CTkEntry(nw, placeholder_text=fix_arabic("سعر البيع", for_ui=True), width=350, height=42, font=FONT_NORMAL_BOLD, justify="right"); e_sell.pack(pady=8)
        e_qty = ctk.CTkEntry(nw, placeholder_text=fix_arabic("الكمية", for_ui=True), width=350, height=42, font=FONT_NORMAL_BOLD, justify="right"); e_qty.pack(pady=8)
        
        def save_and_purchase():
            name = e_name.get().strip(); buy = e_buy.get().strip(); sell = e_sell.get().strip(); qty = e_qty.get().strip()
            if not all([name, buy, sell, qty]):
                self.show_msg("تنبيه", "الرجاء تعبئة كافة الحقول"); return
            try:
                buy_value = self.positive_number(buy, "تكلفة القطعة")
                sell_value = self.positive_number(sell, "سعر البيع")
                quantity = self.positive_integer(qty, "الكمية")
                gen_code = f"NB{datetime.datetime.now().strftime('%m%d%H%M%S%f')[-14:]}"
                while self.db.cursor.execute("SELECT 1 FROM products WHERE code=?", (gen_code,)).fetchone():
                    gen_code = f"NB{datetime.datetime.now().strftime('%m%d%H%M%S%f')[-14:]}"
                self.db.cursor.execute("INSERT INTO products (code, name, buy_price, sell_price, stock, description) VALUES (?,?,?,?,?,?)", (gen_code, name, buy_value, sell_value, quantity, "بدون باركود"))
                self.db.conn.commit()
                
                if hasattr(self, "p_code"):
                    self.p_code.delete(0, 'end'); self.p_code.insert(0, gen_code)
                if hasattr(self, "p_name"):
                    self.p_name.delete(0, 'end'); self.p_name.insert(0, name)
                if hasattr(self, "p_cost"):
                    self.p_cost.delete(0, 'end'); self.p_cost.insert(0, str(buy_value))
                if hasattr(self, "p_sell"):
                    self.p_sell.delete(0, 'end'); self.p_sell.insert(0, str(sell_value))
                if hasattr(self, "p_qty"):
                    self.p_qty.delete(0, 'end'); self.p_qty.insert(0, str(quantity))
                    
                nw.destroy()
                self.show_msg("نجاح", f"تم إنشاء وتوليد الباركود: {gen_code}\nوإدراج البيانات في واجهة المشتريات بنجاح!")
                self.refresh_inventory_tree() if hasattr(self, "inv_tree") else None
            except (ValueError, sqlite3.Error) as exc:
                self.db.conn.rollback(); self.show_msg("تعذر إضافة المنتج", str(exc))
            
        ctk.CTkButton(nw, text=fix_arabic("إضافة وتعبئة في المشتريات", for_ui=True), command=save_and_purchase, font=FONT_BOLD, fg_color="#2e7d32", height=42, width=240).pack(pady=12)

    def refresh_inventory_tree(self):
        for i in self.inv_tree.get_children(): self.inv_tree.delete(i)
        self.db.cursor.execute("SELECT stock, sell_price, buy_price, name, code, min_stock FROM products")
        rows = self.db.cursor.fetchall()
        total_buy = 0; total_sell = 0
        for r in rows:
            tag = "low" if r[0] <= r[5] else "normal"
            self.inv_tree.insert("", "end", values=(r[0], f"{r[1]:.2f}", f"{r[2]:.2f}", fix_arabic(r[3], for_ui=True), r[4]), tags=(tag,))
            total_buy += (r[0] * r[2]); total_sell += (r[0] * r[1])
        self.inv_tree.tag_configure("low", background="#FFEBEE")
        self.val_buy_lbl.configure(text=fix_arabic(f"قيمة المخزون (شراء): {total_buy:.2f} {CURRENCY}", for_ui=True))
        self.val_sell_lbl.configure(text=fix_arabic(f"القيمة المتوقعة (بيع): {total_sell:.2f} {CURRENCY}", for_ui=True))

    def fetch_global_barcode(self, code):
        """
        Hybrid Global Barcode Lookup System (V120):
        1. Queries UPCitemdb (broad multi-sector coverage: electronics, apparel, accessories, general goods).
        2. Falls back to Open Food Facts (food, beverages, packaged items).
        3. Automatically caches successfully found products into the local SQLite 'products' table 
           so subsequent scans work instantly and offline.
        """
        if not code or len(code.strip()) < 3:
            return None
        
        clean_code = code.strip()
        
        # Source 1: UPCitemdb (Free tier public REST API - broad multi-sector coverage)
        try:
            import urllib.request
            import json
            url1 = f"https://api.upcitemdb.com/prod/trial/lookup?upc={clean_code}"
            req1 = urllib.request.Request(url1, headers={"User-Agent": "TrendCenterJordanPOS/1.20", "Accept": "application/json"})
            with urllib.request.urlopen(req1, timeout=4) as resp1:
                data1 = json.loads(resp1.read().decode("utf-8"))
                if data1.get("code") == "OK" and data1.get("items"):
                    item = data1["items"][0]
                    title = item.get("title") or item.get("brand")
                    if title:
                        return title.strip()
        except Exception:
            pass

        # Source 2: Open Food Facts API v3 (Global packaged goods & grocery items)
        try:
            import urllib.request
            import json
            url2 = f"https://world.openfoodfacts.org/api/v3/product/{clean_code}.json"
            req2 = urllib.request.Request(url2, headers={"User-Agent": "TrendCenterJordanPOS/1.20"})
            with urllib.request.urlopen(req2, timeout=3) as resp2:
                data2 = json.loads(resp2.read().decode("utf-8"))
                if data2.get("status") == 1 or data2.get("product"):
                    product = data2.get("product", {})
                    name = (
                        product.get("product_name_ar") 
                        or product.get("product_name") 
                        or product.get("brands")
                    )
                    if name:
                        return name.strip()
        except Exception:
            pass

        return None

    def lookup_product_inventory(self):
        code = self.i_code.get().strip()
        if not code:
            return
        self.db.cursor.execute("SELECT name, buy_price, sell_price, stock FROM products WHERE code=?", (code,))
        p = self.db.cursor.fetchone()
        if p:
            self.i_name.delete(0, 'end'); self.i_name.insert(0, p[0])
            self.i_buy.delete(0, 'end'); self.i_buy.insert(0, str(p[1])); self.i_sell.delete(0, 'end'); self.i_sell.insert(0, str(p[2]))
            self.i_stock.delete(0, 'end'); self.i_stock.insert(0, str(p[3]))
        else:
            # Try global barcode lookup
            global_name = self.fetch_global_barcode(code)
            if global_name:
                self.i_name.delete(0, 'end'); self.i_name.insert(0, global_name)
                # Set default prices/stock if not present
                if not self.i_buy.get().strip(): self.i_buy.insert(0, "1.00")
                if not self.i_sell.get().strip(): self.i_sell.insert(0, "1.50")
                if not self.i_stock.get().strip(): self.i_stock.insert(0, "1")
                self.show_msg("تعريف تلقائي", f"تم العثور على اسم المنتج من قاعدة البيانات العالمية للباركود:\n{global_name}")
            else:
                self.show_msg("تنبيه", "الباركود غير موجود محلياً أو عالمياً. يمكنك إدخال اسم المنتج يدوياً وحفظه.")

    def add_product(self):
        c, n, b, s, q = (self.i_code.get().strip(), self.i_name.get().strip(), self.i_buy.get().strip(), self.i_sell.get().strip(), self.i_stock.get().strip())
        if not all([c, n, b, s, q]):
            self.show_msg("تنبيه", "يرجى ملء الكود والاسم وسعر الشراء وسعر البيع والكمية"); return
        try:
            buy, sell, stock = self.positive_number(b, "سعر الشراء"), self.positive_number(s, "سعر البيع"), self.positive_integer(q, "الكمية")
            self.db.cursor.execute("INSERT INTO products (code, name, buy_price, sell_price, stock, description) VALUES (?,?,?,?,?,?) ON CONFLICT(code) DO UPDATE SET name=excluded.name, buy_price=excluded.buy_price, sell_price=excluded.sell_price, stock=excluded.stock", (c, n, buy, sell, stock, ""))
            self.db.conn.commit(); self.log_action("حفظ منتج", "products", f"الكود: {c}; الاسم: {n}"); self.refresh_inventory_tree(); self.show_msg("نجاح", "تم حفظ المنتج وتحديث المخزون بنجاح")
        except (ValueError, sqlite3.Error) as exc:
            self.db.conn.rollback(); self.show_msg("تعذر حفظ المنتج", str(exc))

    def ui_purchases(self):
        for w in self.main_view.winfo_children(): w.destroy()
        self.create_header("المشتريات")
        f = ctk.CTkFrame(self.main_view, fg_color="transparent"); f.pack(fill="x", padx=15, pady=5)
        self.p_code = ctk.CTkEntry(f, placeholder_text=fix_arabic("باركود المنتج", for_ui=True), height=42, font=FONT_NORMAL_BOLD, justify="right", corner_radius=10, width=160); self.p_code.pack(side="right", padx=5)
        self.p_code.bind("<Return>", lambda e: self.lookup_product_purchase())
        self.p_name = ctk.CTkEntry(f, placeholder_text=fix_arabic("اسم المنتج الجديد", for_ui=True), height=42, font=FONT_NORMAL_BOLD, justify="right", corner_radius=10, width=280); self.p_name.pack(side="right", padx=5)
        
        # Reference layout: Stacked utility buttons on the left, supplier phone and company status on the right of product fields
        btn_stack = ctk.CTkFrame(f, fg_color="transparent")
        btn_stack.pack(side="left", padx=10)
        ctk.CTkButton(btn_stack, text=fix_arabic("بحث بالاسم", for_ui=True), command=lambda: self.open_product_name_search("purchase"), font=("Arial", 11, "bold"), height=32, width=130, corner_radius=8, fg_color="#68737D", hover_color="#4E5964").pack(side="top", pady=2)
        ctk.CTkButton(btn_stack, text=fix_arabic("تعريف بدون باركود", for_ui=True), command=self.open_no_barcode_window, font=("Arial", 11, "bold"), height=32, width=130, corner_radius=8, fg_color="#1565C0", hover_color="#0D47A1").pack(side="top", pady=2)
        ctk.CTkButton(btn_stack, text=fix_arabic("تعريف مورد جديد", for_ui=True), command=self.ui_suppliers, font=("Arial", 11, "bold"), height=32, width=130, corner_radius=8, fg_color="#8A5A00", hover_color="#5D4A2E").pack(side="top", pady=2)

        # Supplier row in frame f: phone entry on the right, company status on its immediate left
        sup_input_frame = ctk.CTkFrame(f, fg_color="transparent")
        sup_input_frame.pack(side="right", padx=5)
        
        self.p_supplier_status = ctk.CTkLabel(sup_input_frame, text=fix_arabic("المورد غير معرف لدينا", for_ui=True), font=("Arial", 11, "bold"), text_color="#B71C1C")
        self.p_supplier_status.pack(side="right", padx=5, anchor="center")
        
        self.p_supplier = ctk.CTkEntry(sup_input_frame, placeholder_text=fix_arabic("هاتف المورد (اختياري)", for_ui=True), height=42, font=FONT_NORMAL_BOLD, width=160, justify="right", corner_radius=10)
        self.p_supplier.pack(side="right", padx=5, anchor="center")

        def lookup_supplier_phone(*args):
            ph = self.p_supplier.get().strip()
            if not ph:
                self.p_supplier_status.configure(text=fix_arabic("المورد غير معرف لدينا", for_ui=True), text_color="#B71C1C")
                return
            res = self.db.cursor.execute("SELECT name FROM suppliers WHERE phone=? OR name=?", (ph, ph)).fetchone()
            if res and res[0]:
                self.p_supplier_status.configure(text=fix_arabic(f"الشركة: {res[0]}", for_ui=True), text_color="#2E7D32")
            else:
                self.p_supplier_status.configure(text=fix_arabic("المورد غير معرف لدينا", for_ui=True), text_color="#B71C1C")
                
        self.p_supplier.bind("<KeyRelease>", lookup_supplier_phone)

        f2 = ctk.CTkFrame(self.main_view, fg_color="transparent"); f2.pack(fill="x", padx=15, pady=5)
        self.p_qty = ctk.CTkEntry(f2, placeholder_text=fix_arabic("الكمية", for_ui=True), height=42, font=FONT_NORMAL_BOLD, width=90, justify="right", corner_radius=10); self.p_qty.pack(side="right", padx=5)
        self.p_cost = ctk.CTkEntry(f2, placeholder_text=fix_arabic("تكلفة القطعة", for_ui=True), height=42, font=FONT_NORMAL_BOLD, width=120, justify="right", corner_radius=10); self.p_cost.pack(side="right", padx=5)
        self.p_sell = ctk.CTkEntry(f2, placeholder_text=fix_arabic("سعر البيع", for_ui=True), height=42, font=FONT_NORMAL_BOLD, width=120, justify="right", corner_radius=10); self.p_sell.pack(side="right", padx=5)
        
        ctk.CTkLabel(f2, text=fix_arabic("مصدر التمويل:", for_ui=True), font=FONT_BOLD, text_color=COLOR_CRIMSON).pack(side="right", padx=2)
        self.p_funding = ctk.CTkComboBox(f2, values=[fix_arabic("صندوق المحل (نقدي)", for_ui=True), fix_arabic("مساهمة رأس مال (مالك/شركاء)", for_ui=True), fix_arabic("ذمم موردين (بالدين)", for_ui=True)], font=("Arial", 14, "bold"), dropdown_font=("Arial", 14, "bold"), height=45, width=200, justify="right")
        self.p_funding.set(fix_arabic("صندوق المحل (نقدي)", for_ui=True))
        self.p_funding.pack(side="right", padx=5)
        
        self.p_total_lbl = ctk.CTkLabel(f2, text=fix_arabic("إجمالي الفاتورة: 0.00", for_ui=True), font=FONT_BOLD, text_color=COLOR_CRIMSON); self.p_total_lbl.pack(side="right", padx=15)
        
        def update_p_total(*args):
            try:
                q_val = self.p_qty.get().strip()
                c_val = self.p_cost.get().strip()
                q = float(clean_float(q_val)) if q_val else 0.0
                c = float(clean_float(c_val)) if c_val else 0.0
                tot = q * c
                self.p_total_lbl.configure(text=fix_arabic(f"إجمالي الفاتورة: {tot:.2f}", for_ui=True))
            except Exception as e:
                self.p_total_lbl.configure(text=fix_arabic("إجمالي الفاتورة: 0.00", for_ui=True))
            
        self.p_qty.bind("<KeyRelease>", update_p_total)
        self.p_cost.bind("<KeyRelease>", update_p_total)
        self.p_qty.bind("<FocusOut>", update_p_total)
        self.p_cost.bind("<FocusOut>", update_p_total)

        ctk.CTkButton(f2, text=fix_arabic("تسجيل الشراء", for_ui=True), command=self.add_purchase, font=FONT_BOLD, height=45, corner_radius=10, fg_color=COLOR_CRIMSON).pack(side="right", padx=10)
        
        self.pur_tree = ttk.Treeview(self.main_view, columns=("date", "total", "supplier", "cost", "qty", "name", "code"), show="headings")
        for col, head in zip(self.pur_tree["columns"], ["التاريخ", "إجمالي الشراء", "المورد", "تكلفة القطعة", "الكمية", "الاسم", "الكود"]): self.pur_tree.heading(col, text=fix_arabic(head, for_ui=True))
        self.pur_tree.pack(fill="both", expand=True, padx=15, pady=10)
        self.refresh_purchases_tree()

    def refresh_purchases_tree(self):
        for i in self.pur_tree.get_children(): self.pur_tree.delete(i)
        self.db.cursor.execute("SELECT date, (qty * cost), supplier, cost, qty, name, code FROM purchases ORDER BY id DESC")
        [self.pur_tree.insert("", "end", values=(r[0], f"{r[1]:.2f}", r[2] or "-", r[3], r[4], fix_arabic(r[5], for_ui=True), r[6])) for r in self.db.cursor.fetchall()]

    def lookup_product_purchase(self):
        code = self.p_code.get().strip()
        if not code:
            return
        self.db.cursor.execute("SELECT name, buy_price, sell_price FROM products WHERE code=?", (code,))
        res = self.db.cursor.fetchone()
        if res:
            self.p_name.delete(0, 'end'); self.p_name.insert(0, res[0])
            self.p_cost.delete(0, 'end'); self.p_cost.insert(0, str(res[1]))
            self.p_sell.delete(0, 'end'); self.p_sell.insert(0, str(res[2]))
        else:
            # Try global barcode lookup
            global_name = self.fetch_global_barcode(code)
            if global_name:
                self.p_name.delete(0, 'end'); self.p_name.insert(0, global_name)
                if not self.p_cost.get().strip(): self.p_cost.insert(0, "1.00")
                if not self.p_sell.get().strip(): self.p_sell.insert(0, "1.50")
                if not self.p_qty.get().strip(): self.p_qty.insert(0, "1")
                self.show_msg("تعريف تلقائي", f"تم العثور على اسم المنتج من قاعدة البيانات العالمية:\n{global_name}")
            else:
                self.show_msg("تنبيه", "الباركود غير مسجل. أدخل اسم المنتج والتكلفة يدوياً للشراء.")

    def add_purchase(self):
        c, n = self.p_code.get().strip(), self.p_name.get().strip()
        q_str, cost_str, sell_str = self.p_qty.get().strip(), self.p_cost.get().strip(), self.p_sell.get().strip()
        sup_input = self.p_supplier.get().strip()
        
        # Resolve supplier phone input to registered company name if possible
        supplier = sup_input
        if sup_input:
            sup_res = self.db.cursor.execute("SELECT name FROM suppliers WHERE phone=? OR name=?", (sup_input, sup_input)).fetchone()
            if sup_res and sup_res[0]:
                supplier = sup_res[0]
            else:
                # If not registered, treat input as name or keep phone as name if no name given
                supplier = sup_input

        raw_funding = self.p_funding.get().strip() if hasattr(self, "p_funding") else "صندوق المحل (نقدي)"
        funding_source = raw_funding
        if not all([c, n, q_str, cost_str]):
            self.show_msg("تنبيه", "يرجى ملء الكود والاسم والكمية وتكلفة القطعة"); return
        try:
            qty = self.positive_integer(q_str, "الكمية")
            cost = self.positive_number(cost_str, "تكلفة القطعة")
            sell_price = self.positive_number(sell_str, "سعر البيع") if sell_str else (cost * 1.2)
            now = datetime.datetime.now(); date, time = now.strftime("%Y-%m-%d"), now.strftime("%H:%M:%S")
            total = qty * cost
            self.db.cursor.execute("INSERT INTO purchases (code, name, qty, cost, supplier, date, time, description, user, funding_source) VALUES (?,?,?,?,?,?,?,?,?,?)", (c, n, qty, cost, supplier, date, time, f"شراء ({funding_source})", self.current_user, funding_source))
            prod = self.db.cursor.execute("SELECT stock FROM products WHERE code=?", (c,)).fetchone()
            if prod:
                self.db.cursor.execute("UPDATE products SET stock = stock + ?, buy_price = ?, sell_price = MAX(sell_price, ?) WHERE code=?", (qty, cost, sell_price, c))
            else:
                self.db.cursor.execute("INSERT INTO products (code, name, buy_price, sell_price, stock, description) VALUES (?,?,?,?,?,?)", (c, n, cost, sell_price, qty, "مشتريات جديدة"))
            if supplier:
                existing_sup = self.db.cursor.execute("SELECT id, balance FROM suppliers WHERE name=? OR phone=?", (supplier, sup_input)).fetchone()
                if existing_sup:
                    self.db.cursor.execute("UPDATE suppliers SET balance = balance + ? WHERE id=?", (total, existing_sup[0]))
                else:
                    self.db.cursor.execute("INSERT INTO suppliers (name, phone, address, balance) VALUES (?, ?, ?, ?)", (supplier, sup_input if sup_input.isdigit() else "", "", total))
            # Robust supplier credit check against reshaped or raw funding source
            is_supplier_credit = False
            if funding_source:
                fs_clean = funding_source.replace(" ", "").lower()
                if any(k in fs_clean for k in ["ذمم", "دين", "موردين", "credit", "supplier"]):
                    is_supplier_credit = True
            # Also check if combobox current value matches supplier credit
            try:
                if hasattr(self, "p_funding") and "ذمم" in str(self.p_funding.get()):
                    is_supplier_credit = True
            except: pass
            
            if is_supplier_credit:
                if not supplier or supplier == sup_input:
                    if sup_input:
                        res_sup = self.db.cursor.execute("SELECT name FROM suppliers WHERE phone=? OR name=?", (sup_input, sup_input)).fetchone()
                        if res_sup and res_sup[0]:
                            supplier = res_sup[0]
                        else:
                            supplier = f"مورد {sup_input}"
                            self.db.cursor.execute("INSERT OR IGNORE INTO suppliers (name, phone, address, balance) VALUES (?, ?, ?, ?)", (supplier, sup_input if sup_input.isdigit() else "", "", 0.0))
                    else:
                        supplier = "مورد عام"
                
                inv_ref = f"PUR-{datetime.datetime.now().strftime('%Y%m%d%H%M%S')}"
                self.db.cursor.execute("INSERT INTO supplier_debts (supplier_name, total_debt, paid_amount, status, date, notes, debt_reference) VALUES (?, ?, 0.0, 'غير مسدد', ?, ?, ?)", (supplier, total, date, f"شراء بضاعة (أجل): {n} (الكمية: {qty})", inv_ref))


            self.db.conn.commit(); self.log_action("تسجيل شراء", "purchases", f"الكود: {c}; الإجمالي: {total:.2f}; المورد: {supplier or '-'}")
            self.show_msg("نجاح", f"تم تسجيل الشراء بقيمة {total:.2f} {CURRENCY} وإضافة {qty} قطعة إلى المخزون")
            self.refresh_purchases_tree(); self.refresh_inventory_tree() if hasattr(self, "inv_tree") else None
        except (ValueError, sqlite3.Error) as exc:
            self.db.conn.rollback(); self.show_msg("تعذر تسجيل الشراء", str(exc))

    def ui_suppliers(self):
        for w in self.main_view.winfo_children(): w.destroy()
        self.create_header("الموردون والديون")
        form = ctk.CTkFrame(self.main_view, fg_color="transparent"); form.pack(fill="x", padx=15, pady=10)
        self.sup_name = ctk.CTkEntry(form, placeholder_text=fix_arabic("اسم المورد", for_ui=True), font=FONT_NORMAL_BOLD, height=42, justify="right"); self.sup_name.pack(side="right", padx=5, expand=True, fill="x")
        self.sup_phone = ctk.CTkEntry(form, placeholder_text=fix_arabic("الهاتف", for_ui=True), font=FONT_NORMAL_BOLD, height=42, justify="right", width=150); self.sup_phone.pack(side="right", padx=5)
        self.sup_address = ctk.CTkEntry(form, placeholder_text=fix_arabic("العنوان", for_ui=True), font=FONT_NORMAL_BOLD, height=42, justify="right", width=180); self.sup_address.pack(side="right", padx=5)
        self.sup_balance = ctk.CTkEntry(form, placeholder_text=fix_arabic("الرصيد/الدين", for_ui=True), font=FONT_NORMAL_BOLD, height=42, justify="right", width=130); self.sup_balance.pack(side="right", padx=5)
        ctk.CTkButton(form, text=fix_arabic("حفظ المورد", for_ui=True), command=self.save_supplier, font=FONT_BOLD, height=42, fg_color=COLOR_CRIMSON).pack(side="right", padx=8)
        self.sup_tree = ttk.Treeview(self.main_view, columns=("balance", "address", "phone", "name"), show="headings")
        for col, head in zip(self.sup_tree["columns"], ["الرصيد/الدين", "العنوان", "الهاتف", "اسم المورد"]): self.sup_tree.heading(col, text=fix_arabic(head, for_ui=True))
        self.sup_tree.pack(fill="both", expand=True, padx=15, pady=10)
        self.refresh_suppliers()

    def save_supplier(self):
        name, phone, address, balance = self.sup_name.get().strip(), self.sup_phone.get().strip(), self.sup_address.get().strip(), self.sup_balance.get().strip() or "0"
        if not name or not phone:
            self.show_msg("تنبيه", "يرجى إدخال اسم المورد ورقم الهاتف (الرقم المرجعي الأساسي)"); return
        try:
            balance_value = self.positive_number(balance, "الرصيد", allow_zero=True)
            # Use phone as unique reference (or name if phone conflict). Let's set phone UNIQUE or check by phone.
            self.db.cursor.execute("INSERT INTO suppliers (name, phone, address, balance) VALUES (?,?,?,?) ON CONFLICT(phone) DO UPDATE SET name=excluded.name, address=excluded.address, balance=excluded.balance", (name, phone, address, balance_value))
            self.db.conn.commit(); self.log_action("حفظ مورد", "suppliers", f"المورد: {name} (هاتف: {phone}); الرصيد: {balance_value:.2f}"); self.refresh_suppliers(); self.show_msg("نجاح", "تم تعريف وحفظ بيانات المورد برقم مرجعي (الهاتف) بنجاح")
        except (ValueError, sqlite3.Error) as exc:
            self.db.conn.rollback(); self.show_msg("تعذر حفظ المورد", str(exc))

    def refresh_suppliers(self):
        for i in self.sup_tree.get_children(): self.sup_tree.delete(i)
        self.db.cursor.execute("SELECT balance, address, phone, name FROM suppliers ORDER BY name")
        for row in self.db.cursor.fetchall():
            self.sup_tree.insert("", "end", values=(f"{float(row[0] or 0):.2f}", row[1] or "-", row[2] or "-", fix_arabic(row[3], for_ui=True)))

    def ui_audit_logs(self):
        for w in self.main_view.winfo_children(): w.destroy()
        self.create_header("سجل الرقابة والعمليات")
        top = ctk.CTkFrame(self.main_view, fg_color="transparent"); top.pack(fill="x", padx=15, pady=8)
        ctk.CTkButton(top, text=fix_arabic("تحديث", for_ui=True), command=self.refresh_audit_logs, font=FONT_BOLD, fg_color=COLOR_CRIMSON, height=40).pack(side="right", padx=5)
        ctk.CTkLabel(top, text=fix_arabic("يسجل النظام عمليات الدخول والإضافة والتعديل والحذف دون تغيير السجلات الأصلية.", for_ui=True), font=FONT_NORMAL_BOLD, text_color=COLOR_TEXT_DARK).pack(side="right", padx=15)
        self.audit_tree = ttk.Treeview(self.main_view, columns=("details", "entity", "action", "time", "date", "user"), show="headings")
        for col, head in zip(self.audit_tree["columns"], ["التفاصيل", "الكيان", "العملية", "الساعة", "التاريخ", "المستخدم"]): self.audit_tree.heading(col, text=fix_arabic(head, for_ui=True))
        self.audit_tree.pack(fill="both", expand=True, padx=15, pady=10)
        self.refresh_audit_logs()


    def save_financial_policies(self):
        try:
            p = self.p_points.get().strip()
            l1 = self.p_l1.get().strip()
            v1 = self.p_v1.get().strip()
            l2 = self.p_l2.get().strip()
            v2 = self.p_v2.get().strip()
            v3 = self.p_v3.get().strip()
            ps = self.p_sale.get().strip()
            pm = self.p_maint.get().strip()
            pt = self.p_trans.get().strip()
            
            settings = [
                ('reg_points', p), ('comm_limit1', l1), ('comm_val1', v1),
                ('comm_limit2', l2), ('comm_val2', v2), ('comm_val3', v3),
                ('points_sale', ps), ('points_maint', pm), ('points_transfer', pt)
            ]
            for k, v in settings:
                self.db.cursor.execute("INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", (k, v))
            self.db.conn.commit()
            self.log_action("تعديل السياسات المالية", "settings", f"نقاط: {p}; عمولات: {v1}/{v2}/{v3}")
            self.show_msg("نجاح", "تم حفظ السياسات المالية الجديدة بنجاح")
        except Exception as e:
            self.show_msg("خطأ", f"تعذر الحفظ: {str(e)}")

    def ui_operations_management(self):
        for w in self.main_view.winfo_children():
            w.destroy()
        self.create_header("إدارة العمليات")
        f_top = ctk.CTkFrame(self.main_view, fg_color="transparent")
        f_top.pack(fill="x", padx=15, pady=8)

        try:
            usernames = [r[0] for r in self.db.cursor.execute("SELECT username FROM users ORDER BY username").fetchall() if r[0]]
        except sqlite3.Error:
            usernames = []
        self.op_user = ctk.CTkComboBox(f_top, values=[fix_arabic("الكل", for_ui=True)] + usernames, width=150, height=40, font=FONT_NORMAL_BOLD, justify="center")
        self.op_user.pack(side="right", padx=5)
        self.op_user.set(fix_arabic("الكل", for_ui=True))
        ctk.CTkLabel(f_top, text=fix_arabic("المستخدم:", for_ui=True), font=FONT_BOLD, text_color=COLOR_CRIMSON).pack(side="right", padx=3)
        self.op_to = ctk.CTkEntry(f_top, placeholder_text="YYYY-MM-DD", width=135, height=40, justify="center", font=FONT_NORMAL_BOLD)
        self.op_to.pack(side="right", padx=5)
        ctk.CTkLabel(f_top, text=fix_arabic("إلى:", for_ui=True), font=FONT_BOLD, text_color=COLOR_CRIMSON).pack(side="right", padx=2)
        self.op_from = ctk.CTkEntry(f_top, placeholder_text="YYYY-MM-DD", width=135, height=40, justify="center", font=FONT_NORMAL_BOLD)
        self.op_from.pack(side="right", padx=5)
        ctk.CTkLabel(f_top, text=fix_arabic("من:", for_ui=True), font=FONT_BOLD, text_color=COLOR_CRIMSON).pack(side="right", padx=2)
        ctk.CTkButton(f_top, text=fix_arabic("فلترة", for_ui=True), command=self.refresh_operations_tree, font=FONT_BOLD, fg_color=COLOR_CRIMSON, height=40, width=90).pack(side="right", padx=5)
        

        ctk.CTkButton(f_top, text=fix_arabic("تعديل العملية", for_ui=True), command=self.edit_operation_record_ui, font=FONT_BOLD, fg_color="#1565C0", height=40, width=125).pack(side="left", padx=5)
        ctk.CTkButton(f_top, text=fix_arabic("حذف العملية", for_ui=True), command=self.delete_operation_record, font=FONT_BOLD, fg_color="#C62828", height=40, width=125).pack(side="left", padx=5)

        cols = ("source", "user", "payment", "total", "desc", "type", "date", "id")
        heads = ["المصدر", "المستخدم", "الدفع", "الإجمالي", "الوصف/المنتج", "النوع", "التاريخ", "ID"]
        # Force main view expansion
        self.main_view.grid_rowconfigure(len(self.main_view.winfo_children()), weight=1)
        table_frame = ctk.CTkFrame(self.main_view, fg_color="transparent", height=600)
        table_frame.pack(fill="both", expand=True, padx=15, pady=8)
        table_frame.grid_rowconfigure(0, weight=1)
        table_frame.grid_columnconfigure(0, weight=1)
        self.ops_tree = ttk.Treeview(table_frame, columns=cols, displaycolumns=("user", "payment", "total", "desc", "type", "date", "id"), show="headings")
        for c, h in zip(cols, heads):
            self.ops_tree.heading(c, text=fix_arabic(h, for_ui=True))
        widths = {"source": 0, "user": 130, "payment": 100, "total": 110, "desc": 300, "type": 150, "date": 120, "id": 70}
        for c, width in widths.items():
            self.ops_tree.column(c, width=width, minwidth=width if c != "source" else 0, stretch=(c in {"desc", "type"}), anchor="center")
        ybar = ttk.Scrollbar(table_frame, orient="vertical", command=self.ops_tree.yview)
        xbar = ttk.Scrollbar(table_frame, orient="horizontal", command=self.ops_tree.xview)
        self.ops_tree.configure(yscrollcommand=ybar.set, xscrollcommand=xbar.set)
        self.ops_tree.grid(row=0, column=0, sticky="nsew")
        ybar.grid(row=0, column=1, sticky="ns")
        xbar.grid(row=1, column=0, sticky="ew")
        table_frame.grid_rowconfigure(0, weight=1); table_frame.grid_columnconfigure(0, weight=1)
        self.refresh_operations_tree()
        
        # Month-over-Month Comparison & Charts Dashboard
        comp_frame = ctk.CTkFrame(self.main_view, fg_color="#FFFFFF", corner_radius=15, border_width=1, border_color="#E0E0E0")
        comp_frame.pack(fill="x", padx=15, pady=(5, 10))
        
        ctk.CTkLabel(comp_frame, text=fix_arabic("مقارنة الأداء المالي: الشهر الحالي مقابل الشهر السابق", for_ui=True), font=FONT_BOLD, text_color=COLOR_CRIMSON).pack(pady=8)
        
        # Calculate current month vs previous month
        now = datetime.datetime.now()
        cur_y, cur_m = now.year, now.month
        prev_m_date = now.replace(day=1) - datetime.timedelta(days=1)
        prev_y, prev_m = prev_m_date.year, prev_m_date.month
        
        cur_prefix = f"{cur_y:04d}-{cur_m:02d}"
        prev_prefix = f"{prev_y:04d}-{prev_m:02d}"
        
        def get_month_stats(prefix):
            # Sales rev & cogs
            self.db.cursor.execute("SELECT COALESCE(SUM(total),0), COALESCE(SUM(buy_cost * qty),0), COUNT(*) FROM sales WHERE date LIKE ?", (prefix + "%",))
            s_rev, s_cogs, s_count = self.db.cursor.fetchone()
            
            # Maintenance rev & cost
            self.db.cursor.execute("SELECT COALESCE(SUM(revenue),0), COALESCE(SUM(internal_cost),0), COUNT(*) FROM maintenance WHERE date LIKE ?", (prefix + "%",))
            m_rev, m_cost, m_count = self.db.cursor.fetchone()
            
            # Transfers commission
            self.db.cursor.execute("SELECT COALESCE(SUM(commission),0), COUNT(*) FROM transfers WHERE date LIKE ?", (prefix + "%",))
            t_comm, t_count = self.db.cursor.fetchone()
            
            # Expenses
            self.db.cursor.execute("SELECT COALESCE(SUM(amount),0) FROM expenses WHERE date LIKE ?", (prefix + "%",))
            exp = self.db.cursor.fetchone()[0]
            
            total_rev = (s_rev or 0.0) + (m_rev or 0.0) + (t_comm or 0.0)
            total_cost = (s_cogs or 0.0) + (m_cost or 0.0) + (exp or 0.0)
            net_profit = total_rev - total_cost
            ops_count = (s_count or 0) + (m_count or 0) + (t_count or 0)
            
            return {
                "rev": total_rev,
                "cost": total_cost,
                "profit": net_profit,
                "ops": ops_count,
                "sales_rev": s_rev or 0.0,
                "maint_rev": m_rev or 0.0,
                "trans_comm": t_comm or 0.0
            }
            
        cur_stats = get_month_stats(cur_prefix)
        prev_stats = get_month_stats(prev_prefix)
        
        grid_c = ctk.CTkFrame(comp_frame, fg_color="transparent"); grid_c.pack(fill="x", padx=15, pady=5)
        
        def create_stat_card(parent, title, cur_val, prev_val, is_currency=True):
            card = ctk.CTkFrame(parent, fg_color="#FAFAFA", corner_radius=10, border_width=1, border_color="#E0E0E0")
            card.pack(side="right", fill="both", expand=True, padx=5, pady=5)
            ctk.CTkLabel(card, text=fix_arabic(title, for_ui=True), font=("Arial", 12, "bold"), text_color="#555555").pack(pady=(5,2))
            
            cur_str = f"{cur_val:.2f} {CURRENCY}" if is_currency else f"{cur_val}"
            prev_str = f"{prev_val:.2f} {CURRENCY}" if is_currency else f"{prev_val}"
            
            ctk.CTkLabel(card, text=fix_arabic(f"الحالي: {cur_str}", for_ui=True), font=FONT_BOLD, text_color=COLOR_CRIMSON).pack(pady=1)
            ctk.CTkLabel(card, text=fix_arabic(f"السابق: {prev_str}", for_ui=True), font=("Arial", 11), text_color="#777777").pack(pady=(1,5))
            
        create_stat_card(grid_c, "إجمالي الإيرادات", cur_stats["rev"], prev_stats["rev"])
        create_stat_card(grid_c, "صافي الأرباح", cur_stats["profit"], prev_stats["profit"])
        create_stat_card(grid_c, "إجمالي المصاريف والتكاليف", cur_stats["cost"], prev_stats["cost"])
        create_stat_card(grid_c, "عدد العمليات والحركات", cur_stats["ops"], prev_stats["ops"], is_currency=False)
        
        # Mini Canvas Chart for visual comparison
        chart_frame = ctk.CTkFrame(comp_frame, fg_color="#FAFAFA", corner_radius=10, border_width=1, border_color="#E0E0E0", height=130)
        chart_frame.pack(fill="x", padx=15, pady=(5, 12))
        chart_frame.pack_propagate(False)
        
        ctk.CTkLabel(chart_frame, text=fix_arabic("مقارنة مرئية: إيرادات المبيعات، الصيانة، والحوالات (الشهر الحالي مقابل السابق)", for_ui=True), font=("Arial", 11, "bold"), text_color="#444444").pack(pady=4)
        
        canvas_w, canvas_h = 600, 75
        chart_canvas = ctk.CTkCanvas(chart_frame, width=canvas_w, height=canvas_h, bg="#FAFAFA", highlightthickness=0)
        chart_canvas.pack(pady=2)
        
        # Draw comparative bars
        max_v = max(cur_stats["rev"], prev_stats["rev"], 1.0)
        scale = 50.0 / max_v
        
        # Previous Month Bar group
        chart_canvas.create_text(120, 12, text=fix_arabic(f"الشهر السابق ({prev_prefix})", for_ui=True), font=("Arial", 10, "bold"), fill="#666666")
        p_sales_h = cur_stats["sales_rev"] * scale # Using prev stats
        # Let's compute actual prev bars
        p_s = prev_stats["sales_rev"] * scale
        p_m = prev_stats["maint_rev"] * scale
        p_t = prev_stats["trans_comm"] * scale
        
        chart_canvas.create_rectangle(70, 65 - p_s, 95, 65, fill="#9E9E9E", outline="")
        chart_canvas.create_rectangle(105, 65 - p_m, 130, 65, fill="#757575", outline="")
        chart_canvas.create_rectangle(140, 65 - p_t, 165, 65, fill="#424242", outline="")
        chart_canvas.create_text(118, 72, text=f"{prev_stats['rev']:.1f}", font=("Arial", 9), fill="#555555")
        
        # Current Month Bar group
        chart_canvas.create_text(420, 12, text=fix_arabic(f"الشهر الحالي ({cur_prefix})", for_ui=True), font=("Arial", 10, "bold"), fill=COLOR_CRIMSON)
        c_s = cur_stats["sales_rev"] * scale
        c_m = cur_stats["maint_rev"] * scale
        c_t = cur_stats["trans_comm"] * scale
        
        chart_canvas.create_rectangle(370, 65 - c_s, 395, 65, fill="#C44A52", outline="")
        chart_canvas.create_rectangle(405, 65 - c_m, 430, 65, fill="#A33B43", outline="")
        chart_canvas.create_rectangle(440, 65 - c_t, 465, 65, fill="#822C34", outline="")
        chart_canvas.create_text(418, 72, text=f"{cur_stats['rev']:.1f}", font=("Arial", 9, "bold"), fill=COLOR_CRIMSON)
        
        # Legend
        leg_f = ctk.CTkFrame(chart_frame, fg_color="transparent")
        leg_f.pack(fill="x", padx=10)
        ctk.CTkLabel(leg_f, text=fix_arabic("◼ مبيعات  ◼ صيانة  ◼ عمولات حوالات", for_ui=True), font=("Arial", 10), text_color="#555555").pack()

        # Financial Policies Panel (V112)
        p_frame = ctk.CTkFrame(self.main_view, fg_color="#F5F5F5", corner_radius=15, border_width=1, border_color="#E0E0E0")
        p_frame.pack(fill="x", padx=15, pady=(5, 15))
        
        ctk.CTkLabel(p_frame, text=fix_arabic("إعدادات العمولات ونقاط الولاء", for_ui=True), font=FONT_BOLD, text_color=COLOR_CRIMSON).pack(pady=10)
        
        row1 = ctk.CTkFrame(p_frame, fg_color="transparent"); row1.pack(fill="x", padx=20, pady=5)
        
        # Fetch current settings
        s = {k: v for k, v in self.db.cursor.execute("SELECT key, value FROM settings").fetchall()}
        
        # Commission 1
        self.p_v1 = ctk.CTkEntry(row1, width=70, justify="center"); self.p_v1.insert(0, s.get('comm_val1', '0.5')); self.p_v1.pack(side="right", padx=5)
        ctk.CTkLabel(row1, text=fix_arabic("العمولة:", for_ui=True), font=FONT_NORMAL_BOLD).pack(side="right", padx=2)
        self.p_l1 = ctk.CTkEntry(row1, width=70, justify="center"); self.p_l1.insert(0, s.get('comm_limit1', '50')); self.p_l1.pack(side="right", padx=5)
        ctk.CTkLabel(row1, text=fix_arabic("إذا كان المبلغ أقل من:", for_ui=True), font=FONT_NORMAL_BOLD).pack(side="right", padx=2)
        
        ctk.CTkLabel(row1, text="  |  ", text_color="#CCC").pack(side="right", padx=10)
        
        # Commission 2
        self.p_v2 = ctk.CTkEntry(row1, width=70, justify="center"); self.p_v2.insert(0, s.get('comm_val2', '1.0')); self.p_v2.pack(side="right", padx=5)
        ctk.CTkLabel(row1, text=fix_arabic("العمولة:", for_ui=True), font=FONT_NORMAL_BOLD).pack(side="right", padx=2)
        self.p_l2 = ctk.CTkEntry(row1, width=70, justify="center"); self.p_l2.insert(0, s.get('comm_limit2', '100')); self.p_l2.pack(side="right", padx=5)
        ctk.CTkLabel(row1, text=fix_arabic("بين الشريحة الأولى و:", for_ui=True), font=FONT_NORMAL_BOLD).pack(side="right", padx=2)

        row2 = ctk.CTkFrame(p_frame, fg_color="transparent"); row2.pack(fill="x", padx=20, pady=5)
        
        # Commission 3
        self.p_v3 = ctk.CTkEntry(row2, width=70, justify="center"); self.p_v3.insert(0, s.get('comm_val3', '1.5')); self.p_v3.pack(side="right", padx=5)
        ctk.CTkLabel(row2, text=fix_arabic("العمولة:", for_ui=True), font=FONT_NORMAL_BOLD).pack(side="right", padx=2)
        ctk.CTkLabel(row2, text=fix_arabic("إذا كان المبلغ أعلى من ذلك:", for_ui=True), font=FONT_NORMAL_BOLD).pack(side="right", padx=2)
        
        ctk.CTkLabel(row2, text="  |  ", text_color="#CCC").pack(side="right", padx=10)
        
        # Welcome Points
        self.p_points = ctk.CTkEntry(row2, width=70, justify="center"); self.p_points.insert(0, s.get('reg_points', '20')); self.p_points.pack(side="right", padx=5)
        ctk.CTkLabel(row2, text=fix_arabic("نقاط الهدية للعميل الجديد:", for_ui=True), font=FONT_NORMAL_BOLD).pack(side="right", padx=2)
        
        row3 = ctk.CTkFrame(p_frame, fg_color="transparent"); row3.pack(fill="x", padx=20, pady=5)
        # Loyalty Multipliers
        self.p_trans = ctk.CTkEntry(row3, width=60, justify="center"); self.p_trans.insert(0, s.get('points_transfer', '2')); self.p_trans.pack(side="right", padx=5)
        ctk.CTkLabel(row3, text=fix_arabic("نقاط الحوالة/الفاتورة:", for_ui=True), font=FONT_NORMAL_BOLD).pack(side="right", padx=2)
        
        self.p_maint = ctk.CTkEntry(row3, width=60, justify="center"); self.p_maint.insert(0, s.get('points_maint', '5')); self.p_maint.pack(side="right", padx=5)
        ctk.CTkLabel(row3, text=fix_arabic("نقاط الصيانة:", for_ui=True), font=FONT_NORMAL_BOLD).pack(side="right", padx=2)
        
        self.p_sale = ctk.CTkEntry(row3, width=60, justify="center"); self.p_sale.insert(0, s.get('points_sale', '10')); self.p_sale.pack(side="right", padx=5)
        ctk.CTkLabel(row3, text=fix_arabic("نقاط المبيعات (لكل دينار):", for_ui=True), font=FONT_NORMAL_BOLD).pack(side="right", padx=2)

        ctk.CTkButton(p_frame, text=fix_arabic("حفظ السياسات المالية", for_ui=True), command=self.save_financial_policies, font=FONT_BOLD, fg_color="#2E7D32", height=40, width=200).pack(pady=10)
        


    def _operation_where(self, start, end, user):
        where, params = self.date_filter("date", start, end)
        user = (user or "").strip()
        all_label = fix_arabic("الكل", for_ui=True)
        if user and user != all_label:
            where = (where + " AND " if where else "WHERE ") + "user=?"
            params.append(user)
        return where, params

    def refresh_operations_tree(self):
        for i in self.ops_tree.get_children():
            self.ops_tree.delete(i)
        try:
            start, end = self.op_from.get().strip(), self.op_to.get().strip()
            user = self.op_user.get().strip()
            where, params = self._operation_where(start, end, user)
            rows = []
            queries = [
                ("sales", f"SELECT user, COALESCE(payment_method,'Cash'), total, COALESCE(name,''), 'مبيعات', date, id FROM sales {where} ORDER BY date DESC, id DESC LIMIT 200", params),
                ("maintenance", f"SELECT user, COALESCE(payment_method,'Cash'), revenue, TRIM(COALESCE(device_name,'') || CASE WHEN COALESCE(repair_desc,'')<>'' THEN ' - ' || repair_desc ELSE '' END), 'صيانة', date, id FROM maintenance {where} ORDER BY date DESC, id DESC LIMIT 200", params),
                ("transfers", f"SELECT user, COALESCE(payment_method,'Cash'), CASE WHEN type='خروج حوالة' THEN (amount - commission) ELSE (amount + commission) END, TRIM(COALESCE(type,'') || CASE WHEN COALESCE(reference,'')<>'' THEN ' - ' || reference ELSE '' END), 'حوالات/فواتير', date, id FROM transfers {where} ORDER BY date DESC, id DESC LIMIT 200", params),
                ("purchases", f"SELECT COALESCE(user,'-'), COALESCE(funding_source, 'صندوق المحل (نقدي)'), (qty * cost), TRIM(COALESCE(name,'') || CASE WHEN COALESCE(supplier,'')<>'' THEN ' - ' || supplier ELSE '' END), 'مشتريات', date, id FROM purchases {where} ORDER BY date DESC, id DESC LIMIT 200", params),
                ("expenses", f"SELECT COALESCE(user,'-'), 'Cash', amount, COALESCE(desc,''), 'مصروف', date, id FROM expenses {where} ORDER BY date DESC, id DESC LIMIT 200", params),
            ]
            for source, query, query_params in queries:
                self.db.cursor.execute(query, list(query_params))
                rows.extend((source, *row) for row in self.db.cursor.fetchall())
            rows.sort(key=lambda row: (row[6] or "", int(row[7] or 0)), reverse=True)
            for source, user_name, payment, total, desc, op_type, date, rid in rows:
                self.ops_tree.insert("", "end", iid=f"{source}:{rid}", values=(source, user_name or "-", payment or "Cash", f"{float(total or 0):.2f}", fix_arabic(desc or "", for_ui=True), fix_arabic(op_type, for_ui=True), date or "", rid))
        except (ValueError, sqlite3.Error) as exc:
            self.show_msg("تعذر تحميل العمليات", str(exc))

    def _adjust_customer_points(self, phone, delta):
        if phone and delta:
            self.db.cursor.execute("UPDATE customers SET points=MAX(0, points + ?) WHERE phone=?", (int(delta), phone))

    def delete_operation_record(self):
        selected = self.ops_tree.selection()
        if not selected:
            self.show_msg("تنبيه", "يرجى تحديد عملية للحذف")
            return
        source, rid_text = str(selected[0]).split(":", 1)
        rid = int(rid_text)
        if not messagebox.askyesno(str("تأكيد الحذف"), str("سيتم عكس أثر العملية على المخزون والتقارير والرصيد. هل تريد المتابعة؟")):
            return
        try:
            if source == "sales":
                row = self.db.cursor.execute("SELECT code, qty, total, customer_phone FROM sales WHERE id=?", (rid,)).fetchone()
                if not row: raise ValueError("عملية البيع غير موجودة")
                self.db.cursor.execute("UPDATE products SET stock=stock+? WHERE code=?", (int(row[1] or 0), row[0]))
                self._adjust_customer_points(row[3], -int(float(row[2] or 0) * 10))
                self.db.cursor.execute("DELETE FROM sales WHERE id=?", (rid,))
            elif source == "maintenance":
                row = self.db.cursor.execute("SELECT client_phone FROM maintenance WHERE id=?", (rid,)).fetchone()
                if not row: raise ValueError("عملية الصيانة غير موجودة")
                self._adjust_customer_points(row[0], -5)
                self.db.cursor.execute("DELETE FROM maintenance WHERE id=?", (rid,))
            elif source == "transfers":
                row = self.db.cursor.execute("SELECT client_phone FROM transfers WHERE id=?", (rid,)).fetchone()
                if not row: raise ValueError("عملية الحوالة غير موجودة")
                self._adjust_customer_points(row[0], -2)
                self.db.cursor.execute("DELETE FROM transfers WHERE id=?", (rid,))
            elif source == "purchases":
                row = self.db.cursor.execute("SELECT code, qty, cost, supplier FROM purchases WHERE id=?", (rid,)).fetchone()
                if not row: raise ValueError("عملية الشراء غير موجودة")
                stock_row = self.db.cursor.execute("SELECT stock FROM products WHERE code=?", (row[0],)).fetchone()
                if not stock_row or int(stock_row[0] or 0) < int(row[1] or 0):
                    raise ValueError("لا يمكن حذف الشراء لأن المخزون الحالي أقل من الكمية المشتراة")
                self.db.cursor.execute("UPDATE products SET stock=stock-? WHERE code=?", (int(row[1] or 0), row[0]))
                if row[3]: self.db.cursor.execute("UPDATE suppliers SET balance=balance-? WHERE name=?", (float(row[1] or 0) * float(row[2] or 0), row[3]))
                self.db.cursor.execute("DELETE FROM purchases WHERE id=?", (rid,))
            elif source == "expenses":
                if not self.db.cursor.execute("DELETE FROM expenses WHERE id=?", (rid,)).rowcount:
                    raise ValueError("المصروف غير موجود")
            else:
                raise ValueError("نوع العملية غير معروف")
            self.db.conn.commit()
            self.log_action("حذف عملية", source, f"المعرف: {rid}")
            self.show_msg("نجاح", "تم حذف العملية وعكس أثرها على الحسابات والمخزون")
            self.refresh_operations_tree()
        
        except (ValueError, sqlite3.Error) as exc:
            self.db.conn.rollback()
            self.show_msg("تعذر الحذف", str(exc))

    def _edit_field(self, parent, label, value="", secret=False):
        ctk.CTkLabel(parent, text=fix_arabic(label, for_ui=True), font=FONT_NORMAL_BOLD).pack(anchor="e", padx=25, pady=(7, 2))
        entry = ctk.CTkEntry(parent, font=FONT_NORMAL_BOLD, justify="right", height=38, show="*" if secret else "")
        entry.pack(fill="x", padx=20, pady=(0, 4))
        if value is not None: entry.insert(0, str(value))
        return entry

    def edit_operation_record_ui(self):
        selected = self.ops_tree.selection()
        if not selected:
            self.show_msg("تنبيه", "يرجى تحديد عملية للتعديل")
            return
        source, rid_text = str(selected[0]).split(":", 1)
        rid = int(rid_text)
        win = ctk.CTkToplevel(self); win.title(fix_arabic("تعديل العملية", is_title=True)); win.geometry("560x760"); win.attributes("-topmost", True); win.grab_set()
        ctk.CTkLabel(win, text=fix_arabic(f"تعديل {source} رقم {rid}", for_ui=True), font=FONT_BOLD, text_color=COLOR_CRIMSON).pack(pady=12)
        fields = {}
        combos = {}
        try:
            if source == "sales":
                row = self.db.cursor.execute("SELECT qty, price FROM sales WHERE id=?", (rid,)).fetchone()
                if not row: raise ValueError("عملية البيع غير موجودة")
                fields["qty"] = self._edit_field(win, "الكمية", row[0])
                fields["price"] = self._edit_field(win, "سعر القطعة", row[1])
            elif source == "maintenance":
                row = self.db.cursor.execute("SELECT client_name, client_phone, device_name, repair_desc, revenue, internal_cost, payment_method FROM maintenance WHERE id=?", (rid,)).fetchone()
                if not row: raise ValueError("عملية الصيانة غير موجودة")
                for key, label, value in zip(("client", "phone", "device", "desc", "revenue", "cost"), ("اسم العميل", "الهاتف", "الجهاز", "وصف الإصلاح", "المبلغ", "تكلفة القطع"), row[:6]): fields[key] = self._edit_field(win, label, value)
                ctk.CTkLabel(win, text=fix_arabic("طريقة الدفع", for_ui=True), font=FONT_NORMAL_BOLD).pack(anchor="e", padx=25, pady=(7, 2))
                combos["payment"] = ctk.CTkComboBox(win, values=["Cash", "Visa", "CLIQ"], font=FONT_NORMAL_BOLD, height=38); combos["payment"].pack(fill="x", padx=20, pady=(0, 4)); combos["payment"].set(row[6] or "Cash")
            elif source == "transfers":
                row = self.db.cursor.execute("SELECT type, client_name, client_phone, amount, commission, reference, payment_method FROM transfers WHERE id=?", (rid,)).fetchone()
                if not row: raise ValueError("عملية الحوالة غير موجودة")
                ctk.CTkLabel(win, text=fix_arabic("نوع الخدمة", for_ui=True), font=FONT_NORMAL_BOLD).pack(anchor="e", padx=25, pady=(7, 2))
                type_values = [fix_arabic(x, for_ui=True) for x in ["خروج حوالة", "دخول حوالة", "دفع فاتورة"]]
                combos["type"] = ctk.CTkComboBox(win, values=type_values, font=FONT_NORMAL_BOLD, height=38); combos["type"].pack(fill="x", padx=20, pady=(0, 4)); combos["type"].set(fix_arabic(row[0] or "خروج حوالة", for_ui=True))
                for key, label, value in zip(("client", "phone", "amount", "commission", "reference"), ("اسم العميل", "الهاتف", "القيمة", "العمولة", "المرجع"), (row[1], row[2], row[3], row[4], row[5])): fields[key] = self._edit_field(win, label, value)
                ctk.CTkLabel(win, text=fix_arabic("طريقة الدفع", for_ui=True), font=FONT_NORMAL_BOLD).pack(anchor="e", padx=25, pady=(7, 2))
                combos["payment"] = ctk.CTkComboBox(win, values=["Cash", "Visa", "CLIQ"], font=FONT_NORMAL_BOLD, height=38); combos["payment"].pack(fill="x", padx=20, pady=(0, 4)); combos["payment"].set(row[6] or "Cash")
            elif source == "purchases":
                row = self.db.cursor.execute("SELECT qty, cost, supplier FROM purchases WHERE id=?", (rid,)).fetchone()
                if not row: raise ValueError("عملية الشراء غير موجودة")
                for key, label, value in zip(("qty", "cost", "supplier"), ("الكمية", "تكلفة القطعة", "المورد"), row): fields[key] = self._edit_field(win, label, value)
            elif source == "expenses":
                row = self.db.cursor.execute("SELECT desc, amount FROM expenses WHERE id=?", (rid,)).fetchone()
                if not row: raise ValueError("المصروف غير موجود")
                fields["desc"] = self._edit_field(win, "وصف المصروف", row[0])
                fields["amount"] = self._edit_field(win, "المبلغ", row[1])
            else:
                raise ValueError("نوع العملية غير معروف")
        except (ValueError, sqlite3.Error) as exc:
            win.destroy(); self.show_msg("تعذر فتح العملية", str(exc)); return

        def save_edit():
            try:
                if source == "sales":
                    new_qty = self.positive_integer(fields["qty"].get(), "الكمية")
                    new_price = self.positive_number(fields["price"].get(), "سعر القطعة", allow_zero=True)
                    old = self.db.cursor.execute("SELECT code, qty, total, customer_phone FROM sales WHERE id=?", (rid,)).fetchone()
                    stock = self.db.cursor.execute("SELECT stock FROM products WHERE code=?", (old[0],)).fetchone()
                    diff = new_qty - int(old[1] or 0)
                    if not stock or int(stock[0] or 0) < diff: raise ValueError("المخزون غير كافٍ للكمية الجديدة")
                    self.db.cursor.execute("UPDATE products SET stock=stock-? WHERE code=?", (diff, old[0]))
                    new_total = new_qty * new_price
                    self.db.cursor.execute("UPDATE sales SET qty=?, price=?, total=? WHERE id=?", (new_qty, new_price, new_total, rid))
                    self._adjust_customer_points(old[3], int(new_total * 10) - int(float(old[2] or 0) * 10))
                elif source == "maintenance":
                    revenue = self.positive_number(fields["revenue"].get(), "مبلغ الصيانة", allow_zero=True)
                    cost = self.positive_number(fields["cost"].get(), "تكلفة القطع", allow_zero=True)
                    self.db.cursor.execute("UPDATE maintenance SET client_name=?, client_phone=?, device_name=?, repair_desc=?, revenue=?, internal_cost=?, payment_method=? WHERE id=?", (fields["client"].get().strip(), fields["phone"].get().strip(), fields["device"].get().strip(), fields["desc"].get().strip(), revenue, cost, combos["payment"].get(), rid))
                elif source == "transfers":
                    raw_type = combos["type"].get()
                    raw_types = ["خروج حوالة", "دخول حوالة", "دفع فاتورة"]
                    transfer_type = next((x for x in raw_types if fix_arabic(x, for_ui=True) == raw_type), raw_types[0])
                    amount = self.positive_number(fields["amount"].get(), "القيمة")
                    commission = self.positive_number(fields["commission"].get(), "العمولة", allow_zero=True)
                    self.db.cursor.execute("UPDATE transfers SET type=?, client_name=?, client_phone=?, amount=?, commission=?, reference=?, payment_method=? WHERE id=?", (transfer_type, fields["client"].get().strip(), fields["phone"].get().strip(), amount, commission, fields["reference"].get().strip(), combos["payment"].get(), rid))
                elif source == "purchases":
                    new_qty = self.positive_integer(fields["qty"].get(), "الكمية")
                    new_cost = self.positive_number(fields["cost"].get(), "تكلفة القطعة")
                    new_supplier = fields["supplier"].get().strip()
                    old = self.db.cursor.execute("SELECT code, qty, cost, supplier FROM purchases WHERE id=?", (rid,)).fetchone()
                    stock = self.db.cursor.execute("SELECT stock FROM products WHERE code=?", (old[0],)).fetchone()
                    diff = new_qty - int(old[1] or 0)
                    if not stock or int(stock[0] or 0) < diff: raise ValueError("المخزون الحالي لا يسمح بهذه الكمية")
                    self.db.cursor.execute("UPDATE products SET stock=stock+?, buy_price=? WHERE code=?", (-diff, new_cost, old[0]))
                    old_total, new_total = int(old[1] or 0) * float(old[2] or 0), new_qty * new_cost
                    if old[3]: self.db.cursor.execute("UPDATE suppliers SET balance=balance-? WHERE name=?", (old_total, old[3]))
                    if new_supplier: self.db.cursor.execute("INSERT INTO suppliers (name, balance) VALUES (?, ?) ON CONFLICT(name) DO UPDATE SET balance=balance+excluded.balance", (new_supplier, new_total))
                    self.db.cursor.execute("UPDATE purchases SET qty=?, cost=?, supplier=? WHERE id=?", (new_qty, new_cost, new_supplier, rid))
                else:
                    amount = self.positive_number(fields["amount"].get(), "المبلغ", allow_zero=True)
                    self.db.cursor.execute("UPDATE expenses SET desc=?, amount=? WHERE id=?", (fields["desc"].get().strip(), amount, rid))
                self.db.conn.commit()
                self.log_action("تعديل عملية", source, f"المعرف: {rid}")
                win.destroy(); self.show_msg("نجاح", "تم تعديل العملية وتحديث أثرها المحاسبي"); self.refresh_operations_tree()
        

            except (ValueError, sqlite3.Error) as exc:
                self.db.conn.rollback(); self.show_msg("تعذر حفظ التعديل", str(exc))
        ctk.CTkButton(win, text=fix_arabic("حفظ التعديل", for_ui=True), command=save_edit, font=FONT_BOLD, fg_color="#2e7d32", height=45).pack(fill="x", padx=20, pady=20)

    def refresh_audit_logs(self):
        for i in self.audit_tree.get_children(): self.audit_tree.delete(i)
        self.db.cursor.execute("SELECT details, entity, action, time, date, username FROM audit_logs ORDER BY id DESC LIMIT 1000")
        for row in self.db.cursor.fetchall():
            self.audit_tree.insert("", "end", values=(fix_arabic(row[0] or "", for_ui=True), row[1], fix_arabic(row[2], for_ui=True), row[3], row[4], row[5]))

    def ui_customers(self):
        for w in self.main_view.winfo_children(): w.destroy()
        self.create_header("إدارة العملاء")
        top = ctk.CTkFrame(self.main_view, fg_color="transparent"); top.pack(fill="x", padx=20, pady=10)
        self.c_search = ctk.CTkEntry(top, placeholder_text=fix_arabic("بحث بالاسم...", for_ui=True), height=45, justify="right", corner_radius=10); self.c_search.pack(side="right", padx=10, expand=True, fill="x")
        ctk.CTkButton(top, text=fix_arabic("بحث", for_ui=True), command=self.refresh_customers, font=FONT_BOLD, width=100, height=45, fg_color=COLOR_CRIMSON).pack(side="right", padx=5)
        ctk.CTkButton(top, text=fix_arabic("إدارة ملاحظة العميل", for_ui=True), command=self.open_customer_note_manager, font=FONT_BOLD, height=45, fg_color="#6A1B9A", hover_color="#4A148C").pack(side="right", padx=5)
        ctk.CTkButton(top, text=fix_arabic("تصدير إكسل", for_ui=True), command=self.export_customers, font=FONT_BOLD, height=45, fg_color="#1565C0").pack(side="left", padx=5)
        ctk.CTkLabel(self.main_view, text=fix_arabic("اضغط مرتين على العميل لرؤية السجل الكامل (CRM)", for_ui=True), font=FONT_NORMAL_BOLD, text_color="gray").pack()
        self.c_tree = ttk.Treeview(self.main_view, columns=("note", "points", "phone", "name"), show="headings")
        for col, head in zip(self.c_tree["columns"], ["الملاحظة التنبيهية", "النقاط", "الهاتف", "الاسم"]): self.c_tree.heading(col, text=fix_arabic(head, for_ui=True))
        self.c_tree.pack(fill="both", expand=True, padx=25, pady=10)
        self.c_tree.bind("<Double-1>", lambda e: self.show_customer_history())
        self.refresh_customers()

    def open_customer_note_manager(self):
        sel = self.c_tree.selection()
        if not sel:
            self.show_msg("تنبيه", "يرجى اختيار عميل من الجدول أولاً")
            return
        vals = self.c_tree.item(sel[0])['values']
        phone = str(vals[2] or "").strip()
        c_res = self.db.cursor.execute("SELECT name FROM customers WHERE phone=?", (phone,)).fetchone()
        name = str(c_res[0] if c_res and c_res[0] else "").strip()
        if not name:
            disp_name = str(vals[3] or "").strip()
            name = disp_name[::-1] if disp_name else phone
        
        win = ctk.CTkToplevel(self); win.title(fix_arabic(f"إدارة ملاحظة العميل: {name}", is_title=True)); win.geometry("480x450"); win.attributes("-topmost", True); win.grab_set()
        ctk.CTkLabel(win, text=fix_arabic(f"الملاحظة التنبيهية للعميل: {name}", for_ui=True), font=FONT_BOLD, text_color=COLOR_CRIMSON).pack(pady=15)
        ctk.CTkLabel(win, text=fix_arabic(f"رقم الهاتف: {phone}", for_ui=True), font=FONT_NORMAL_BOLD).pack(pady=5)
        self.db.cursor.execute("SELECT note FROM customer_notes WHERE phone=?", (phone,))
        res = self.db.cursor.fetchone()
        current_note = res[0] if res else ""
        ctk.CTkLabel(win, text=fix_arabic("نص الملاحظة (ستظهر كمنبه للموظف عند إدخال رقم الهاتف):", for_ui=True), font=FONT_NORMAL_BOLD).pack(anchor="e", padx=30, pady=(10, 2))
        
        # Note textbox with right-to-left typing support
        note_text = ctk.CTkTextbox(win, height=120, font=FONT_NORMAL_BOLD)
        note_text.pack(fill="x", padx=25, pady=5)
        try:
            note_text._textbox.tag_configure("rtl", justify="right")
            note_text._textbox.configure(insertbackground="black")
        except Exception:
            pass
            
        if current_note:
            note_text.insert("1.0", current_note)
        try:
            note_text._textbox.tag_add("rtl", "1.0", "end")
        except Exception:
            pass
            
        def save_note():
            txt = note_text.get("1.0", "end-1c").strip()
            try:
                if txt:
                    self.db.cursor.execute("INSERT OR REPLACE INTO customer_notes (phone, note, updated_at) VALUES (?, ?, datetime('now'))", (phone, txt))
                    self.db.conn.commit()
                    self.log_action("تحديث ملاحظة عميل", "customer_notes", f"الهاتف: {phone}")
                    self.show_msg("نجاح", "تم حفظ الملاحظة التنبيهية بنجاح")
                    win.destroy(); self.refresh_customers()
                else:
                    delete_note()
            except sqlite3.Error as exc:
                self.db.conn.rollback(); self.show_msg("تعذر الحفظ", str(exc))

        def delete_note():
            try:
                self.db.cursor.execute("DELETE FROM customer_notes WHERE phone=?", (phone,))
                self.db.conn.commit()
                self.log_action("حذف ملاحظة عميل", "customer_notes", f"الهاتف: {phone}")
                self.show_msg("نجاح", "تم حذف الملاحظة بنجاح")
                win.destroy(); self.refresh_customers()
            except sqlite3.Error as exc:
                self.db.conn.rollback(); self.show_msg("تعذر الحذف", str(exc))

        btn_f = ctk.CTkFrame(win, fg_color="transparent")
        btn_f.pack(pady=15, fill="x", padx=25)
        ctk.CTkButton(btn_f, text=fix_arabic("حفظ الملاحظة", for_ui=True), command=save_note, font=FONT_BOLD, fg_color="#2e7d32", height=42).pack(side="right", expand=True, fill="x", padx=5)
        ctk.CTkButton(btn_f, text=fix_arabic("إزالة الملاحظة", for_ui=True), command=delete_note, font=FONT_BOLD, fg_color="#C62828", height=42).pack(side="right", expand=True, fill="x", padx=5)

    def send_whatsapp(self, phone, message):
        if not phone:
            return
        clean_ph = re.sub(r'\D', '', phone)
        if clean_ph.startswith('0'):
            clean_ph = '962' + clean_ph[1:]
        elif not clean_ph.startswith('962') and len(clean_ph) == 9:
            clean_ph = '962' + clean_ph
        url = f"https://wa.me/{clean_ph}?text={urllib.parse.quote(message)}"
        try:
            webbrowser.open(url)
            # Fully automated image attachment simulation in background thread
            import threading, time
            def auto_paste_send():
                time.sleep(5) # Wait for browser / WhatsApp Web to load
                try:
                    import pyautogui
                    pyautogui.hotkey('ctrl', 'v')
                    time.sleep(1.5)
                    pyautogui.press('enter')
                except:
                    pass
            threading.Thread(target=auto_paste_send, daemon=True).start()
        except Exception as e:
            self.show_msg("تنبيه", f"تعذر فتح واتساب: {str(e)}")

    def show_customer_history(self):
        sel = self.c_tree.selection()
        if not sel: return
        vals = self.c_tree.item(sel[0])['values']
        phone = str(vals[2] or "").strip()
        p_alt = phone[1:] if phone.startswith('0') else '0' + phone
        
        c_res = self.db.cursor.execute("SELECT name FROM customers WHERE phone=? OR phone=?", (phone, p_alt)).fetchone()
        raw_db_name = str(c_res[0] if c_res and c_res[0] else "").strip()
        
        # Display name for window title and header
        name = raw_db_name
        if not name:
            disp_name = str(vals[3] or "").strip()
            name = disp_name[::-1] if disp_name else phone
        
        win = ctk.CTkToplevel(self); win.title(fix_arabic(f"سجل العميل: {name}", is_title=True)); win.geometry("850x600"); win.attributes("-topmost", True); win.grab_set()
        ctk.CTkLabel(win, text=fix_arabic(f"تاريخ معاملات العميل: {name} ({phone})", for_ui=True), font=FONT_BOLD, text_color=COLOR_CRIMSON).pack(pady=10)
        tabs = ctk.CTkTabview(win, corner_radius=15); tabs.pack(fill="both", expand=True, padx=10, pady=10)
        t1, t2, t3 = tabs.add(fix_arabic("المشتريات", for_ui=True)), tabs.add(fix_arabic("الصيانة", for_ui=True)), tabs.add(fix_arabic("الحوالات والفواتير", for_ui=True))
        
        # 1. Sales / Purchases tab
        tr1 = ttk.Treeview(t1, columns=("payment", "total", "qty", "name", "date"), show="headings")
        for c, h in zip(tr1["columns"], ["الدفع", "الإجمالي", "الكمية", "المنتج", "التاريخ"]): tr1.heading(c, text=fix_arabic(h, for_ui=True))
        tr1.pack(fill="both", expand=True)
        
        sales_query = """
            SELECT payment_method, total, qty, name, date FROM sales 
            WHERE customer_phone=? OR customer_phone=? 
               OR customer_phone IN (SELECT phone FROM customers WHERE name=? OR name=?)
        """
        self.db.cursor.execute(sales_query, (phone, p_alt, name, raw_db_name))
        [tr1.insert("", "end", values=(r[0] or "Cash", f"{float(r[1] or 0):.2f}", r[2], fix_arabic(r[3], for_ui=True), r[4])) for r in self.db.cursor.fetchall()]
        
        # 2. Maintenance tab
        tr2 = ttk.Treeview(t2, columns=("payment", "revenue", "desc", "device", "date"), show="headings")
        for c, h in zip(tr2["columns"], ["الدفع", "المبلغ", "وصف الإصلاح", "الجهاز", "التاريخ"]): tr2.heading(c, text=fix_arabic(h, for_ui=True))
        tr2.pack(fill="both", expand=True)
        
        maint_query = """
            SELECT payment_method, revenue, repair_desc, device_name, date FROM maintenance 
            WHERE client_phone=? OR client_phone=? 
               OR client_name=? OR client_name=?
        """
        self.db.cursor.execute(maint_query, (phone, p_alt, name, raw_db_name))
        [tr2.insert("", "end", values=(r[0] or "Cash", f"{float(r[1] or 0):.2f}", fix_arabic(r[2], for_ui=True), fix_arabic(r[3], for_ui=True), r[4])) for r in self.db.cursor.fetchall()]
        
        # 3. Transfers & Bill Payments tab
        tr3 = ttk.Treeview(t3, columns=("payment", "ref", "comm", "amount", "type", "date"), show="headings")
        for c, h in zip(tr3["columns"], ["الدفع", "المرجع", "العمولة", "المبلغ", "النوع", "التاريخ"]): tr3.heading(c, text=fix_arabic(h, for_ui=True))
        tr3.pack(fill="both", expand=True)
        
        trans_query = """
            SELECT payment_method, reference, commission, amount, type, date FROM transfers 
            WHERE client_phone=? OR client_phone=? 
               OR client_name=? OR client_name=?
        """
        self.db.cursor.execute(trans_query, (phone, p_alt, name, raw_db_name))
        [tr3.insert("", "end", values=(r[0] or "Cash", r[1] or "-", f"{float(r[2] or 0):.2f}", f"{float(r[3] or 0):.2f}", fix_arabic(r[4], for_ui=True), r[5])) for r in self.db.cursor.fetchall()]

    def ui_settings(self):
        for w in self.main_view.winfo_children(): w.destroy()
        self.create_header("إعدادات النظام وإدارة المستخدمين")
        # Use CTkFrame directly inside self.main_view for full downward expansion
        scroll = ctk.CTkFrame(self.main_view, fg_color="transparent"); scroll.pack(fill="both", expand=True, padx=20, pady=10)
        f_shop = ctk.CTkFrame(scroll, corner_radius=15, border_width=1, fg_color="#EEEEEE"); f_shop.pack(fill="x", pady=10, padx=10)
        ctk.CTkLabel(f_shop, text=fix_arabic("إعدادات المحل", for_ui=True), font=FONT_BOLD, text_color=COLOR_CRIMSON).pack(pady=10)
        self.db.cursor.execute("SELECT key, value FROM settings"); sets = {k: v for k, v in self.db.cursor.fetchall()}
        self.s_entries = {}
        for k, label in [('shop_name', "اسم المحل"), ('phone', "رقم الهاتف"), ('location', "الموقع")]:
            r = ctk.CTkFrame(f_shop, fg_color="transparent"); r.pack(fill="x", padx=40, pady=5)
            ctk.CTkLabel(r, text=fix_arabic(label, for_ui=True), font=FONT_NORMAL_BOLD, width=150, anchor="e").pack(side="right")
            e = ctk.CTkEntry(r, font=FONT_NORMAL_BOLD, justify="right", height=45, corner_radius=8); e.pack(side="right", fill="x", expand=True, padx=10)
            e.insert(0, sets.get(k, "")); self.s_entries[k] = e
        ctk.CTkButton(f_shop, text=fix_arabic("حفظ إعدادات المحل", for_ui=True), command=self.save_settings, font=FONT_BOLD, fg_color="#2e7d32", height=45, width=250).pack(pady=20)

        # Configurable Paths Management Panel (Database & Invoices folders)
        f_paths = ctk.CTkFrame(scroll, corner_radius=15, border_width=1, fg_color="#FDF2F2"); f_paths.pack(fill="x", pady=10, padx=10)
        ctk.CTkLabel(f_paths, text=fix_arabic("مسارات حفظ البيانات والفواتير", for_ui=True), font=FONT_BOLD, text_color=COLOR_CRIMSON).pack(pady=10)
        
        self.path_entries = {}
        current_db = str(self.db.db_path)
        curr_inv_row = self.db.cursor.execute("SELECT value FROM settings WHERE key='invoice_dir'").fetchone()
        current_inv = curr_inv_row[0] if curr_inv_row and curr_inv_row[0] else "invoices"

        for k, label, val in [('db_path', "مسار ملف قاعدة البيانات (SQLite):", current_db), ('invoice_dir', "مجلد حفظ صور الفواتير:", current_inv)]:
            r = ctk.CTkFrame(f_paths, fg_color="transparent"); r.pack(fill="x", padx=30, pady=6)
            ctk.CTkLabel(r, text=fix_arabic(label, for_ui=True), font=FONT_NORMAL_BOLD, width=220, anchor="e").pack(side="right")
            e = ctk.CTkEntry(r, font=FONT_NORMAL_BOLD, justify="right", height=42, corner_radius=8); e.pack(side="right", fill="x", expand=True, padx=10)
            e.insert(0, val)
            self.path_entries[k] = e
            
            def make_browse_cmd(entry_widget=e, is_file=(k=='db_path')):
                def browse():
                    from tkinter import filedialog
                    if is_file:
                        p = filedialog.asksaveasfilename(title="اختر مسار قاعدة البيانات", defaultextension=".db", filetypes=[("SQLite DB", "*.db"), ("All Files", "*.*")])
                    else:
                        p = filedialog.askdirectory(title="اختر مجلد الفواتير")
                    if p:
                        entry_widget.delete(0, 'end')
                        entry_widget.insert(0, p)
                return browse

            ctk.CTkButton(r, text=fix_arabic("استعراض...", for_ui=True), command=make_browse_cmd(), font=FONT_BOLD, width=100, height=42, fg_color="#1565C0").pack(side="left", padx=5)

        def save_paths_config():
            new_db = self.path_entries['db_path'].get().strip()
            new_inv = self.path_entries['invoice_dir'].get().strip()
            if not new_db or not new_inv:
                self.show_msg("خطأ", "لا يمكن ترك المسارات فارغة"); return
            try:
                Path("tcj_paths.cfg").write_text(new_db, encoding="utf-8")
                self.db.cursor.execute("INSERT OR REPLACE INTO settings (key, value) VALUES ('invoice_dir', ?)", (new_inv,))
                self.db.conn.commit()
                self.show_msg("نجاح", "تم حفظ مسارات التخزين بنجاح.\nملاحظة: لكي يتم تطبيق مسار قاعدة البيانات الجديد بالكامل، يُفضل إعادة تشغيل البرنامج.")
            except Exception as ex:
                self.show_msg("خطأ", str(ex))

        ctk.CTkButton(f_paths, text=fix_arabic("حفظ مسارات التخزين", for_ui=True), command=save_paths_config, font=FONT_BOLD, fg_color=COLOR_CRIMSON, height=45, width=250).pack(pady=15)

        f_user = ctk.CTkFrame(scroll, corner_radius=15, border_width=1); f_user.pack(fill="x", pady=10, padx=10)
        ctk.CTkLabel(f_user, text=fix_arabic("إدارة المستخدمين", for_ui=True), font=FONT_BOLD, text_color=COLOR_CRIMSON).pack(pady=10)
        u_row = ctk.CTkFrame(f_user, fg_color="transparent"); u_row.pack(fill="x", padx=20, pady=5)
        self.new_u = ctk.CTkEntry(u_row, placeholder_text=fix_arabic("اسم المستخدم", for_ui=True), height=45, justify="right", font=FONT_NORMAL_BOLD); self.new_u.pack(side="right", padx=5, expand=True, fill="x")
        self.new_p = ctk.CTkEntry(u_row, placeholder_text=fix_arabic("كلمة المرور", for_ui=True), height=45, justify="right", font=FONT_NORMAL_BOLD); self.new_p.pack(side="right", padx=5, expand=True, fill="x")
        self.new_r = ctk.CTkComboBox(u_row, values=["employee", "admin"], height=45, font=FONT_NORMAL_BOLD); self.new_r.pack(side="right", padx=5); self.new_r.set("employee")
        ctk.CTkButton(f_user, text=fix_arabic("إضافة مستخدم جديد", for_ui=True), command=self.add_new_user, font=FONT_BOLD, fg_color=COLOR_CRIMSON_DARK, height=45).pack(pady=15)
        self.u_tree = ttk.Treeview(f_user, columns=("role", "user"), show="headings", height=5)
        for c, h in zip(self.u_tree["columns"], ["الصلاحية", "اسم المستخدم"]): 
            self.u_tree.heading(c, text=fix_arabic(h, for_ui=True)); self.u_tree.column(c, anchor="center")
        self.u_tree.pack(fill="x", padx=20, pady=10)
        btn_row = ctk.CTkFrame(f_user, fg_color="transparent"); btn_row.pack(fill="x", padx=20, pady=5)
        ctk.CTkButton(btn_row, text=fix_arabic("تعديل المستخدم المختار", for_ui=True), command=self.edit_user_ui, font=FONT_BOLD, fg_color="#f57c00", height=45).pack(side="right", padx=5)
        ctk.CTkButton(btn_row, text=fix_arabic("حذف المستخدم المختار", for_ui=True), command=self.delete_user, font=FONT_BOLD, fg_color="#C62828", height=45).pack(side="right", padx=5)
        self.refresh_users_tree()


    def delete_user(self):
        selected = self.u_tree.selection()
        if not selected:
            self.show_msg("تنبيه", "يرجى تحديد مستخدم للحذف"); return
        username = self.u_tree.item(selected[0])['values'][1]
        if username.lower() == "admin":
            self.show_msg("خطأ", "لا يمكن حذف المستخدم الرئيسي (admin)"); return
        if messagebox.askyesno(str("تأكيد الحذف"), str(f"هل أنت متأكد من حذف المستخدم '{username}'؟")):
            try:
                self.db.cursor.execute("DELETE FROM users WHERE username=?", (username,))
                self.db.conn.commit()
                self.log_action("حذف مستخدم", "users", f"المستخدم: {username}")
                self.show_msg("نجاح", "تم حذف المستخدم بنجاح"); self.refresh_users_tree()
            except sqlite3.Error as e: self.show_msg("خطأ", str(e))

    def edit_user_ui(self):
        selected = self.u_tree.selection()
        if not selected:
            self.show_msg("تنبيه", "يرجى تحديد مستخدم للتعديل"); return
        old_role, old_user = self.u_tree.item(selected[0])['values']
        
        ed = ctk.CTkToplevel(self); ed.title(fix_arabic("تعديل المستخدم", is_title=True)); ed.geometry("400x400"); ed.attributes("-topmost", True); ed.grab_set()
        ctk.CTkLabel(ed, text=fix_arabic(f"تعديل المستخدم: {old_user}", for_ui=True), font=FONT_BOLD, text_color=COLOR_CRIMSON).pack(pady=15)
        
        ctk.CTkLabel(ed, text=fix_arabic("الاسم الجديد:", for_ui=True), font=FONT_NORMAL_BOLD).pack(anchor="e", padx=25)
        e_user = ctk.CTkEntry(ed, font=FONT_NORMAL_BOLD, justify="right", height=40); e_user.pack(pady=5, padx=20, fill="x")
        e_user.insert(0, old_user)
        
        ctk.CTkLabel(ed, text=fix_arabic("كلمة المرور الجديدة:", for_ui=True), font=FONT_NORMAL_BOLD).pack(anchor="e", padx=25)
        e_pass = ctk.CTkEntry(ed, font=FONT_NORMAL_BOLD, justify="right", height=40, show="*"); e_pass.pack(pady=5, padx=20, fill="x")
        
        ctk.CTkLabel(ed, text=fix_arabic("الصلاحية:", for_ui=True), font=FONT_NORMAL_BOLD).pack(anchor="e", padx=25)
        e_role = ctk.CTkComboBox(ed, values=["employee", "admin"], height=40); e_role.pack(pady=5, padx=20, fill="x")
        e_role.set(old_role)
        
        def save_user_edit():
            new_u, new_p, new_r = e_user.get().strip(), e_pass.get().strip(), e_role.get()
            if not new_u: self.show_msg("خطأ", "الاسم لا يمكن أن يكون فارغاً"); return
            try:
                if new_p:
                    self.db.cursor.execute("UPDATE users SET username=?, password=?, role=? WHERE username=?", (new_u.lower(), new_p, new_r, old_user))
                else:
                    self.db.cursor.execute("UPDATE users SET username=?, role=? WHERE username=?", (new_u.lower(), new_r, old_user))
                self.db.conn.commit()
                self.log_action("تعديل مستخدم", "users", f"المستخدم القديم: {old_user}; الجديد: {new_u}")
                self.show_msg("نجاح", "تم تعديل بيانات المستخدم بنجاح"); ed.destroy(); self.refresh_users_tree()
            except sqlite3.Error as e: self.show_msg("خطأ", str(e))
            
        ctk.CTkButton(ed, text=fix_arabic("حفظ التعديلات", for_ui=True), command=save_user_edit, font=FONT_BOLD, fg_color="#2e7d32", height=45).pack(pady=20, padx=20, fill="x")

    def save_settings(self):
        try:
            for k, e in self.s_entries.items():
                value = e.get().strip()
                if k == "reg_points" and int(clean_float(value)) < 0:
                    raise ValueError("نقاط التسجيل لا يمكن أن تكون سالبة")
                self.db.cursor.execute("INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", (k, value))
            self.db.conn.commit(); self.log_action("تعديل الإعدادات", "settings", "إعدادات المحل"); self.show_msg("نجاح", "تم حفظ الإعدادات بنجاح. يرجى إعادة تشغيل البرنامج.")
        except (ValueError, sqlite3.Error) as exc:
            self.db.conn.rollback(); self.show_msg("تعذر حفظ الإعدادات", str(exc))

    def add_new_user(self):
        u, p, r = self.new_u.get().strip(), self.new_p.get().strip(), self.new_r.get()
        if not u or not p:
            self.show_msg("تنبيه", "يرجى إدخال اسم المستخدم وكلمة المرور"); return
        try:
            self.db.cursor.execute("INSERT INTO users (username, password, role) VALUES (?, ?, ?)", (u.lower(), p, r))
            self.db.conn.commit(); self.log_action("إضافة مستخدم", "users", f"المستخدم: {u}; الصلاحية: {r}"); self.refresh_users_tree(); self.show_msg("نجاح", "تم إضافة المستخدم")
        except sqlite3.IntegrityError:
            self.show_msg("خطأ", "اسم المستخدم موجود مسبقاً")

    def refresh_users_tree(self):
        for i in self.u_tree.get_children(): self.u_tree.delete(i)
        self.db.cursor.execute("SELECT role, username FROM users")
        [self.u_tree.insert("", "end", values=(r[0], r[1])) for r in self.db.cursor.fetchall()]

    def refresh_customers(self):
        for i in self.c_tree.get_children(): self.c_tree.delete(i)
        q = self.c_search.get().strip()
        if q:
            self.db.cursor.execute("SELECT points, phone, name FROM customers WHERE name LIKE ? ORDER BY name ASC", (f"%{q}%",))
        else:
            self.db.cursor.execute("SELECT points, phone, name FROM customers ORDER BY name ASC")
        for r in self.db.cursor.fetchall():
            # r[1] is phone. Check note with robust variations (with/without leading zero)
            p_val = str(r[1]).strip()
            p_alt = p_val[1:] if p_val.startswith('0') else '0' + p_val
            self.db.cursor.execute("SELECT note FROM customer_notes WHERE phone=? OR phone=?", (p_val, p_alt))
            n_res = self.db.cursor.fetchone()
            note_str = "يوجد ملاحظة ⚠️" if n_res and n_res[0] else "-"
            # Ensure phone is formatted as string explicitly
            self.c_tree.insert("", "end", values=(note_str, r[0], str(r[1]), fix_arabic(r[2], for_ui=True)))

    def export_customers(self):
        try:
            df = pd.read_sql_query("SELECT name, phone, points FROM customers", self.db.conn)
            df.to_excel("Customers.xlsx", index=False); self.show_msg("نجاح", "تم التصدير")
        except Exception as e: self.show_msg("خطأ", str(e))

    def ui_advanced_reports(self):
        for w in self.main_view.winfo_children(): w.destroy()
        self.create_header("التقارير المتقدمة")
        
        f_top = ctk.CTkFrame(self.main_view, fg_color="transparent"); f_top.pack(fill="x", padx=15, pady=10)
        ctk.CTkLabel(f_top, text=fix_arabic("من تاريخ:", for_ui=True), font=FONT_BOLD, text_color=COLOR_CRIMSON).pack(side="right", padx=5)
        self.ar_from = ctk.CTkEntry(f_top, placeholder_text="YYYY-MM-DD", font=FONT_NORMAL_BOLD, width=130, justify="right", corner_radius=8); self.ar_from.pack(side="right", padx=5)
        ctk.CTkLabel(f_top, text=fix_arabic("إلى تاريخ:", for_ui=True), font=FONT_BOLD, text_color=COLOR_CRIMSON).pack(side="right", padx=5)
        self.ar_to = ctk.CTkEntry(f_top, placeholder_text="YYYY-MM-DD", font=FONT_NORMAL_BOLD, width=130, justify="right", corner_radius=8); self.ar_to.pack(side="right", padx=5)
        
        ctk.CTkLabel(f_top, text=fix_arabic("النوع:", for_ui=True), font=FONT_BOLD, text_color=COLOR_CRIMSON).pack(side="right", padx=5)
        self.ar_type = ctk.CTkComboBox(f_top, values=[fix_arabic("الكل", for_ui=True), fix_arabic("مبيعات", for_ui=True), fix_arabic("صيانة", for_ui=True), fix_arabic("حوالات وفواتير", for_ui=True)], font=FONT_NORMAL_BOLD, width=150, justify="right", corner_radius=8)
        self.ar_type.pack(side="right", padx=5); self.ar_type.set(fix_arabic("الكل", for_ui=True))
        
        ctk.CTkButton(f_top, text=fix_arabic("عرض", for_ui=True), command=self.refresh_advanced_reports, font=FONT_BOLD, width=90, fg_color=COLOR_CRIMSON, height=38).pack(side="right", padx=10)
        ctk.CTkButton(f_top, text=fix_arabic("تصدير إكسل", for_ui=True), command=self.export_advanced_reports, font=FONT_BOLD, width=110, fg_color="#2e7d32", height=38).pack(side="left", padx=10)
        
        self.ar_tree = ttk.Treeview(self.main_view, columns=("user", "time", "desc", "amount", "date", "client", "type"), show="headings")
        for col, head in zip(self.ar_tree["columns"], ["المستخدم", "الساعة", "التفاصيل", "المبلغ", "التاريخ", "العميل", "نوع الخدمة"]): 
            self.ar_tree.heading(col, text=fix_arabic(head, for_ui=True))
        self.ar_tree.pack(fill="both", expand=True, padx=15, pady=10)
        self.refresh_advanced_reports()

    def _advanced_rows(self):
        start, end, tp = self.ar_from.get(), self.ar_to.get(), self.ar_type.get()
        where, params = self.date_filter("date", start, end)
        all_lbl, sales_lbl = fix_arabic("الكل", for_ui=True), fix_arabic("مبيعات", for_ui=True)
        maint_lbl, trans_lbl = fix_arabic("صيانة", for_ui=True), fix_arabic("حوالات وفواتير", for_ui=True)
        data = []
        if tp in [all_lbl, sales_lbl]:
            self.db.cursor.execute("SELECT name, date, total, code, time, user, payment_method FROM sales" + (" " + where if where else ""), params)
            for r in self.db.cursor.fetchall(): data.append(("مبيعات", r[0] or "نقدي", r[1], float(r[2] or 0), f"منتج: {r[3]} | الدفع: {r[6] or 'نقدي'}", r[4], r[5] or "admin"))
        if tp in [all_lbl, maint_lbl]:
            self.db.cursor.execute("SELECT client_name, date, revenue, repair_desc, time, user FROM maintenance" + (" " + where if where else ""), params)
            for r in self.db.cursor.fetchall(): data.append(("صيانة", r[0] or "-", r[1], float(r[2] or 0), r[3] or "", r[4], r[5] or "admin"))
        if tp in [all_lbl, trans_lbl]:
            self.db.cursor.execute("SELECT type, client_name, date, (amount + commission), reference, time, user FROM transfers" + (" " + where if where else ""), params)
            for r in self.db.cursor.fetchall(): data.append((r[0] or "حوالة", r[1] or "-", r[2], float(r[3] or 0), f"مرجع: {r[4] or '-'}", r[5], r[6] or "admin"))
        return sorted(data, key=lambda x: (x[2], x[5]), reverse=True)

    def refresh_advanced_reports(self):
        for i in self.ar_tree.get_children(): self.ar_tree.delete(i)
        try:
            for row in self._advanced_rows():
                self.ar_tree.insert("", "end", values=(row[6], row[5], fix_arabic(row[4], for_ui=True), f"{row[3]:.2f}", row[2], fix_arabic(row[1], for_ui=True), fix_arabic(row[0], for_ui=True)))
        except (ValueError, sqlite3.Error) as exc:
            self.show_msg("خطأ في التقرير", str(exc))

    def export_advanced_reports(self):
        try:
            rows = self._advanced_rows()
            df = pd.DataFrame([{"نوع الخدمة": r[0], "العميل": r[1], "التاريخ": r[2], "المبلغ": r[3], "التفاصيل": r[4], "الساعة": r[5], "المستخدم": r[6]} for r in rows])
            df.to_excel("Advanced_Reports.xlsx", index=False)
            self.log_action("تصدير تقرير", "advanced_reports", f"عدد السجلات: {len(rows)}")
            self.show_msg("نجاح", "تم تصدير التقرير إلى Advanced_Reports.xlsx بنجاح")
        except (ValueError, sqlite3.Error, OSError, ImportError) as exc:
            self.show_msg("خطأ", str(exc))

    def ui_internal_transfers(self):
        for w in self.main_view.winfo_children(): w.destroy()
        self.create_header("التحويلات الداخلية بين الحسابات")
        intro = ctk.CTkLabel(
            self.main_view,
            text=fix_arabic("سجل سحب رصيد الفيزا أو CLIQ وإيداعه في البنك، أو أي تحويل بين حسابات المحل الداخلية دون أن يؤثر على صافي الإيرادات.", for_ui=True),
            font=FONT_NORMAL_BOLD,
            text_color=COLOR_TEXT_MUTED
        )
        intro.pack(anchor="e", padx=22, pady=(0, 8))

        form = ctk.CTkFrame(self.main_view, fg_color="#F5F5F5", corner_radius=12, border_width=1, border_color="#E0E0E0")
        form.pack(fill="x", padx=18, pady=8)

        row1 = ctk.CTkFrame(form, fg_color="transparent")
        row1.pack(fill="x", padx=14, pady=10)

        # Source Account
        s_item = ctk.CTkFrame(row1, fg_color="transparent")
        s_item.pack(side="right", expand=True, fill="x", padx=6)
        ctk.CTkLabel(s_item, text=fix_arabic("الحساب المصدر (من)", for_ui=True), font=FONT_NORMAL_BOLD, text_color=COLOR_TEXT_DARK).pack(anchor="e", padx=3)
        source_var = ctk.StringVar(value="Visa")
        source_combo = ctk.CTkComboBox(s_item, values=["Visa", "CLIQ", "Cash", "Bank"], variable=source_var, height=40, font=FONT_NORMAL_BOLD, justify="right")
        source_combo.pack(fill="x", pady=(3, 0))

        # Destination Account
        d_item = ctk.CTkFrame(row1, fg_color="transparent")
        d_item.pack(side="right", expand=True, fill="x", padx=6)
        ctk.CTkLabel(d_item, text=fix_arabic("الحساب المستلم (إلى)", for_ui=True), font=FONT_NORMAL_BOLD, text_color=COLOR_TEXT_DARK).pack(anchor="e", padx=3)
        dest_var = ctk.StringVar(value="Bank")
        dest_combo = ctk.CTkComboBox(d_item, values=["Bank", "Cash", "Visa", "CLIQ"], variable=dest_var, height=40, font=FONT_NORMAL_BOLD, justify="right")
        dest_combo.pack(fill="x", pady=(3, 0))

        # Amount
        a_item = ctk.CTkFrame(row1, fg_color="transparent")
        a_item.pack(side="right", expand=True, fill="x", padx=6)
        ctk.CTkLabel(a_item, text=fix_arabic("المبلغ المحول", for_ui=True), font=FONT_NORMAL_BOLD, text_color=COLOR_TEXT_DARK).pack(anchor="e", padx=3)
        amt_entry = ctk.CTkEntry(a_item, height=40, justify="right", font=FONT_NORMAL_BOLD, placeholder_text="0.00")
        amt_entry.pack(fill="x", pady=(3, 0))

        row2 = ctk.CTkFrame(form, fg_color="transparent")
        row2.pack(fill="x", padx=14, pady=(0, 10))

        # Reference
        r_item = ctk.CTkFrame(row2, fg_color="transparent")
        r_item.pack(side="right", expand=True, fill="x", padx=6)
        ctk.CTkLabel(r_item, text=fix_arabic("رقم الإيصال / المرجع", for_ui=True), font=FONT_NORMAL_BOLD, text_color=COLOR_TEXT_DARK).pack(anchor="e", padx=3)
        ref_entry = ctk.CTkEntry(r_item, height=40, justify="right", font=FONT_NORMAL_BOLD, placeholder_text="رقم الحوالة أو الإيداع")
        ref_entry.pack(fill="x", pady=(3, 0))

        # Notes
        n_item = ctk.CTkFrame(row2, fg_color="transparent")
        n_item.pack(side="right", expand=True, fill="x", padx=6)
        ctk.CTkLabel(n_item, text=fix_arabic("ملاحظات التحويل", for_ui=True), font=FONT_NORMAL_BOLD, text_color=COLOR_TEXT_DARK).pack(anchor="e", padx=3)
        notes_entry = ctk.CTkEntry(n_item, height=40, justify="right", font=FONT_NORMAL_BOLD, placeholder_text="سبب التحويل أو تفاصيل إضافية")
        notes_entry.pack(fill="x", pady=(3, 0))

        # Save Button
        b_item = ctk.CTkFrame(row2, fg_color="transparent")
        b_item.pack(side="left", padx=6, pady=(24, 0))
        def save_transfer():
            try:
                src = source_var.get().strip()
                dst = dest_var.get().strip()
                if src == dst:
                    raise ValueError("الحساب المصدر والحساب المستلم يجب أن يكونا مختلفين")
                amount = self.positive_number(amt_entry.get().strip(), "المبلغ المحول")
                now = datetime.datetime.now()
                self.db.cursor.execute(
                    "INSERT INTO internal_transfers (source_acc, dest_acc, amount, reference, date, time, notes, user) VALUES (?,?,?,?,?,?,?,?)",
                    (src, dst, amount, ref_entry.get().strip(), now.strftime("%Y-%m-%d"), now.strftime("%H:%M:%S"), notes_entry.get().strip(), self.current_user)
                )
                self.db.conn.commit()
                self.log_action("تحويل داخلي بين الحسابات", "internal_transfers", f"من {src} إلى {dst}: {amount:.2f}")
                self.show_msg("نجاح", "تم تسجيل التحويل الداخلي بنجاح")
                amt_entry.delete(0, 'end')
                ref_entry.delete(0, 'end')
                notes_entry.delete(0, 'end')
                refresh_table()
            except (ValueError, sqlite3.Error) as exc:
                self.db.conn.rollback()
                self.show_msg("تعذر حفظ التحويل", str(exc))

        ctk.CTkButton(b_item, text=fix_arabic("تنفيذ وحفظ التحويل", for_ui=True), command=save_transfer, font=FONT_BOLD, fg_color=COLOR_CRIMSON, height=40, width=160).pack()

        # History Tree
        tree_frame = ctk.CTkFrame(self.main_view, fg_color="transparent")
        tree_frame.pack(fill="both", expand=True, padx=18, pady=10)

        tree = ttk.Treeview(tree_frame, columns=("id", "date", "source", "dest", "amount", "ref", "notes", "user"), show="headings")
        for col, head in zip(tree["columns"], ["ID", "التاريخ", "من", "إلى", "المبلغ", "المرجع", "الملاحظات", "المستخدم"]):
            tree.heading(col, text=fix_arabic(head, for_ui=True))
            tree.column(col, anchor="center")
        tree.column("id", width=50)
        tree.pack(fill="both", expand=True)

        def refresh_table():
            for i in tree.get_children(): tree.delete(i)
            self.db.cursor.execute("SELECT id, date, source_acc, dest_acc, amount, reference, notes, user FROM internal_transfers ORDER BY id DESC")
            for r in self.db.cursor.fetchall():
                tree.insert("", "end", values=(r[0], r[1], r[2], r[3], f"{r[4]:.2f}", fix_arabic(r[5] or "", for_ui=True), fix_arabic(r[6] or "", for_ui=True), r[7] or "-"))

        refresh_table()

        btn_f = ctk.CTkFrame(self.main_view, fg_color="transparent")
        btn_f.pack(fill="x", padx=18, pady=5)
        ctk.CTkButton(btn_f, text=fix_arabic("حذف التحويل المختار", for_ui=True), command=lambda: self.delete_record("internal_transfers", tree, callback=refresh_table, id_index=0), font=FONT_BOLD, fg_color="#d32f2f", height=40).pack(side="right", padx=5)

    def ui_expenses(self):
        for w in self.main_view.winfo_children(): w.destroy()
        self.create_header("المصاريف")
        f = ctk.CTkFrame(self.main_view, fg_color="transparent"); f.pack(fill="x", padx=15, pady=5)
        self.e_desc = ctk.CTkEntry(f, placeholder_text=fix_arabic("وصف المصروف", for_ui=True), width=260, height=45, justify="right", corner_radius=10, font=FONT_NORMAL_BOLD); self.e_desc.pack(side="right", padx=5)
        self.e_amt = ctk.CTkEntry(f, placeholder_text=fix_arabic("المبلغ", for_ui=True), width=110, height=45, justify="right", corner_radius=10, font=FONT_NORMAL_BOLD); self.e_amt.pack(side="right", padx=5)

        self.e_source_var = ctk.StringVar(value="Cash")
        source_combo = ctk.CTkComboBox(f, values=["Cash", "Bank", "Visa", "CLIQ", "Unpaid"], variable=self.e_source_var, width=130, height=45, font=FONT_NORMAL_BOLD, justify="right")
        source_combo.pack(side="right", padx=5)

        ctk.CTkButton(f, text=fix_arabic("إضافة مصروف", for_ui=True), command=self.add_expense, font=FONT_BOLD, fg_color=COLOR_CRIMSON, height=45).pack(side="right", padx=5)
        
        self.exp_tree = ttk.Treeview(self.main_view, columns=("id", "date", "amount", "source", "desc"), show="headings")
        for col, head in zip(self.exp_tree["columns"], ["ID", "التاريخ", "المبلغ", "طريقة الدفع / المصدر", "الوصف"]): 
            self.exp_tree.heading(col, text=fix_arabic(head, for_ui=True))
            self.exp_tree.column(col, anchor="center")
        self.exp_tree.column("id", width=50)
        self.exp_tree.pack(fill="both", expand=True, padx=15, pady=10)
        
        self.exp_tree.tag_configure("paid", foreground="#1B5E20")
        self.exp_tree.tag_configure("unpaid", foreground="#B71C1C")
        
        def refresh_exp():
            for i in self.exp_tree.get_children(): self.exp_tree.delete(i)
            self.db.cursor.execute("SELECT id, date, amount, COALESCE(payment_source,'Cash'), desc, COALESCE(status,'paid') FROM expenses ORDER BY id DESC")
            for r in self.db.cursor.fetchall():
                status = str(r[5]).lower()
                tag = "unpaid" if status == "unpaid" or str(r[3]).lower() == "unpaid" else "paid"
                src_display = "غير مدفوع (Unpaid)" if tag == "unpaid" else r[3]
                self.exp_tree.insert("", "end", values=(r[0], r[1], f"{r[2]:.2f}", src_display, fix_arabic(r[4], for_ui=True)), tags=(tag,))
        
        refresh_exp()
        
        btn_f = ctk.CTkFrame(self.main_view, fg_color="transparent"); btn_f.pack(fill="x", padx=15, pady=5)
        ctk.CTkButton(btn_f, text=fix_arabic("تعديل المصروف المختار", for_ui=True), command=self.edit_selected_expense, font=FONT_BOLD, fg_color="#f57c00", height=40).pack(side="right", padx=5)
        ctk.CTkButton(btn_f, text=fix_arabic("حذف المصروف المختار", for_ui=True), command=lambda: self.delete_record("expenses", self.exp_tree, callback=refresh_exp, id_index=0), font=FONT_BOLD, fg_color="#d32f2f", height=40).pack(side="right", padx=5)

    def edit_selected_expense(self):
        sel = self.exp_tree.selection()
        if not sel: self.show_msg("تنبيه", "حدد مصروفاً أولاً"); return
        vals = self.exp_tree.item(sel[0])['values']
        eid, old_amt, old_src, old_desc = vals[0], vals[2], vals[3], vals[4]
        
        win = ctk.CTkToplevel(self); win.title(str("تعديل مصروف")); win.geometry("420x340"); win.attributes("-topmost", True); win.grab_set()
        ctk.CTkLabel(win, text=str("تعديل بيانات المصروف"), font=FONT_BOLD, text_color=COLOR_CRIMSON).pack(pady=15)
        e_desc = ctk.CTkEntry(win, width=320, height=45, justify="right"); e_desc.pack(pady=5); e_desc.insert(0, old_desc)
        e_amt = ctk.CTkEntry(win, width=320, height=45, justify="right"); e_amt.pack(pady=5); e_amt.insert(0, str(old_amt).split()[0])
        src_var = ctk.StringVar(value=old_src if old_src in ["Cash", "Bank", "Visa", "CLIQ", "Unpaid"] else "Cash")
        src_combo = ctk.CTkComboBox(win, values=["Cash", "Bank", "Visa", "CLIQ", "Unpaid"], variable=src_var, width=320, height=42, justify="right", font=FONT_NORMAL_BOLD)
        src_combo.pack(pady=5)
        
        def save():
            try:
                d, a, s = e_desc.get().strip(), self.positive_number(e_amt.get(), "المبلغ"), src_var.get().strip()
                status = "unpaid" if s == "Unpaid" else "paid"
                self.db.cursor.execute("UPDATE expenses SET desc=?, amount=?, payment_source=?, status=? WHERE id=?", (d, a, s, status, eid))
                self.db.conn.commit(); self.log_action("تعديل مصروف", "expenses", f"ID: {eid}"); win.destroy(); self.ui_expenses()
            except Exception as exc: self.show_msg("خطأ", str(exc))
        ctk.CTkButton(win, text=str("حفظ التعديلات"), command=save, font=FONT_BOLD, fg_color="#2e7d32", height=45).pack(pady=15)

    def add_expense(self):
        d, a = self.e_desc.get().strip(), self.e_amt.get().strip()
        src = self.e_source_var.get().strip()
        if not d or not a:
            self.show_msg("تنبيه", "يرجى إدخال وصف المصروف والمبلغ"); return
        try:
            amount = self.positive_number(a, "المبلغ")
            status = "unpaid" if src == "Unpaid" else "paid"
            now = datetime.datetime.now()
            self.db.cursor.execute("INSERT INTO expenses (desc, amount, payment_source, status, date, time, user) VALUES (?,?,?,?,?,?,?)", (d, amount, src, status, now.strftime("%Y-%m-%d"), now.strftime("%H:%M:%S"), self.current_user))
            self.db.conn.commit(); self.log_action("تسجيل مصروف", "expenses", f"الوصف: {d}; المبلغ: {amount:.2f}; المصدر: {src}"); self.ui_expenses()
        except (ValueError, sqlite3.Error) as exc:
            self.db.conn.rollback(); self.show_msg("تعذر تسجيل المصروف", str(exc))

    def draw_visual_dashboard(self, parent):
        chart_frame = ctk.CTkFrame(parent, corner_radius=15, border_width=1)
        chart_frame.pack(fill="x", pady=10, padx=10)
        ctk.CTkLabel(chart_frame, text=fix_arabic("منحنيات الأداء والخدمات - آخر 30 يوماً", for_ui=True), font=FONT_BOLD, text_color=COLOR_CRIMSON).pack(pady=8)
        
        # Build 3 separate sub-canvases for Sales, Maintenance, and Transfers over last 30 days
        services = [
            ("المبيعات (Sales)", "SELECT date, COALESCE(SUM(total),0) FROM sales GROUP BY date ORDER BY date DESC LIMIT 30", "#1565C0"),
            ("الصيانة (Maintenance)", "SELECT date, COALESCE(SUM(revenue),0) FROM maintenance GROUP BY date ORDER BY date DESC LIMIT 30", "#E65100"),
            ("عمولات الحوالات (Transfers)", "SELECT date, COALESCE(SUM(commission),0) FROM transfers GROUP BY date ORDER BY date DESC LIMIT 30", "#00838F")
        ]
        
        for title, query, color in services:
            sub_f = ctk.CTkFrame(chart_frame, fg_color="transparent")
            sub_f.pack(fill="x", padx=10, pady=5)
            ctk.CTkLabel(sub_f, text=fix_arabic(title, for_ui=True), font=FONT_BOLD, text_color=color).pack(anchor="w", padx=15)
            canvas = ctk.CTkCanvas(sub_f, height=180, background=COLOR_WHITE, highlightthickness=0)
            canvas.pack(fill="x", padx=15, pady=(0, 10))
            
            self.db.cursor.execute(query)
            rows = list(reversed(self.db.cursor.fetchall()))
            if not rows:
                canvas.create_text(450, 90, text=fix_arabic("لا توجد بيانات كافية لهذه الفترة", for_ui=True), font=FONT_BOLD, fill=COLOR_TEXT_DARK)
                continue
            width, bottom, top = 880, 150, 20
            canvas.configure(width=width)
            max_val = max(float(r[1] or 0) for r in rows) or 1.0
            canvas.create_line(50, top, 50, bottom, fill="#888888", width=2)
            canvas.create_line(50, bottom, width-20, bottom, fill="#888888", width=2)
            points = []
            step = max(10, (width - 80) / max(1, len(rows) - 1))
            for idx, (dt, val) in enumerate(rows):
                x = 50 + idx * step
                y = bottom - (float(val or 0) / max_val) * (bottom - top)
                points.append((x, y))
                if idx % max(1, len(rows)//6) == 0:
                    canvas.create_text(x, bottom + 12, text=str(dt)[5:], font=("Arial", 9), fill="#444444")
            if len(points) > 1:
                for p1, p2 in zip(points, points[1:]):
                    canvas.create_line(*p1, *p2, fill=color, width=3)
            for x, y in points:
                canvas.create_oval(x-3, y-3, x+3, y+3, fill=color, outline=color)

    def ui_analytics(self):
        for w in self.main_view.winfo_children(): w.destroy()
        self.create_header("تقارير الأداء والتحليلات الذكية")
        # Use CTkFrame directly inside self.main_view (which is already scrollable) for full downward expansion
        scroll = ctk.CTkFrame(self.main_view, fg_color="transparent"); scroll.pack(fill="both", expand=True, padx=20, pady=10)
        today = datetime.datetime.now().strftime("%Y-%m-%d")
        f_daily = ctk.CTkFrame(scroll, corner_radius=15, fg_color="#E3F2FD", border_color="#1565C0", border_width=2); f_daily.pack(fill="x", pady=10, padx=10)
        ctk.CTkLabel(f_daily, text=fix_arabic(f"الأداء اليومي والفوري (تاريخ اليوم: {today})", for_ui=True), font=("Arial", 18, "bold"), text_color="#0D47A1").pack(pady=10)
        self.db.cursor.execute("SELECT SUM(total), SUM(buy_cost) FROM sales WHERE date=?", (today,))
        d_res = self.db.cursor.fetchone(); d_rev = d_res[0] or 0; d_cogs = d_res[1] or 0; d_prof = d_rev - d_cogs
        self.db.cursor.execute("SELECT SUM(revenue) FROM maintenance WHERE date=?", (today,))
        d_maint = self.db.cursor.fetchone()[0] or 0
        self.db.cursor.execute("SELECT SUM(commission) FROM transfers WHERE date=?", (today,))
        d_trans_comm = self.db.cursor.fetchone()[0] or 0
        row_d = ctk.CTkFrame(f_daily, fg_color="transparent"); row_d.pack(fill="x", padx=20, pady=10)
        ctk.CTkLabel(row_d, text=fix_arabic(f"مبيعات اليوم: {d_rev:.2f} {CURRENCY}", for_ui=True), font=FONT_BOLD, text_color="#1565C0").pack(side="right", padx=15)
        ctk.CTkLabel(row_d, text=fix_arabic(f"أرباح المبيعات: {d_prof:.2f} {CURRENCY}", for_ui=True), font=FONT_BOLD, text_color="#2E7D32").pack(side="right", padx=15)
        ctk.CTkLabel(row_d, text=fix_arabic(f"إيرادات الصيانة: {d_maint:.2f} {CURRENCY}", for_ui=True), font=FONT_BOLD, text_color="#E65100").pack(side="right", padx=15)
        ctk.CTkLabel(row_d, text=fix_arabic(f"عمولات الحوالات: {d_trans_comm:.2f} {CURRENCY}", for_ui=True), font=FONT_BOLD, text_color="#00838F").pack(side="right", padx=15)
        self.draw_visual_dashboard(scroll)
        f_cust = ctk.CTkFrame(scroll, corner_radius=15, border_width=1, fg_color="#FFF9C4", border_color="#FBC02D"); f_cust.pack(fill="x", pady=10, padx=10)
        ctk.CTkLabel(f_cust, text=fix_arabic("أكثر 3 عملاء تعاملاً معنا (Top 3 Customers)", for_ui=True), font=FONT_BOLD, text_color="#F57F17").pack(pady=10)
        cust_tree = ttk.Treeview(f_cust, columns=("count", "phone", "name"), show="headings", height=3)
        for c, h in zip(cust_tree["columns"], ["عدد العمليات", "رقم الهاتف", "اسم العميل"]): 
            cust_tree.heading(c, text=fix_arabic(h, for_ui=True)); cust_tree.column(c, anchor="center")
        cust_tree.pack(fill="x", padx=20, pady=10)
        self.db.cursor.execute("SELECT c.name, s.customer_phone, COUNT(*) as cnt FROM sales s LEFT JOIN customers c ON s.customer_phone = c.phone WHERE s.customer_phone IS NOT NULL AND s.customer_phone != '' GROUP BY s.customer_phone ORDER BY cnt DESC LIMIT 3")
        for r in self.db.cursor.fetchall(): cust_tree.insert("", "end", values=(r[2], r[1], fix_arabic(r[0] or "عميل غير مسجل", for_ui=True)))
        f_top = ctk.CTkFrame(scroll, corner_radius=15, border_width=1); f_top.pack(fill="x", pady=10, padx=10)
        ctk.CTkLabel(f_top, text=fix_arabic("المنتجات الأكثر طلباً ومبيعاً", for_ui=True), font=FONT_BOLD, text_color=COLOR_CRIMSON).pack(pady=10)
        top_tree = ttk.Treeview(f_top, columns=("rev", "qty", "name"), show="headings", height=5)
        for c, h in zip(top_tree["columns"], ["إجمالي الإيرادات", "الكمية المباعة", "اسم المنتج"]): 
            top_tree.heading(c, text=fix_arabic(h, for_ui=True)); top_tree.column(c, anchor="center")
        top_tree.pack(fill="x", padx=20, pady=10)
        self.db.cursor.execute("SELECT name, SUM(qty), SUM(total) FROM sales GROUP BY name ORDER BY SUM(qty) DESC LIMIT 5")
        for r in self.db.cursor.fetchall(): top_tree.insert("", "end", values=(f"{r[2]:.2f} {CURRENCY}", r[1], fix_arabic(r[0], for_ui=True)))
        f_peak = ctk.CTkFrame(scroll, corner_radius=15, border_width=1); f_peak.pack(fill="x", pady=10, padx=10)
        ctk.CTkLabel(f_peak, text=fix_arabic("تحليل أوقات الذروة (حسب ساعة البيع)", for_ui=True), font=FONT_BOLD, text_color=COLOR_CRIMSON).pack(pady=10)
        peak_tree = ttk.Treeview(f_peak, columns=("count", "hour"), show="headings", height=5)
        for c, h in zip(peak_tree["columns"], ["عدد العمليات", "الساعة"]): 
            peak_tree.heading(c, text=fix_arabic(h, for_ui=True)); peak_tree.column(c, anchor="center")
        peak_tree.pack(fill="x", padx=20, pady=10)
        self.db.cursor.execute("SELECT SUBSTR(time, 1, 2) AS hr, COUNT(*) FROM sales GROUP BY hr ORDER BY COUNT(*) DESC LIMIT 5")
        for r in self.db.cursor.fetchall(): peak_tree.insert("", "end", values=(r[1], fix_arabic(f"الساعة {r[0]}:00", for_ui=True)))







    def ui_debts(self):
        for w in self.main_view.winfo_children(): w.destroy()
        self.create_header("إدارة الديون والذمم")
        
        container = ctk.CTkFrame(self.main_view, fg_color="transparent", height=700)
        container.pack(fill="both", expand=True, padx=10, pady=5)
        
        btn_top = ctk.CTkFrame(container, fg_color="transparent")
        btn_top.pack(fill="x", pady=(0, 10))
        ctk.CTkButton(btn_top, text=str("إضافة تفاصيل دين جديدة ➕"), command=self.open_add_new_debt_details_ui, font=FONT_BOLD, fg_color="#2e7d32", height=52, width=280).pack(side="right", padx=10)
        
        tabview = ctk.CTkTabview(container, corner_radius=15, border_width=1, border_color=COLOR_CRIMSON, height=600)
        tabview.pack(fill="both", expand=True, padx=5, pady=5)
        
        t_cust = tabview.add(str("ذمم العملاء (البيع الآجل)"))
        t_supp = tabview.add(str("ذمم الموردين"))
        try:
            tabview._segmented_button.configure(font=("Arial", 14, "bold"))
        except Exception:
            pass
        
        # --- Customer Debts Tab ---
        f_c = ctk.CTkFrame(t_cust, fg_color="transparent")
        f_c.pack(fill="both", expand=True, padx=5, pady=5)
        f_c.grid_rowconfigure(0, weight=1)
        f_c.grid_columnconfigure(0, weight=1)
        
        self.cd_tree = ttk.Treeview(f_c, columns=("status", "last_pay", "rem", "paid", "total", "phone", "name", "id"), show="headings")
        for c, h in zip(self.cd_tree["columns"], [str("الحالة"), str("آخر سداد"), str("المتبقي"), str("المدفوع"), str("إجمالي الدين"), str("الهاتف"), str("العميل"), str("ID")]):
            self.cd_tree.heading(c, text=fix_arabic(h, for_ui=True)); self.cd_tree.column(c, anchor="center")
        self.cd_tree.grid(row=0, column=0, sticky="nsew")
        
        btn_c = ctk.CTkFrame(f_c, fg_color="transparent")
        btn_c.grid(row=1, column=0, sticky="ew", pady=10)
        ctk.CTkButton(btn_c, text=str("الاطلاع على التفاصيل 📋"), command=lambda: self.show_debt_details_v111("customer"), font=FONT_BOLD, fg_color="#1565C0", height=45, width=180).pack(side="right", padx=10)
        ctk.CTkButton(btn_c, text=str("تسديد دفعة عميل"), command=lambda: self.open_pay_debt_ui("customer"), font=FONT_BOLD, fg_color="#f57c00", height=45, width=180).pack(side="right", padx=10)
        ctk.CTkButton(btn_c, text=str("حذف السجل"), command=lambda: self.delete_record("customer_debts", self.cd_tree, callback=self.refresh_debts), font=FONT_BOLD, fg_color="#c62828", height=45, width=150).pack(side="left", padx=10)
        
        # --- Supplier Debts Tab ---
        f_s = ctk.CTkFrame(t_supp, fg_color="transparent")
        f_s.pack(fill="both", expand=True, padx=5, pady=5)
        f_s.grid_rowconfigure(0, weight=1)
        f_s.grid_columnconfigure(0, weight=1)
        
        self.sd_tree = ttk.Treeview(f_s, columns=("status", "last_pay", "rem", "paid", "total", "name", "id"), show="headings")
        for c, h in zip(self.sd_tree["columns"], [str("الحالة"), str("آخر سداد"), str("المتبقي"), str("المدفوع"), str("إجمالي الدين"), str("المورد"), str("ID")]):
            self.sd_tree.heading(c, text=fix_arabic(h, for_ui=True)); self.sd_tree.column(c, anchor="center")
        self.sd_tree.grid(row=0, column=0, sticky="nsew")
        
        btn_s = ctk.CTkFrame(f_s, fg_color="transparent")
        btn_s.grid(row=1, column=0, sticky="ew", pady=10)
        ctk.CTkButton(btn_s, text=str("الاطلاع على التفاصيل 📋"), command=lambda: self.show_debt_details_v111("supplier"), font=FONT_BOLD, fg_color="#1565C0", height=45, width=180).pack(side="right", padx=10)
        ctk.CTkButton(btn_s, text=str("تسديد دفعة مورد"), command=lambda: self.open_pay_debt_ui("supplier"), font=FONT_BOLD, fg_color="#f57c00", height=45, width=180).pack(side="right", padx=10)
        ctk.CTkButton(btn_s, text=str("حذف السجل"), command=lambda: self.delete_record("supplier_debts", self.sd_tree, callback=self.refresh_debts), font=FONT_BOLD, fg_color="#c62828", height=45, width=150).pack(side="left", padx=10)
        
        self.refresh_debts()

    def refresh_debts(self):
        try:
            for i in self.cd_tree.get_children(): self.cd_tree.delete(i)
            self.db.cursor.execute("SELECT status, COALESCE(last_payment_date, '-'), (total_debt - paid_amount), paid_amount, total_debt, customer_phone, customer_name, id FROM customer_debts ORDER BY id DESC")
            for r in self.db.cursor.fetchall():
                self.cd_tree.insert("", "end", values=(fix_arabic(r[0], for_ui=True), r[1], f"{r[2]:.2f}", f"{r[3]:.2f}", f"{r[4]:.2f}", r[5], fix_arabic(r[6], for_ui=True), r[7]))
                
            for i in self.sd_tree.get_children(): self.sd_tree.delete(i)
            self.db.cursor.execute("SELECT status, COALESCE(last_payment_date, '-'), (total_debt - paid_amount), paid_amount, total_debt, supplier_name, id FROM supplier_debts ORDER BY id DESC")
            for r in self.db.cursor.fetchall():
                self.sd_tree.insert("", "end", values=(fix_arabic(r[0], for_ui=True), r[1], f"{r[2]:.2f}", f"{r[3]:.2f}", f"{r[4]:.2f}", fix_arabic(r[5], for_ui=True), r[6]))
        except Exception: pass

    def show_debt_details_v111(self, dtype="customer"):
        tree = self.cd_tree if dtype == "customer" else self.sd_tree
        sel = tree.selection()
        if not sel: self.show_msg("تنبيه", "يرجى تحديد سجل لرؤية التفاصيل"); return
        vals = tree.item(sel[0])['values']
        rid = vals[-1]
        
        table = "customer_debts" if dtype == "customer" else "supplier_debts"
        name_col = "customer_name" if dtype == "customer" else "supplier_name"
        self.db.cursor.execute(f"SELECT {name_col}, notes FROM {table} WHERE id=?", (rid,))
        row = self.db.cursor.fetchone()
        raw_name = row[0] if row else "-"
        original_notes = row[1] if row else "-"
        
        self.db.cursor.execute("SELECT notes, date FROM debt_payments WHERE debt_id=? AND debt_type=? ORDER BY id DESC LIMIT 1", (rid, dtype))
        last_pay = self.db.cursor.fetchone()
        last_note = f"{last_pay[0]} ({last_pay[1]})" if last_pay else "-"
        
        win = ctk.CTkToplevel(self); win.geometry("500x450"); win.attributes("-topmost", True); win.grab_set()
        # For the title bar, Windows handles Arabic but the order depends on the string structure
        win.title(f"{raw_name} :تفاصيل ذمة") 
        
        ctk.CTkLabel(win, text=fix_arabic(f"تفاصيل ذمة: {raw_name}", for_ui=True), font=FONT_BOLD, text_color=COLOR_CRIMSON).pack(pady=20)
        
        f = ctk.CTkFrame(win, fg_color="#EEEEEE", corner_radius=10); f.pack(fill="both", expand=True, padx=20, pady=10)
        ctk.CTkLabel(f, text=fix_arabic("تفاصيل الذمة الأصلية:", for_ui=True), font=FONT_BOLD).pack(pady=(15, 5), padx=10, anchor="e")
        ctk.CTkLabel(f, text=fix_arabic(original_notes, for_ui=True), font=FONT_NORMAL_BOLD, wraplength=400).pack(pady=5, padx=20, anchor="e")
        ctk.CTkLabel(f, text=fix_arabic("ملاحظة آخر دفعة:", for_ui=True), font=FONT_BOLD).pack(pady=(15, 5), padx=10, anchor="e")
        ctk.CTkLabel(f, text=fix_arabic(last_note, for_ui=True), font=FONT_NORMAL_BOLD, wraplength=400).pack(pady=5, padx=20, anchor="e")
        
        ctk.CTkButton(win, text=fix_arabic("إغلاق", for_ui=True), command=win.destroy, font=FONT_BOLD, fg_color=COLOR_CRIMSON, height=40, width=120).pack(pady=20)

    def open_add_new_debt_details_ui(self):
        win = ctk.CTkToplevel(self); win.title(str("إضافة تفاصيل دين جديدة")); win.geometry("500x680"); win.attributes("-topmost", True); win.grab_set()
        ctk.CTkLabel(win, text=str("إدخال بيانات الدين الجديد"), font=("Arial", 20, "bold"), text_color=COLOR_CRIMSON).pack(pady=20)
        f = ctk.CTkFrame(win, fg_color="transparent"); f.pack(fill="both", expand=True, padx=35)
        ctk.CTkLabel(f, text=str("نوع الذمة:"), font=FONT_BOLD).pack(anchor="e", pady=(5, 0))
        dtype = ctk.CTkOptionMenu(f, values=[fix_arabic("عميل", for_ui=True), fix_arabic("مورد", for_ui=True)], font=FONT_BOLD, height=45, fg_color=COLOR_CRIMSON)
        dtype.pack(fill="x", pady=5); dtype.set(fix_arabic("عميل", for_ui=True))
        ctk.CTkLabel(f, text=str("رقم الهاتف:"), font=FONT_BOLD).pack(anchor="e", pady=(5, 0))
        e_phone = ctk.CTkEntry(f, height=45, font=FONT_NORMAL_BOLD, justify="right"); e_phone.pack(fill="x", pady=5)
        ctk.CTkLabel(f, text=str("الاسم:"), font=FONT_BOLD).pack(anchor="e", pady=(5, 0))
        e_name = ctk.CTkEntry(f, height=45, font=FONT_NORMAL_BOLD, justify="right"); e_name.pack(fill="x", pady=5)
        ctk.CTkLabel(f, text=str("تفاصيل الذمة:"), font=FONT_BOLD).pack(anchor="e", pady=(5, 0))
        e_desc = ctk.CTkEntry(f, height=45, font=FONT_NORMAL_BOLD, justify="right"); e_desc.pack(fill="x", pady=5)
        ctk.CTkLabel(f, text=str("مبلغ الذمة الإجمالي:"), font=FONT_BOLD).pack(anchor="e", pady=(5, 0))
        e_total = ctk.CTkEntry(f, height=45, font=FONT_NORMAL_BOLD, justify="center"); e_total.pack(fill="x", pady=5)
        ctk.CTkLabel(f, text=str("تاريخ الدفعة الأولى (اختياري):"), font=FONT_BOLD).pack(anchor="e", pady=(5, 0))
        e_date = ctk.CTkEntry(f, placeholder_text="YYYY-MM-DD", height=45, font=FONT_NORMAL_BOLD, justify="center"); e_date.pack(fill="x", pady=5)
        e_date.insert(0, datetime.datetime.now().strftime("%Y-%m-%d"))
        def save():
            try:
                cat = dtype.get(); name = e_name.get().strip(); phone = e_phone.get().strip(); desc = e_desc.get().strip()
                total = self.positive_number(e_total.get(), "المبلغ"); first_date = e_date.get().strip(); now = datetime.datetime.now()
                if not name: raise ValueError("يرجى إدخال الاسم")
                if cat == fix_arabic("عميل", for_ui=True):
                    self.db.cursor.execute("INSERT INTO customer_debts (customer_phone, customer_name, total_debt, paid_amount, status, date, notes) VALUES (?,?,?,?,?,?,?)", (phone, name, total, 0, "غير مسدد", first_date or now.strftime("%Y-%m-%d"), desc))
                else:
                    self.db.cursor.execute("INSERT INTO supplier_debts (supplier_name, total_debt, paid_amount, status, date, notes) VALUES (?,?,?,?,?,?)", (name, total, 0, "غير مسدد", first_date or now.strftime("%Y-%m-%d"), desc))
                self.db.conn.commit(); self.log_action("إضافة دين", "debts", f"{cat}: {name}"); win.destroy(); self.refresh_debts()
                self.show_msg("نجاح", "تم إضافة تفاصيل الدين بنجاح")
            except Exception as e: self.show_msg("خطأ", str(e))
        ctk.CTkButton(win, text=str("حفظ بيانات الدين"), command=save, font=FONT_BOLD, fg_color="#2e7d32", height=50).pack(pady=25, padx=50, fill="x")

    def open_pay_debt_ui(self, dtype="customer"):
        tree = self.cd_tree if dtype == "customer" else self.sd_tree
        sel = tree.selection()
        if not sel: self.show_msg("تنبيه", "يرجى تحديد سجل للتسديد"); return
        vals = tree.item(sel[0])['values']
        rid = vals[-1]; rem = float(vals[2])
        win = ctk.CTkToplevel(self); win.title(str("تسديد دفعة")); win.geometry("400x420"); win.attributes("-topmost", True); win.grab_set()
        ctk.CTkLabel(win, text=fix_arabic(f"المتبقي: {rem:.2f} {CURRENCY}", for_ui=True), font=FONT_BOLD, text_color=COLOR_CRIMSON).pack(pady=20)
        amt_e = ctk.CTkEntry(win, placeholder_text=fix_arabic("المبلغ المدفوع الآن", for_ui=True), height=45, justify="center", font=FONT_NORMAL_BOLD); amt_e.pack(pady=10, padx=40, fill="x")
        ctk.CTkLabel(win, text=fix_arabic("الحساب الذي تمت منه الدفعة:", for_ui=True), font=FONT_BOLD, text_color=COLOR_TEXT_DARK).pack(pady=(4, 0), padx=40, anchor="e")
        payment_source = ctk.CTkOptionMenu(win, values=["Cash", "Visa", "CLIQ", "Bank"], font=FONT_BOLD, height=45, fg_color=COLOR_CRIMSON, button_color=COLOR_CRIMSON_DARK)
        payment_source.pack(pady=6, padx=40, fill="x"); payment_source.set("Cash")
        note_e = ctk.CTkEntry(win, placeholder_text=fix_arabic("ملاحظات الدفعة", for_ui=True), height=45, justify="right", font=FONT_NORMAL_BOLD); note_e.pack(pady=10, padx=40, fill="x")
        def pay():
            try:
                amt = self.positive_number(amt_e.get(), "المبلغ")
                if amt > rem + 0.01: raise ValueError("المبلغ المدفوع أكبر من المتبقي")
                table = "customer_debts" if dtype == "customer" else "supplier_debts"
                now = datetime.datetime.now(); d_str = now.strftime("%Y-%m-%d"); t_str = now.strftime("%H:%M:%S")
                self.db.cursor.execute(f"UPDATE {table} SET paid_amount = paid_amount + ?, last_payment_date = ?, status = CASE WHEN (paid_amount + ?) >= (total_debt - 0.01) THEN 'مسدد' ELSE 'غير مسدد' END WHERE id = ?", (amt, d_str, amt, rid))
                self.db.cursor.execute("INSERT INTO debt_payments (debt_id, debt_type, amount, date, time, notes, payment_source) VALUES (?,?,?,?,?,?,?)", (rid, dtype, amt, d_str, t_str, note_e.get().strip(), payment_source.get()))
                self.db.conn.commit(); self.log_action("تسديد دين", table, f"ID: {rid}; المبلغ: {amt}"); win.destroy(); self.refresh_debts()
                self.show_msg("نجاح", "تم تسجيل الدفعة بنجاح")
            except Exception as e: self.show_msg("خطأ", str(e))
        ctk.CTkButton(win, text=str("تأكيد الدفع"), command=pay, font=FONT_BOLD, fg_color="#2e7d32", height=45).pack(pady=20)

    def _financial_cycle_for_date(self, value=None):
        """Return the monthly financial cycle beginning on the 5th and ending on the 4th."""
        if value is None:
            value = datetime.date.today()
        elif isinstance(value, str):
            value = datetime.datetime.strptime(value, "%Y-%m-%d").date()
        if value.day >= 5:
            start_year, start_month = value.year, value.month
        else:
            previous = value.replace(day=1) - datetime.timedelta(days=1)
            start_year, start_month = previous.year, previous.month
        start = datetime.date(start_year, start_month, 5)
        month_index = start_year * 12 + (start_month - 1) + 1
        end_year, end_month = divmod(month_index, 12)
        end_month += 1
        end = datetime.date(end_year, end_month, 4)
        return start.strftime("%Y-%m-%d"), end.strftime("%Y-%m-%d")

    def ui_balance_reconciliation(self):
        """Manager-only comparison of recorded balances with physically counted balances."""
        if self.current_role != "admin":
            self.show_msg("غير مصرح", "هذه الشاشة متاحة للمدير فقط")
            return
        for w in self.main_view.winfo_children():
            w.destroy()
        self.create_header("مطابقة الأرصدة والسيولة")

        intro = ctk.CTkLabel(
            self.main_view,
            text=fix_arabic("قارن الأرصدة الفعلية مع الرصيد المتوقع حتى نهاية الفترة دون تعديل أي عملية سابقة.", for_ui=True),
            font=FONT_NORMAL_BOLD,
            text_color=COLOR_TEXT_MUTED
        )
        intro.pack(anchor="e", padx=22, pady=(0, 8))

        filter_frame = ctk.CTkFrame(self.main_view, fg_color=COLOR_BG_LIGHT, corner_radius=12, border_width=1, border_color=COLOR_BORDER)
        filter_frame.pack(fill="x", padx=18, pady=6)
        today_date = datetime.date.today()
        cycle_start, cycle_end = self._financial_cycle_for_date(today_date)
        ctk.CTkLabel(filter_frame, text=fix_arabic("من تاريخ الدورة:", for_ui=True), font=FONT_BOLD, text_color=COLOR_CRIMSON).pack(side="right", padx=(14, 4), pady=12)
        from_entry = ctk.CTkEntry(filter_frame, width=145, height=42, justify="right", font=FONT_NORMAL_BOLD)
        from_entry.insert(0, cycle_start)
        from_entry.pack(side="right", padx=4, pady=8)
        ctk.CTkLabel(filter_frame, text=fix_arabic("إلى تاريخ الدورة:", for_ui=True), font=FONT_BOLD, text_color=COLOR_CRIMSON).pack(side="right", padx=(14, 4), pady=12)
        to_entry = ctk.CTkEntry(filter_frame, width=145, height=42, justify="right", font=FONT_NORMAL_BOLD)
        to_entry.insert(0, cycle_end)
        to_entry.pack(side="right", padx=4, pady=8)
        ctk.CTkButton(filter_frame, text=fix_arabic("حساب الأرصدة", for_ui=True), command=lambda: calculate(), font=FONT_BOLD, fg_color=COLOR_CRIMSON, height=42, width=145).pack(side="left", padx=8, pady=8)

        opening_frame = ctk.CTkFrame(self.main_view, fg_color="#E3F2FD", corner_radius=12, border_width=1, border_color="#64B5F6")
        opening_frame.pack(fill="x", padx=18, pady=8)
        opening_head = ctk.CTkFrame(opening_frame, fg_color="transparent")
        opening_head.pack(fill="x", padx=18, pady=(10, 2))
        ctk.CTkLabel(opening_head, text=fix_arabic("الرصيد المدور من الفترة السابقة", for_ui=True), font=FONT_BOLD, text_color="#0D47A1").pack(side="right")
        cycle_status = ctk.CTkLabel(opening_head, text=fix_arabic(f"التاريخ المختار: {cycle_start} إلى {cycle_end}", for_ui=True), font=FONT_NORMAL_BOLD, text_color="#0D47A1")
        cycle_status.pack(side="left")
        lock_cycle_button = ctk.CTkButton(opening_head, text=fix_arabic("تثبيت حسب التاريخ", for_ui=True), command=lambda: lock_cycle(), font=FONT_BOLD, fg_color="#1565C0", hover_color="#0D47A1", height=34, width=150)
        lock_cycle_button.pack(side="left", padx=(12, 0))
        ctk.CTkLabel(opening_frame, text=fix_arabic("اختر تاريخ البداية والنهاية أولاً، ثم أدخل قيمة موجبة أو سالبة لكل حساب. الرصيد المدور نقطة بداية ولا يعدّل أي حركة سابقة.", for_ui=True), font=("Arial", 11, "bold"), text_color="#34515E").pack(anchor="e", padx=18, pady=(0, 4))
        opening_row = ctk.CTkFrame(opening_frame, fg_color="transparent")
        opening_row.pack(fill="x", padx=14, pady=(0, 10))
        opening_entries = {}
        for key, label in [("cash", "الصندوق"), ("visa", "الفيزا"), ("cliq", "CLIQ"), ("bank", "الحساب البنكي")]:
            item = ctk.CTkFrame(opening_row, fg_color="transparent")
            item.pack(side="right", expand=True, fill="x", padx=5)
            ctk.CTkLabel(item, text=fix_arabic(label, for_ui=True), font=FONT_NORMAL_BOLD, text_color=COLOR_TEXT_DARK).pack(anchor="e", padx=3)
            entry = ctk.CTkEntry(item, height=42, justify="center", font=FONT_NORMAL_BOLD, placeholder_text="0.00 أو -100.00")
            entry.pack(fill="x", pady=(3, 0))
            opening_entries[key] = entry

        def _period_dates():
            start, end = from_entry.get().strip(), to_entry.get().strip()
            if not start or not end:
                raise ValueError("يرجى تحديد فترة الدورة المالية")
            try:
                datetime.datetime.strptime(start, "%Y-%m-%d")
                datetime.datetime.strptime(end, "%Y-%m-%d")
            except ValueError:
                raise ValueError("صيغة التاريخ الصحيحة هي YYYY-MM-DD")
            if start > end:
                raise ValueError("تاريخ بداية الدورة يجب أن يسبق تاريخ نهايتها")
            return start, end

        def set_opening_entries_state(state):
            for entry in opening_entries.values():
                entry.configure(state=state)
            # The cycle dates and opening balances are one protected unit.
            from_entry.configure(state=state)
            to_entry.configure(state=state)
            lock_cycle_button.configure(state="disabled" if state == "disabled" else "normal")

        def load_locked_cycle():
            try:
                start, end = _period_dates()
                row = self.db.cursor.execute("SELECT opening_cash, opening_visa, opening_cliq, opening_bank, receivables_balance, payables_balance, locked FROM financial_cycles WHERE from_date=? AND to_date=?", (start, end)).fetchone()
                if row and int(row[6] or 0) == 1:
                    for key, value in zip(("cash", "visa", "cliq", "bank"), row[:4]):
                        entry = opening_entries[key]
                        entry.configure(state="normal")
                        entry.delete(0, "end")
                        entry.insert(0, f"{float(value or 0):.2f}")
                    set_opening_entries_state("disabled")
                    cycle_status.configure(text=fix_arabic(f"دورة مثبتة ومحفوظة: {start} إلى {end}", for_ui=True), text_color="#2E7D32")
                else:
                    for entry in opening_entries.values():
                        entry.configure(state="normal")
                        entry.delete(0, "end")
                    set_opening_entries_state("normal")
                    cycle_status.configure(text=fix_arabic(f"دورة غير مثبتة: {start} إلى {end}", for_ui=True), text_color="#8A5A00")
            except (TypeError, ValueError, sqlite3.Error):
                set_opening_entries_state("normal")
                cycle_status.configure(text=fix_arabic("يرجى مراجعة تاريخ الدورة", for_ui=True), text_color="#B71C1C")

        def lock_cycle():
            if self.current_role != "admin":
                return
            try:
                start, end = _period_dates()
                opening = {}
                for key, entry in opening_entries.items():
                    raw = entry.get().strip()
                    if not raw:
                        opening[key] = 0.0
                    else:
                        try:
                            opening[key] = float(raw.replace(",", "."))
                        except (TypeError, ValueError):
                            raise ValueError(f"الرصيد المدور {key} يجب أن يكون رقماً موجباً أو سالباً")
                receivables = _sum_debt_balance("customer_debts", end)
                payables = _sum_debt_balance("supplier_debts", end)
                note = notes_entry.get().strip()
                now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                self.db.cursor.execute("UPDATE financial_cycles SET opening_cash=?, opening_visa=?, opening_cliq=?, opening_bank=?, receivables_balance=?, payables_balance=?, notes=?, locked=1, user=?, created_at=? WHERE from_date=? AND to_date=?", (opening["cash"], opening["visa"], opening["cliq"], opening["bank"], receivables, payables, note, self.current_user, now, start, end))
                if self.db.cursor.rowcount == 0:
                    self.db.cursor.execute("INSERT INTO financial_cycles (from_date, to_date, cycle_type, opening_cash, opening_visa, opening_cliq, opening_bank, receivables_balance, payables_balance, notes, locked, user, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)", (start, end, "manager_selected", opening["cash"], opening["visa"], opening["cliq"], opening["bank"], receivables, payables, note, 1, self.current_user, now))
                self.db.conn.commit()
                set_opening_entries_state("disabled")
                self.log_action("تثبيت دورة مالية", "financial_cycles", f"الفترة: {start} إلى {end}")
                cycle_status.configure(text=fix_arabic(f"تم تثبيت الدورة وحفظ الرصيد الافتتاحي: {start} إلى {end}", for_ui=True), text_color="#2E7D32")
                self.show_msg("نجاح", f"تم تثبيت الدورة وحفظ الرصيد الافتتاحي حسب التاريخ الذي قمت باختياره: {start} إلى {end}")
            except (ValueError, sqlite3.Error) as exc:
                self.db.conn.rollback()
                self.show_msg("تعذر تثبيت الدورة", str(exc))

        actual_frame = ctk.CTkFrame(self.main_view, fg_color="#FFF9C4", corner_radius=12, border_width=1, border_color="#FBC02D")
        actual_frame.pack(fill="x", padx=18, pady=8)
        ctk.CTkLabel(actual_frame, text=fix_arabic("الأرصدة الفعلية عند نهاية الفترة", for_ui=True), font=FONT_BOLD, text_color="#8A5A00").pack(anchor="e", padx=18, pady=(10, 4))
        actual_row = ctk.CTkFrame(actual_frame, fg_color="transparent")
        actual_row.pack(fill="x", padx=14, pady=(0, 10))
        actual_entries = {}
        for key, label in [("cash", "الصندوق"), ("visa", "الفيزا"), ("cliq", "CLIQ"), ("bank", "الحساب البنكي")]:
            item = ctk.CTkFrame(actual_row, fg_color="transparent")
            item.pack(side="right", expand=True, fill="x", padx=5)
            ctk.CTkLabel(item, text=fix_arabic(label, for_ui=True), font=FONT_NORMAL_BOLD, text_color=COLOR_TEXT_DARK).pack(anchor="e", padx=3)
            entry = ctk.CTkEntry(item, height=42, justify="center", font=FONT_NORMAL_BOLD, placeholder_text="0.00")
            entry.pack(fill="x", pady=(3, 0))
            actual_entries[key] = entry

        debts_frame = ctk.CTkFrame(self.main_view, fg_color="#F5F5F5", corner_radius=12, border_width=1, border_color=COLOR_BORDER)
        debts_frame.pack(fill="x", padx=18, pady=(2, 6))
        debt_summary_label = ctk.CTkLabel(debts_frame, text=fix_arabic("الذمم حتى نهاية الدورة: سيتم حسابها عند الضغط على «حساب الأرصدة»", for_ui=True), font=FONT_BOLD, text_color=COLOR_TEXT_DARK)
        debt_summary_label.pack(anchor="e", padx=14, pady=9)

        notes_frame = ctk.CTkFrame(self.main_view, fg_color="transparent")
        notes_frame.pack(fill="x", padx=18, pady=(2, 6))
        ctk.CTkLabel(notes_frame, text=fix_arabic("ملاحظات المطابقة (اختياري):", for_ui=True), font=FONT_BOLD, text_color=COLOR_CRIMSON).pack(anchor="e", padx=3)
        notes_entry = ctk.CTkEntry(notes_frame, height=42, justify="right", font=FONT_NORMAL_BOLD, placeholder_text=fix_arabic("سبب الفرق أو العمليات المعلقة...", for_ui=True))
        notes_entry.pack(fill="x", pady=(3, 0))

        result_frame = ctk.CTkFrame(self.main_view, fg_color="transparent")
        result_frame.pack(fill="both", expand=True, padx=18, pady=6)
        status_label = ctk.CTkLabel(result_frame, text=fix_arabic("أدخل الأرصدة الفعلية ثم اضغط حساب الأرصدة", for_ui=True), font=FONT_BOLD, text_color=COLOR_TEXT_MUTED)
        status_label.pack(anchor="e", padx=4, pady=8)
        table_frame = ctk.CTkFrame(result_frame, fg_color=COLOR_SURFACE, corner_radius=12, border_width=1, border_color=COLOR_BORDER)
        table_frame.pack(fill="both", expand=True, pady=4)
        tree = ttk.Treeview(table_frame, columns=("status", "difference", "actual", "expected", "account"), show="headings", height=6)
        for col, head in zip(tree["columns"], ["الحالة", "الفرق", "الفعلي", "المتوقع", "الحساب"]):
            tree.heading(col, text=fix_arabic(head, for_ui=True))
            tree.column(col, anchor="center", width=150)
        tree.pack(fill="both", expand=True, padx=8, pady=8)

        totals_label = ctk.CTkLabel(result_frame, text="", font=FONT_BOLD, text_color=COLOR_CRIMSON_DARK)
        totals_label.pack(anchor="e", padx=4, pady=6)
        action_buttons = ctk.CTkFrame(result_frame, fg_color="transparent")
        action_buttons.pack(anchor="e", padx=4, pady=(0, 8))
        save_button = ctk.CTkButton(action_buttons, text=fix_arabic("حفظ المطابقة", for_ui=True), command=lambda: save_reconciliation(), font=FONT_BOLD, fg_color="#2E7D32", hover_color="#1B5E20", height=44, state="disabled")
        save_button.pack(side="right", padx=(0, 8))
        close_button = ctk.CTkButton(action_buttons, text=fix_arabic("إغلاق الفترة المالية", for_ui=True), command=lambda: close_financial_period(), font=FONT_BOLD, fg_color="#A52A2A", hover_color="#650E13", height=44, state="disabled")
        close_button.pack(side="right")
        calculated = {"data": None}

        aliases = {
            "cash": ["cash", "نقدي", "نقد"],
            "visa": ["visa", "فيزا"],
            "cliq": ["cliq", "كليك"],
            "bank": ["bank", "البنك", "حساب بنكي"]
        }
        type_aliases = {
            "in": ["دخول حوالة"],
            "bill": ["دفع فاتورة"],
            "out": ["خروج حوالة"]
        }

        def _range_clause():
            start, end = _period_dates()
            # A reconciliation compares the actual closing balance with the
            # system closing balance through the selected fifth-to-fourth cycle.
            return "WHERE date <= ?", [end], start, end

        def _pm_clause(key):
            vals = aliases[key]
            return "LOWER(TRIM(COALESCE(payment_method, 'Cash'))) IN (" + ",".join("?" for _ in vals) + ")", [v.lower() for v in vals]

        def _sum_payment(table, column, key):
            clause, params, _, _ = _range_clause()
            pm_clause, pm_params = _pm_clause(key)
            self.db.cursor.execute(f"SELECT COALESCE(SUM({column}), 0) FROM {table} {clause} AND {pm_clause}", params + pm_params)
            return float(self.db.cursor.fetchone()[0] or 0.0)

        def _sum_transfer(kind, key, expression):
            clause, params, _, _ = _range_clause()
            pm_clause, pm_params = _pm_clause(key)
            type_values = [v.lower() for v in type_aliases[kind]]
            type_clause = "LOWER(TRIM(COALESCE(type, ''))) IN (" + ",".join("?" for _ in type_values) + ")"
            self.db.cursor.execute(f"SELECT COALESCE(SUM({expression}), 0) FROM transfers {clause} AND {type_clause} AND {pm_clause}", params + type_values + pm_params)
            return float(self.db.cursor.fetchone()[0] or 0.0)

        def _sum_expense(src):
            clause, params, _, _ = _range_clause()
            source_key = str(src).strip().lower()
            if source_key not in aliases:
                raise ValueError("وسيلة دفع المصروف غير معروفة")
            values = aliases[source_key]
            placeholders = ",".join("?" for _ in values)
            status_clause = "LOWER(TRIM(COALESCE(status, 'paid'))) NOT IN ('unpaid', 'pending', 'credit', 'غير مسدد', 'على الحساب')"
            sql = f"SELECT COALESCE(SUM(amount), 0) FROM expenses {clause} AND LOWER(TRIM(COALESCE(payment_source, 'Cash'))) IN ({placeholders}) AND {status_clause}"
            row = self.db.cursor.execute(sql, params + [value.lower() for value in values]).fetchone()
            return float(row[0] or 0.0)

        def _sum_internal(acc, direction):
            clause, params, _, _ = _range_clause()
            if direction == 'in':
                self.db.cursor.execute(f"SELECT COALESCE(SUM(amount), 0) FROM internal_transfers {clause} AND LOWER(TRIM(dest_acc)) = ?", params + [acc.lower()])
            else:
                self.db.cursor.execute(f"SELECT COALESCE(SUM(amount), 0) FROM internal_transfers {clause} AND LOWER(TRIM(source_acc)) = ?", params + [acc.lower()])
            return float(self.db.cursor.fetchone()[0] or 0.0)

        def _sum_cash_purchases():
            clause, params, _, _ = _range_clause()
            self.db.cursor.execute(f"SELECT COALESCE(SUM(qty * cost), 0) FROM purchases {clause} AND LOWER(COALESCE(funding_source, '')) LIKE ?", params + ["%صندوق%"])
            return float(self.db.cursor.fetchone()[0] or 0.0)

        def _sum_debt_balance(table, as_of):
            if table not in ("customer_debts", "supplier_debts"):
                raise ValueError("جدول الذمم غير صالح")
            debt_type = "customer" if table == "customer_debts" else "supplier"
            rows = self.db.cursor.execute(
                f"SELECT d.total_debt, COALESCE(SUM(p.amount), 0) FROM {table} d LEFT JOIN debt_payments p ON p.debt_id=d.id AND p.debt_type=? AND p.date <= ? WHERE d.date <= ? GROUP BY d.id",
                (debt_type, as_of, as_of)
            ).fetchall()
            return sum(max(float(total or 0.0) - float(paid or 0.0), 0.0) for total, paid in rows)

        def _sum_debt_payment(key, debt_type):
            clause, params, _, _ = _range_clause()
            values = aliases[key]
            placeholders = ",".join("?" for _ in values)
            sql = f"SELECT COALESCE(SUM(amount), 0) FROM debt_payments {clause} AND debt_type=? AND LOWER(TRIM(COALESCE(payment_source, 'Cash'))) IN ({placeholders})"
            row = self.db.cursor.execute(sql, params + [debt_type] + [value.lower() for value in values]).fetchone()
            return float(row[0] or 0.0)

        def _locked_cycle_exists(start, end):
            row = self.db.cursor.execute("SELECT locked FROM financial_cycles WHERE from_date=? AND to_date=?", (start, end)).fetchone()
            return bool(row and int(row[0] or 0) == 1)

        def _setting_number(key, fallback=0.0):
            row = self.db.cursor.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
            try:
                return float(row[0]) if row and row[0] not in (None, "") else fallback
            except (TypeError, ValueError):
                return fallback

        def calculate():
            save_button.configure(state="disabled")
            status_label.configure(text=fix_arabic("جارٍ حساب الأرصدة...", for_ui=True), text_color="#0D47A1")
            self.main_view.update_idletasks()
            try:
                start, end = _period_dates()
                locked_row = self.db.cursor.execute("SELECT opening_cash, opening_visa, opening_cliq, opening_bank, locked FROM financial_cycles WHERE from_date=? AND to_date=?", (start, end)).fetchone()
                if locked_row and int(locked_row[4] or 0) == 1:
                    opening = {key: float(value or 0.0) for key, value in zip(("cash", "visa", "cliq", "bank"), locked_row[:4])}
                else:
                    opening = {}
                    for key, entry in opening_entries.items():
                        raw = entry.get().strip()
                        if raw:
                            try:
                                opening[key] = float(raw.replace(",", "."))
                            except (TypeError, ValueError):
                                raise ValueError(f"الرصيد المدور {key} يجب أن يكون رقماً موجباً أو سالباً")
                        else:
                            opening[key] = _setting_number("opening_balance") if key == "cash" else 0.0
                cash = opening["cash"] + _sum_payment("sales", "total", "cash") + _sum_payment("maintenance", "revenue", "cash")
                visa = opening["visa"] + _sum_payment("sales", "total", "visa") + _sum_payment("maintenance", "revenue", "visa")
                cliq = opening["cliq"] + _sum_payment("sales", "total", "cliq") + _sum_payment("maintenance", "revenue", "cliq")
                bank = opening["bank"] + _sum_payment("sales", "total", "bank") + _sum_payment("maintenance", "revenue", "bank")
                for key in ("cash", "visa", "cliq", "bank"):
                    cash += _sum_transfer("in", key, "amount + commission") if key == "cash" else 0.0
                    visa += _sum_transfer("in", key, "amount + commission") if key == "visa" else 0.0
                    cliq += _sum_transfer("in", key, "amount + commission") if key == "cliq" else 0.0
                    bank += _sum_transfer("in", key, "amount + commission") if key == "bank" else 0.0
                    cash += _sum_transfer("bill", key, "amount + commission") if key == "cash" else 0.0
                    visa += _sum_transfer("bill", key, "amount + commission") if key == "visa" else 0.0
                    cliq += _sum_transfer("bill", key, "amount + commission") if key == "cliq" else 0.0
                    bank += _sum_transfer("bill", key, "amount + commission") if key == "bank" else 0.0
                    cash -= _sum_transfer("out", key, "amount - commission") if key == "cash" else 0.0
                    visa -= _sum_transfer("out", key, "amount") if key == "visa" else 0.0
                    cliq -= _sum_transfer("out", key, "amount") if key == "cliq" else 0.0
                    bank -= _sum_transfer("out", key, "amount") if key == "bank" else 0.0
                cash += _sum_internal("Cash", "in") - _sum_internal("Cash", "out")
                visa += _sum_internal("Visa", "in") - _sum_internal("Visa", "out")
                cliq += _sum_internal("CLIQ", "in") - _sum_internal("CLIQ", "out")
                bank += _sum_internal("Bank", "in") - _sum_internal("Bank", "out")
                for key in ("cash", "visa", "cliq", "bank"):
                    received = _sum_debt_payment(key, "customer")
                    paid_to_suppliers = _sum_debt_payment(key, "supplier")
                    if key == "cash":
                        cash += received - paid_to_suppliers
                    elif key == "visa":
                        visa += received - paid_to_suppliers
                    elif key == "cliq":
                        cliq += received - paid_to_suppliers
                    else:
                        bank += received - paid_to_suppliers

                expected = {
                    "cash": cash - _sum_expense("Cash") - _sum_cash_purchases(),
                    "visa": visa - _sum_expense("Visa"),
                    "cliq": cliq - _sum_expense("CLIQ"),
                    "bank": bank - _sum_expense("Bank")
                }
                receivables = _sum_debt_balance("customer_debts", end)
                payables = _sum_debt_balance("supplier_debts", end)
                actual = {}
                for key, entry in actual_entries.items():
                    raw = entry.get().strip()
                    actual[key] = self.positive_number(raw, f"الرصيد الفعلي {key}", allow_zero=True) if raw else 0.0
                differences = {key: actual[key] - expected[key] for key in expected}
                cycle_locked = _locked_cycle_exists(start, end)
                calculated["data"] = {"opening": opening, "expected": expected, "actual": actual, "difference": differences, "receivables": receivables, "payables": payables, "cycle_locked": cycle_locked, "start": start, "end": end}
                for item in tree.get_children():
                    tree.delete(item)
                labels = {"cash": "الصندوق", "visa": "الفيزا", "cliq": "CLIQ", "bank": "الحساب البنكي"}
                for key in ("cash", "visa", "cliq", "bank"):
                    diff = differences[key]
                    state = "متطابق" if abs(diff) < 0.01 else ("فائض" if diff > 0 else "عجز")
                    tree.insert("", "end", values=(fix_arabic(state, for_ui=True), f"{diff:.2f} {CURRENCY}", f"{actual[key]:.2f} {CURRENCY}", f"{expected[key]:.2f} {CURRENCY}", fix_arabic(labels[key], for_ui=True)))
                tree.update_idletasks()
                expected_total = sum(expected.values())
                actual_total = sum(actual.values())
                total_difference = actual_total - expected_total
                totals_label.configure(text=fix_arabic(f"إجمالي السيولة المتوقعة: {expected_total:.2f} {CURRENCY}  |  الفعلية: {actual_total:.2f} {CURRENCY}  |  الفرق: {total_difference:.2f} {CURRENCY}", for_ui=True))
                debt_summary_label.configure(text=fix_arabic(f"ذمم العملاء القائمة: {receivables:.2f} {CURRENCY}  |  ذمم الموردين القائمة: {payables:.2f} {CURRENCY}  |  صافي الذمم: {receivables - payables:.2f} {CURRENCY}", for_ui=True))
                status_text = "تم الحساب. الدورة مثبتة؛ راجع الفروقات قبل حفظ المطابقة." if cycle_locked else "تم الحساب. الدورة غير مثبتة؛ ثبّت الرصيد المدور عند اعتماد بداية الدورة."
                status_label.configure(text=fix_arabic(status_text, for_ui=True), text_color="#2E7D32" if cycle_locked else "#8A5A00")
                save_button.configure(state="normal")
            except (ValueError, sqlite3.Error) as exc:
                save_button.configure(state="disabled")
                status_label.configure(text=fix_arabic(f"تعذر الحساب: {exc}", for_ui=True), text_color="#B71C1C")
                self.show_msg("تعذر حساب المطابقة", str(exc))
            except Exception as exc:
                save_button.configure(state="disabled")
                status_label.configure(text=fix_arabic(f"حدث خطأ غير متوقع أثناء الحساب: {exc}", for_ui=True), text_color="#B71C1C")
                self.show_msg("تعذر حساب المطابقة", str(exc))

        def close_financial_period():
            if self.current_role != "admin" or not calculated["data"]:
                return
            data = calculated["data"]
            if not data.get("cycle_locked"):
                self.show_msg("لا يمكن الإغلاق", "ثبّت الدورة واحفظ المطابقة أولاً.")
                return
            if not messagebox.askyesno("تأكيد إغلاق الفترة", fix_arabic("سيتم إغلاق الفترة الحالية وحفظ أرصدتها، ثم فتح حقول بداية دورة جديدة. لن يتم حذف أي حركة سابقة. هل تريد المتابعة؟", for_ui=True)):
                return
            try:
                now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                self.db.cursor.execute("UPDATE balance_reconciliations SET status='closed', closed_at=?, closed_by=? WHERE id=(SELECT id FROM balance_reconciliations WHERE from_date=? AND to_date=? ORDER BY id DESC LIMIT 1)", (now, self.current_user, data["start"], data["end"]))
                self.db.cursor.execute("UPDATE financial_cycles SET locked=0, notes=COALESCE(notes, '') || ? WHERE from_date=? AND to_date=?", (f"\nإغلاق الفترة: {now}", data["start"], data["end"]))
                self.db.conn.commit()
                set_opening_entries_state("normal")
                lock_cycle_button.configure(state="normal")
                cycle_status.configure(text=fix_arabic(f"تم إغلاق الفترة: {data['start']} إلى {data['end']}. أدخل تواريخ الدورة الجديدة ثم ثبّت رصيدها الافتتاحي.", for_ui=True), text_color="#8A5A00")
                calculated["data"] = None
                save_button.configure(state="disabled")
                close_button.configure(state="disabled")
                self.log_action("إغلاق فترة مالية", "financial_cycles", f"الفترة: {data['start']} إلى {data['end']}")
                self.show_msg("تم الإغلاق", "تم إغلاق الفترة وحفظ سجلها. يمكنك الآن تحديد دورة جديدة وتثبيت رصيد افتتاحي جديد.")
            except sqlite3.Error as exc:
                self.db.conn.rollback()
                self.show_msg("تعذر إغلاق الفترة", str(exc))

        def save_reconciliation():
            if self.current_role != "admin" or not calculated["data"]:
                return
            data = calculated["data"]
            if not data.get("cycle_locked"):
                self.show_msg("لا يمكن الحفظ", "ثبّت الدورة والرصيد الافتتاحي أولاً قبل حفظ المطابقة.")
                return
            try:
                now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                notes = notes_entry.get().strip()
                pdf_path = self.generate_reconciliation_pdf(data, notes)
                self.db.cursor.execute(
                    "INSERT INTO balance_reconciliations (from_date, to_date, opening_cash, opening_visa, opening_cliq, opening_bank, expected_cash, actual_cash, expected_visa, actual_visa, expected_cliq, actual_cliq, expected_bank, actual_bank, receivables_total, payables_total, cycle_locked, notes, status, user, created_at, pdf_path) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (data["start"], data["end"], data["opening"]["cash"], data["opening"]["visa"], data["opening"]["cliq"], data["opening"]["bank"], data["expected"]["cash"], data["actual"]["cash"], data["expected"]["visa"], data["actual"]["visa"], data["expected"]["cliq"], data["actual"]["cliq"], data["expected"]["bank"], data["actual"]["bank"], data["receivables"], data["payables"], 1, notes, "saved", self.current_user, now, str(pdf_path))
                )
                self.db.conn.commit()
                self.log_action("حفظ مطابقة الأرصدة وإصدار PDF", "balance_reconciliations", f"الفترة: {data['start']} إلى {data['end']}; التقرير: {pdf_path.name}")
                self.show_msg("نجاح", f"تم حفظ المطابقة وإنشاء التقرير المالي PDF:\n{pdf_path}")
                save_button.configure(state="disabled")
                close_button.configure(state="normal")
            except (OSError, ValueError, sqlite3.Error) as exc:
                self.db.conn.rollback()
                self.show_msg("تعذر حفظ المطابقة أو إنشاء التقرير", str(exc))

        load_locked_cycle()

    def generate_reconciliation_pdf(self, data, notes=""):
        """Create a durable Arabic financial reconciliation report beside the active database."""
        report_dir = self.db.db_path.parent / "reconciliation_reports"
        report_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        pdf_path = report_dir / f"balance_reconciliation_{data['start']}_{data['end']}_{stamp}.pdf"

        # Prefer Arial on Windows; use DejaVu as a cross-platform fallback.
        font_candidates = [
            Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts" / "arial.ttf",
            Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts" / "Arial.ttf",
            Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
        ]
        font_path = next((p for p in font_candidates if p.exists()), None)
        font_name = "Helvetica"
        if font_path:
            try:
                pdfmetrics.registerFont(TTFont("TCJArabic", str(font_path)))
                font_name = "TCJArabic"
            except Exception:
                pass

        def ar(value):
            return fix_arabic(str(value), for_ui=False)

        styles = getSampleStyleSheet()
        title_style = ParagraphStyle("TCJTitle", parent=styles["Title"], fontName=font_name, fontSize=17, leading=23, alignment=TA_RIGHT, textColor=colors.HexColor("#650E13"), spaceAfter=8)
        heading_style = ParagraphStyle("TCJHeading", parent=styles["Heading2"], fontName=font_name, fontSize=12, leading=17, alignment=TA_RIGHT, textColor=colors.HexColor("#A52A2A"), spaceBefore=8, spaceAfter=5)
        body_style = ParagraphStyle("TCJBody", parent=styles["BodyText"], fontName=font_name, fontSize=10, leading=15, alignment=TA_RIGHT, textColor=colors.HexColor("#1F2933"))

        doc = SimpleDocTemplate(str(pdf_path), pagesize=A4, rightMargin=15 * mm, leftMargin=15 * mm, topMargin=14 * mm, bottomMargin=14 * mm, title="Trend Center Jordan - Balance Reconciliation")
        story = []
        story.append(Paragraph(ar(SHOP_NAME), title_style))
        story.append(Paragraph(ar("تقرير مطابقة الأرصدة والسيولة"), heading_style))
        story.append(Paragraph(ar(f"الدورة المالية: من {data['start']} إلى {data['end']}"), body_style))
        story.append(Paragraph(ar(f"تاريخ إعداد التقرير: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"), body_style))
        story.append(Spacer(1, 7))

        labels = {"cash": "الصندوق", "visa": "الفيزا", "cliq": "CLIQ", "bank": "الحساب البنكي"}
        rows = [[ar("الحساب"), ar("الرصيد الافتتاحي"), ar("الرصيد المتوقع"), ar("الرصيد الفعلي"), ar("الفرق"), ar("الحالة")]]
        for key in ("cash", "visa", "cliq", "bank"):
            diff = float(data["difference"][key])
            state = "متطابق" if abs(diff) < 0.01 else ("فائض" if diff > 0 else "عجز")
            rows.append([ar(labels[key]), f"{data['opening'][key]:.2f} {CURRENCY}", f"{data['expected'][key]:.2f} {CURRENCY}", f"{data['actual'][key]:.2f} {CURRENCY}", f"{diff:.2f} {CURRENCY}", ar(state)])
        table = Table(rows, colWidths=[30 * mm, 30 * mm, 30 * mm, 30 * mm, 25 * mm, 25 * mm], repeatRows=1)
        table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#A52A2A")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, -1), font_name),
            ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("ALIGN", (0, 0), (-1, -1), "RIGHT"),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#C9D1D9")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8E9EA")]),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ]))
        story.append(table)
        story.append(Spacer(1, 9))
        story.append(Paragraph(ar(f"إجمالي السيولة المتوقعة: {sum(data['expected'].values()):.2f} {CURRENCY} | إجمالي السيولة الفعلية: {sum(data['actual'].values()):.2f} {CURRENCY} | إجمالي الفرق: {sum(data['difference'].values()):.2f} {CURRENCY}"), body_style))
        story.append(Paragraph(ar(f"ذمم العملاء القائمة حتى نهاية الدورة: {data['receivables']:.2f} {CURRENCY}"), body_style))
        story.append(Paragraph(ar(f"ذمم الموردين القائمة حتى نهاية الدورة: {data['payables']:.2f} {CURRENCY}"), body_style))
        if notes:
            story.append(Paragraph(ar(f"ملاحظات المطابقة: {notes}"), body_style))
        story.append(Spacer(1, 10))
        story.append(Paragraph(ar("هذا التقرير توثيقي للمطابقة ولا يعدّل أي حركة بيع أو شراء أو حوالة سابقة في قاعدة البيانات."), body_style))
        doc.build(story)
        return pdf_path

    def ui_financial_position(self):
        """Manager-only baseline and growth tracking for the shop's financial position."""
        if self.current_role != "admin":
            self.show_msg("غير مصرح", "هذه الشاشة متاحة للمدير فقط.")
            return
        for w in self.main_view.winfo_children():
            w.destroy()
        self.create_header("تثبيت ومقارنة الوضع المالي")
        root = ctk.CTkFrame(self.main_view, fg_color="transparent")
        root.pack(fill="both", expand=True, padx=18, pady=10)

        today = datetime.datetime.now().strftime("%Y-%m-%d")
        ctk.CTkLabel(root, text=fix_arabic("الوضع المالي المرجعي ونمو المحل", for_ui=True), font=("Arial", 20, "bold"), text_color=COLOR_CRIMSON).pack(anchor="e", pady=(2, 2))
        ctk.CTkLabel(root, text=fix_arabic("وثّق الموجودات والالتزامات في تاريخ محدد، ثم احفظ لقطات دورية لمراقبة النمو أو التراجع. هذه الشاشة لا تعدّل أي حركة بيع أو شراء أو قيد سابق.", for_ui=True), font=FONT_NORMAL_BOLD, text_color=COLOR_TEXT_MUTED, justify="right", wraplength=940).pack(anchor="e", pady=(0, 12))

        def make_entry(parent, value="0.00", width=150):
            entry = ctk.CTkEntry(parent, height=40, width=width, justify="center", font=FONT_NORMAL_BOLD)
            entry.insert(0, str(value))
            return entry

        def add_money_fields(parent, fields, initial=None):
            entries = {}
            row = ctk.CTkFrame(parent, fg_color="transparent")
            row.pack(fill="x", padx=12, pady=(2, 10))
            for key, label in fields:
                cell = ctk.CTkFrame(row, fg_color="transparent")
                cell.pack(side="right", expand=True, fill="x", padx=5)
                ctk.CTkLabel(cell, text=fix_arabic(label, for_ui=True), font=FONT_NORMAL_BOLD, text_color=COLOR_TEXT_DARK).pack(anchor="e", padx=3)
                value = (initial or {}).get(key, 0.0)
                entry = make_entry(cell, f"{float(value or 0):.2f}")
                entry.pack(fill="x", pady=(3, 0))
                entries[key] = entry
            return entries

        def parse_date(raw, label):
            value = raw.strip()
            try:
                datetime.datetime.strptime(value, "%Y-%m-%d")
            except ValueError:
                raise ValueError(f"{label}: استخدم الصيغة YYYY-MM-DD")
            return value

        def parse_amount(entry, label):
            raw = entry.get().strip().replace(",", ".")
            if raw == "":
                return 0.0
            try:
                return float(raw)
            except (TypeError, ValueError):
                raise ValueError(f"قيمة {label} يجب أن تكون رقماً")

        def outstanding(table, as_of):
            # Sum total_debt - paid_amount across ALL rows in the table
            rows = self.db.cursor.execute(f"SELECT total_debt, paid_amount FROM {table}").fetchall()
            total_sum = 0.0
            for r in rows:
                t = float(r[0] or 0.0)
                p = float(r[1] or 0.0)
                total_sum += max(t - p, 0.0)
            return total_sum

        def setting_number(key):
            row = self.db.cursor.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
            try:
                return float(row[0]) if row and row[0] not in (None, "") else 0.0
            except (TypeError, ValueError):
                return 0.0

        aliases = {
            "cash": ["cash", "نقدي", "نقد"],
            "visa": ["visa", "فيزا"],
            "cliq": ["cliq", "كليك"],
            "bank": ["bank", "البنك", "حساب بنكي"]
        }

        def sum_payment(table, column, key, as_of):
            values = aliases[key]
            placeholders = ",".join("?" for _ in values)
            row = self.db.cursor.execute(
                f"SELECT COALESCE(SUM({column}), 0) FROM {table} WHERE date <= ? AND LOWER(TRIM(COALESCE(payment_method, 'Cash'))) IN ({placeholders})",
                [as_of] + [v.lower() for v in values]
            ).fetchone()
            return float(row[0] or 0.0)

        def sum_transfers(key, as_of, kind):
            values = aliases[key]
            type_map = {"in": ["دخول حوالة"], "bill": ["دفع فاتورة"], "out": ["خروج حوالة"]}
            types = type_map[kind]
            placeholders = ",".join("?" for _ in values)
            type_placeholders = ",".join("?" for _ in types)
            expression = "amount + commission" if kind in ("in", "bill") else ("amount - commission" if key == "cash" else "amount")
            row = self.db.cursor.execute(
                f"SELECT COALESCE(SUM({expression}), 0) FROM transfers WHERE date <= ? AND LOWER(TRIM(COALESCE(type, ''))) IN ({type_placeholders}) AND LOWER(TRIM(COALESCE(payment_method, 'Cash'))) IN ({placeholders})",
                [as_of] + [v.lower() for v in types] + [v.lower() for v in values]
            ).fetchone()
            return float(row[0] or 0.0)

        def sum_expenses(key, as_of):
            values = aliases[key]
            placeholders = ",".join("?" for _ in values)
            statuses = "LOWER(TRIM(COALESCE(status, 'paid'))) NOT IN ('unpaid', 'pending', 'credit', 'غير مسدد', 'على الحساب')"
            row = self.db.cursor.execute(
                f"SELECT COALESCE(SUM(amount), 0) FROM expenses WHERE date <= ? AND LOWER(TRIM(COALESCE(payment_source, 'Cash'))) IN ({placeholders}) AND {statuses}",
                [as_of] + [v.lower() for v in values]
            ).fetchone()
            return float(row[0] or 0.0)

        def sum_debt_payments(key, debt_type, as_of):
            values = aliases[key]
            placeholders = ",".join("?" for _ in values)
            row = self.db.cursor.execute(
                f"SELECT COALESCE(SUM(amount), 0) FROM debt_payments WHERE date <= ? AND debt_type=? AND LOWER(TRIM(COALESCE(payment_source, 'Cash'))) IN ({placeholders})",
                [as_of, debt_type] + [v.lower() for v in values]
            ).fetchone()
            return float(row[0] or 0.0)

        def sum_internal(key, direction, as_of):
            account = {"cash": "cash", "visa": "visa", "cliq": "cliq", "bank": "bank"}[key]
            column = "dest_acc" if direction == "in" else "source_acc"
            row = self.db.cursor.execute(
                f"SELECT COALESCE(SUM(amount), 0) FROM internal_transfers WHERE date <= ? AND LOWER(TRIM({column}))=?",
                (as_of, account)
            ).fetchone()
            return float(row[0] or 0.0)

        def system_liquidity(as_of):
            opening = {"cash": setting_number("opening_balance"), "visa": 0.0, "cliq": 0.0, "bank": 0.0}
            balances = {}
            for key in opening:
                value = opening[key] + sum_payment("sales", "total", key, as_of) + sum_payment("maintenance", "revenue", key, as_of)
                value += sum_transfers(key, as_of, "in") + sum_transfers(key, as_of, "bill") - sum_transfers(key, as_of, "out")
                value += sum_debt_payments(key, "customer", as_of) - sum_debt_payments(key, "supplier", as_of)
                value += sum_internal(key, "in", as_of) - sum_internal(key, "out", as_of)
                value -= sum_expenses(key, as_of)
                if key == "cash":
                    row = self.db.cursor.execute("SELECT COALESCE(SUM(qty * cost), 0) FROM purchases WHERE date <= ? AND LOWER(COALESCE(funding_source, '')) LIKE ?", (as_of, "%صندوق%")).fetchone()
                    value -= float(row[0] or 0.0)
                balances[key] = value
            return balances

        def system_inventory(as_of):
            # Fetch total inventory cost valuation from products table
            row = self.db.cursor.execute("SELECT COALESCE(SUM(buy_price * stock), 0) FROM products").fetchone()
            return float(row[0] or 0.0)

        def current_defaults(as_of):
            liquidity = system_liquidity(as_of)
            return {
                "cash": liquidity["cash"], "visa": liquidity["visa"], "cliq": liquidity["cliq"], "bank": liquidity["bank"],
                "inventory": system_inventory(as_of),
                "receivables": outstanding("customer_debts", as_of),
                "payables": outstanding("supplier_debts", as_of),
                "other_assets": 0.0, "other_liabilities": 0.0
            }

        def totals(values):
            assets = sum(values.get(k, 0.0) for k in ("cash", "visa", "cliq", "bank", "inventory", "receivables", "other_assets"))
            liabilities = values.get("payables", 0.0) + values.get("other_liabilities", 0.0)
            return assets, liabilities, assets - liabilities

        # Baseline block
        baseline_frame = ctk.CTkFrame(root, fg_color="#FFF8E7", corner_radius=14, border_width=1, border_color="#D8A84E")
        baseline_frame.pack(fill="x", pady=(0, 10))
        baseline_head = ctk.CTkFrame(baseline_frame, fg_color="transparent")
        baseline_head.pack(fill="x", padx=16, pady=(10, 2))
        ctk.CTkLabel(baseline_head, text=fix_arabic("المرجع الأساسي (Baseline)", for_ui=True), font=("Arial", 16, "bold"), text_color="#7A4B00").pack(side="right")
        baseline_status = ctk.CTkLabel(baseline_head, text=fix_arabic("لم يتم تثبيت مرجع بعد", for_ui=True), font=FONT_NORMAL_BOLD, text_color="#8A5A00")
        baseline_status.pack(side="left")
        ctk.CTkLabel(baseline_frame, text=fix_arabic("أدخل القيمة الفعلية الموجودة في المحل عند تاريخ المرجع. تشمل السيولة، المخزون بسعر التكلفة، ذمم العملاء، وذمم الموردين.", for_ui=True), font=FONT_NORMAL_BOLD, text_color="#5D4A2E", justify="right", wraplength=940).pack(anchor="e", padx=16, pady=(0, 6))
        base_meta = ctk.CTkFrame(baseline_frame, fg_color="transparent")
        base_meta.pack(fill="x", padx=12, pady=(0, 4))
        ctk.CTkLabel(base_meta, text=fix_arabic("تاريخ المرجع", for_ui=True), font=FONT_NORMAL_BOLD, text_color=COLOR_TEXT_DARK).pack(side="right", padx=5)
        base_date = ctk.CTkEntry(base_meta, height=40, width=160, justify="center", font=FONT_NORMAL_BOLD)
        base_date.insert(0, today)
        base_date.pack(side="right", padx=5)
        ctk.CTkLabel(base_meta, text=fix_arabic("وصف الفترة / المرجع", for_ui=True), font=FONT_NORMAL_BOLD, text_color=COLOR_TEXT_DARK).pack(side="right", padx=5)
        base_label = ctk.CTkEntry(base_meta, height=40, justify="right", font=FONT_NORMAL_BOLD, placeholder_text=fix_arabic("مثال: بداية استخدام النظام", for_ui=True))
        base_label.pack(side="right", expand=True, fill="x", padx=5)
        baseline_entries = add_money_fields(baseline_frame, [("cash", "الصندوق"), ("visa", "الفيزا"), ("cliq", "CLIQ"), ("bank", "الحساب البنكي"), ("inventory", "المخزون بسعر التكلفة"), ("receivables", "ذمم العملاء"), ("payables", "ذمم الموردين")])
        ctk.CTkLabel(baseline_frame, text=fix_arabic("الموجودات الأخرى والالتزامات الأخرى اختيارية ويمكن تركها صفراً إذا لم تكن مستخدمة.", for_ui=True), font=("Arial", 11, "bold"), text_color="#7A6847").pack(anchor="e", padx=16, pady=(0, 4))
        baseline_extra = add_money_fields(baseline_frame, [("other_assets", "موجودات أخرى"), ("other_liabilities", "التزامات أخرى")])
        base_notes = ctk.CTkEntry(baseline_frame, height=40, justify="right", font=FONT_NORMAL_BOLD, placeholder_text=fix_arabic("ملاحظات المرجع (اختياري)", for_ui=True))
        base_notes.pack(fill="x", padx=18, pady=(0, 8))
        baseline_entries.update(baseline_extra)
        baseline_save_button = None

        def set_baseline_readonly(readonly):
            widget_state = "disabled" if readonly else "normal"
            for entry in baseline_entries.values():
                entry.configure(state=widget_state)
            for entry in (base_date, base_label, base_notes):
                entry.configure(state=widget_state)
            if baseline_save_button is not None:
                baseline_save_button.configure(state="disabled" if readonly else "normal")

        # Current snapshot block
        current_frame = ctk.CTkFrame(root, fg_color="#F2F7FF", corner_radius=14, border_width=1, border_color="#7CA6D8")
        current_frame.pack(fill="x", pady=(0, 10))
        current_head = ctk.CTkFrame(current_frame, fg_color="transparent")
        current_head.pack(fill="x", padx=16, pady=(10, 2))
        ctk.CTkLabel(current_head, text=fix_arabic("لقطة الوضع الحالي", for_ui=True), font=("Arial", 16, "bold"), text_color="#174A7C").pack(side="right")
        current_meta = ctk.CTkFrame(current_frame, fg_color="transparent")
        current_meta.pack(fill="x", padx=12, pady=(0, 4))
        ctk.CTkLabel(current_meta, text=fix_arabic("تاريخ اللقطة", for_ui=True), font=FONT_NORMAL_BOLD, text_color=COLOR_TEXT_DARK).pack(side="right", padx=5)
        current_date = ctk.CTkEntry(current_meta, height=40, width=160, justify="center", font=FONT_NORMAL_BOLD)
        current_date.insert(0, today)
        current_date.pack(side="right", padx=5)
        ctk.CTkLabel(current_meta, text=fix_arabic("وصف اللقطة", for_ui=True), font=FONT_NORMAL_BOLD, text_color=COLOR_TEXT_DARK).pack(side="right", padx=5)
        current_label = ctk.CTkEntry(current_meta, height=40, justify="right", font=FONT_NORMAL_BOLD, placeholder_text=fix_arabic("مثال: إقفال أيلول", for_ui=True))
        current_label.pack(side="right", expand=True, fill="x", padx=5)
        current_entries = add_money_fields(current_frame, [("cash", "الصندوق"), ("visa", "الفيزا"), ("cliq", "CLIQ"), ("bank", "الحساب البنكي"), ("inventory", "المخزون بسعر التكلفة"), ("receivables", "ذمم العملاء"), ("payables", "ذمم الموردين")])
        current_extra = add_money_fields(current_frame, [("other_assets", "موجودات أخرى"), ("other_liabilities", "التزامات أخرى")])
        current_entries.update(current_extra)
        current_notes = ctk.CTkEntry(current_frame, height=40, justify="right", font=FONT_NORMAL_BOLD, placeholder_text=fix_arabic("ملاحظات اللقطة (اختياري)", for_ui=True))
        current_notes.pack(fill="x", padx=18, pady=(0, 8))

        # Action row
        actions = ctk.CTkFrame(root, fg_color="transparent")
        actions.pack(fill="x", pady=(0, 10))
        ctk.CTkButton(actions, text=fix_arabic("تعبئة القيم الحالية من النظام", for_ui=True), command=lambda: fill_current(), font=FONT_BOLD, fg_color="#315B7D", hover_color="#174A7C", height=44).pack(side="right", padx=5)
        baseline_save_button = ctk.CTkButton(actions, text=fix_arabic("تثبيت المرجع الأساسي", for_ui=True), command=lambda: save_baseline(), font=FONT_BOLD, fg_color="#B87900", hover_color="#8A5A00", height=44)
        baseline_save_button.pack(side="right", padx=5)
        ctk.CTkButton(actions, text=fix_arabic("حفظ اللقطة الحالية ومقارنة", for_ui=True), command=lambda: save_current(), font=FONT_BOLD, fg_color="#2E7D32", hover_color="#1B5E20", height=44).pack(side="right", padx=5)

        comparison_frame = ctk.CTkFrame(root, fg_color=COLOR_SURFACE, corner_radius=14, border_width=1, border_color=COLOR_BORDER)
        comparison_frame.pack(fill="both", expand=True, pady=(0, 10))
        comparison_title = ctk.CTkLabel(comparison_frame, text=fix_arabic("جدول المقارنة مع المرجع الأساسي", for_ui=True), font=("Arial", 16, "bold"), text_color=COLOR_CRIMSON)
        comparison_title.pack(anchor="e", padx=16, pady=(10, 4))
        comparison_status = ctk.CTkLabel(comparison_frame, text=fix_arabic("ثبّت المرجع ثم احفظ لقطة حالية لعرض النمو أو التراجع.", for_ui=True), font=FONT_NORMAL_BOLD, text_color=COLOR_TEXT_MUTED)
        comparison_status.pack(anchor="e", padx=16, pady=(0, 6))
        table_wrap = ctk.CTkFrame(comparison_frame, fg_color=COLOR_SURFACE)
        table_wrap.pack(fill="x", padx=12, pady=4)
        comparison_tree = ttk.Treeview(table_wrap, columns=("status", "percent", "change", "current", "baseline", "item"), show="headings", height=9)
        for col, head, width in zip(comparison_tree["columns"], ["الحالة", "النسبة", "التغير", "الحالي", "المرجع", "البند"], [120, 100, 120, 125, 125, 210]):
            comparison_tree.heading(col, text=fix_arabic(head, for_ui=True))
            comparison_tree.column(col, anchor="center", width=width)
        comparison_tree.pack(fill="x", expand=True, pady=4)

        chart_frame = ctk.CTkFrame(comparison_frame, fg_color="#FBFCFE", corner_radius=10, border_width=1, border_color="#D9E2EC")
        chart_frame.pack(fill="x", padx=12, pady=(8, 12))
        ctk.CTkLabel(chart_frame, text=fix_arabic("الرسم البياني: المرجع مقابل اللقطة الحالية", for_ui=True), font=FONT_NORMAL_BOLD, text_color="#315B7D").pack(anchor="e", padx=14, pady=(8, 2))
        chart_canvas = ctk.CTkCanvas(chart_frame, height=250, background="#FBFCFE", highlightthickness=0)
        chart_canvas.pack(fill="x", padx=8, pady=(0, 8))

        history_frame = ctk.CTkFrame(root, fg_color="#F7F7F7", corner_radius=14, border_width=1, border_color=COLOR_BORDER)
        history_frame.pack(fill="x", pady=(0, 8))
        ctk.CTkLabel(history_frame, text=fix_arabic("آخر اللقطات المحفوظة", for_ui=True), font=FONT_BOLD, text_color=COLOR_TEXT_DARK).pack(anchor="e", padx=16, pady=(8, 2))
        history_tree = ttk.Treeview(history_frame, columns=("net", "liabilities", "assets", "type", "date", "label"), show="headings", height=5)
        for col, head in zip(history_tree["columns"], ["صافي الوضع", "الالتزامات", "الموجودات", "النوع", "التاريخ", "الوصف"]):
            history_tree.heading(col, text=fix_arabic(head, for_ui=True))
            history_tree.column(col, anchor="center", width=145)
        history_tree.pack(fill="x", padx=12, pady=(2, 10))

        state = {"baseline": None, "current": None}
        metrics = [("cash", "الصندوق"), ("visa", "الفيزا"), ("cliq", "CLIQ"), ("bank", "الحساب البنكي"), ("inventory", "المخزون بسعر التكلفة"), ("receivables", "ذمم العملاء"), ("payables", "ذمم الموردين"), ("other_assets", "موجودات أخرى"), ("other_liabilities", "التزامات أخرى"), ("total_assets", "إجمالي الموجودات"), ("total_liabilities", "إجمالي الالتزامات"), ("net_position", "صافي الوضع المالي")]

        def values_from_entries(entries):
            return {key: parse_amount(entries[key], label) for key, label in [(k, dict(metrics).get(k, k)) for k in ("cash", "visa", "cliq", "bank", "inventory", "receivables", "payables", "other_assets", "other_liabilities")]}

        def set_entries(entries, values):
            for key, entry in entries.items():
                entry.delete(0, "end")
                entry.insert(0, f"{float(values.get(key, 0.0) or 0.0):.2f}")

        def draw_chart(baseline, current):
            chart_canvas.delete("all")
            width = max(chart_canvas.winfo_width(), 760)
            height = 250
            chart_canvas.configure(width=width)
            chart_canvas.create_line(60, 205, width - 30, 205, fill="#8A99A8", width=2)
            chart_canvas.create_text(width - 42, 218, text=fix_arabic("البند", for_ui=True), font=("Arial", 10, "bold"), fill="#5E6B78")
            selected = [("إجمالي الموجودات", baseline["total_assets"], current["total_assets"]), ("إجمالي الالتزامات", baseline["total_liabilities"], current["total_liabilities"]), ("صافي الوضع", baseline["net_position"], current["net_position"])]
            max_value = max([abs(v) for _, b, c in selected for v in (b, c)] + [1.0])
            group_width = (width - 115) / len(selected)
            for idx, (label, base_value, current_value) in enumerate(selected):
                center = 82 + idx * group_width + group_width / 2
                base_h = min(145, abs(base_value) / max_value * 145)
                current_h = min(145, abs(current_value) / max_value * 145)
                base_y = 190 - base_h if base_value >= 0 else 190
                current_y = 190 - current_h if current_value >= 0 else 190
                chart_canvas.create_rectangle(center - 42, base_y, center - 8, 190, fill="#B5C1CC", outline="")
                chart_canvas.create_rectangle(center + 8, current_y, center + 42, 190, fill=COLOR_CRIMSON, outline="")
                chart_canvas.create_text(center - 25, max(16, base_y - 10), text=f"{base_value:,.0f}", font=("Arial", 9, "bold"), fill="#607080")
                chart_canvas.create_text(center + 25, max(16, current_y - 10), text=f"{current_value:,.0f}", font=("Arial", 9, "bold"), fill=COLOR_CRIMSON)
                chart_canvas.create_text(center, 220, text=fix_arabic(label, for_ui=True), font=("Arial", 10, "bold"), fill="#405465")
            chart_canvas.create_rectangle(width - 160, 14, width - 145, 29, fill="#B5C1CC", outline="")
            chart_canvas.create_text(width - 136, 22, text=fix_arabic("المرجع", for_ui=True), anchor="w", font=("Arial", 10, "bold"), fill="#607080")
            chart_canvas.create_rectangle(width - 75, 14, width - 60, 29, fill=COLOR_CRIMSON, outline="")
            chart_canvas.create_text(width - 52, 22, text=fix_arabic("الحالي", for_ui=True), anchor="w", font=("Arial", 10, "bold"), fill=COLOR_CRIMSON)

        def render_comparison(baseline, current):
            for item in comparison_tree.get_children():
                comparison_tree.delete(item)
            for key, label in metrics:
                if key in ("total_assets", "total_liabilities", "net_position"):
                    base_value = baseline[key]
                    current_value = current[key]
                else:
                    base_value = float(baseline.get(key, 0.0) or 0.0)
                    current_value = float(current.get(key, 0.0) or 0.0)
                change = current_value - base_value
                percent = (change / abs(base_value) * 100.0) if abs(base_value) >= 0.0001 else None
                status = "نمو" if change > 0.005 else ("تراجع" if change < -0.005 else "ثابت")
                status_text = status if key not in ("payables", "other_liabilities", "total_liabilities") else ("زيادة التزام" if change > 0.005 else ("انخفاض التزام" if change < -0.005 else "ثابت"))
                pct_text = f"{percent:+.2f}%" if percent is not None else "غير محسوبة"
                comparison_tree.insert("", "end", values=(fix_arabic(status_text, for_ui=True), pct_text, f"{change:+,.2f} {CURRENCY}", f"{current_value:,.2f} {CURRENCY}", f"{base_value:,.2f} {CURRENCY}", fix_arabic(label, for_ui=True)))
            draw_chart(baseline, current)
            comparison_status.configure(text=fix_arabic("تمت المقارنة: القيم الموجبة في الموجودات وصافي الوضع تعني تحسناً، أما زيادة الالتزامات فتظهر كزيادة التزام.", for_ui=True), text_color="#2E7D32")

        def load_latest_baseline():
            row = self.db.cursor.execute("SELECT snapshot_date, period_label, cash, visa, cliq, bank, inventory_value, customer_receivables, supplier_payables, other_assets, other_liabilities, total_assets, total_liabilities, net_position, notes FROM financial_position_snapshots WHERE snapshot_type='baseline' ORDER BY snapshot_date DESC, id DESC LIMIT 1").fetchone()
            if not row:
                set_baseline_readonly(False)
                return
            keys = ["cash", "visa", "cliq", "bank", "inventory", "receivables", "payables", "other_assets", "other_liabilities"]
            values = dict(zip(keys, row[2:11]))
            values.update({"total_assets": row[11], "total_liabilities": row[12], "net_position": row[13]})
            state["baseline"] = values
            set_entries(baseline_entries, values)
            base_date.delete(0, "end"); base_date.insert(0, row[0])
            base_label.delete(0, "end"); base_label.insert(0, row[1] or "")
            base_notes.delete(0, "end"); base_notes.insert(0, row[14] or "")
            baseline_status.configure(text=fix_arabic(f"آخر مرجع محفوظ دائماً: {row[0]}", for_ui=True), text_color="#2E7D32")
            set_baseline_readonly(True)

        def fill_current():
            try:
                as_of = parse_date(current_date.get(), "تاريخ اللقطة")
                values = current_defaults(as_of)
                set_entries(current_entries, values)
                assets, liabilities, net = totals(values)
                values.update({"total_assets": assets, "total_liabilities": liabilities, "net_position": net})
                state["current"] = values
                if state.get("baseline"):
                    render_comparison(state["baseline"], values)
            except (ValueError, sqlite3.Error) as exc:
                self.show_msg("تعذر التعبئة", str(exc))

        def save_baseline():
            try:
                snap_date = parse_date(base_date.get(), "تاريخ المرجع")
                values = values_from_entries(baseline_entries)
                assets, liabilities, net = totals(values)
                existing = self.db.cursor.execute("SELECT id FROM financial_position_snapshots WHERE snapshot_type='baseline' ORDER BY snapshot_date DESC, id DESC LIMIT 1").fetchone()
                if existing:
                    self.show_msg("المرجع مثبت", "يوجد مرجع أساسي محفوظ مسبقاً. اللقطات الحالية لا تستبدله.")
                    return
                now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                self.db.cursor.execute("INSERT INTO financial_position_snapshots (snapshot_date, period_label, snapshot_type, cash, visa, cliq, bank, inventory_value, customer_receivables, supplier_payables, other_assets, other_liabilities, total_assets, total_liabilities, net_position, notes, user, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", (snap_date, base_label.get().strip() or "مرجع أساسي", "baseline", values["cash"], values["visa"], values["cliq"], values["bank"], values["inventory"], values["receivables"], values["payables"], values["other_assets"], values["other_liabilities"], assets, liabilities, net, base_notes.get().strip(), self.current_user, now))
                self.db.conn.commit()
                values.update({"total_assets": assets, "total_liabilities": liabilities, "net_position": net})
                state["baseline"] = values
                set_baseline_readonly(True)
                if state.get("current"):
                    render_comparison(values, state["current"])
                baseline_status.configure(text=fix_arabic(f"تم تثبيت المرجع: {snap_date}", for_ui=True), text_color="#2E7D32")
                self.log_action("تثبيت مرجع الوضع المالي", "financial_position_snapshots", f"التاريخ: {snap_date}")
                refresh_history()
                self.show_msg("تم الحفظ", f"تم تثبيت المرجع الأساسي بتاريخ {snap_date}.")
            except (ValueError, sqlite3.Error) as exc:
                self.db.conn.rollback()
                self.show_msg("تعذر تثبيت المرجع", str(exc))

        def save_current():
            try:
                # Always reload the durable baseline before comparison, including after app restart.
                load_latest_baseline()
                snap_date = parse_date(current_date.get(), "تاريخ اللقطة")
                values = values_from_entries(current_entries)
                assets, liabilities, net = totals(values)
                now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                self.db.cursor.execute("INSERT INTO financial_position_snapshots (snapshot_date, period_label, snapshot_type, cash, visa, cliq, bank, inventory_value, customer_receivables, supplier_payables, other_assets, other_liabilities, total_assets, total_liabilities, net_position, notes, user, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", (snap_date, current_label.get().strip() or "لقطة حالية", "current", values["cash"], values["visa"], values["cliq"], values["bank"], values["inventory"], values["receivables"], values["payables"], values["other_assets"], values["other_liabilities"], assets, liabilities, net, current_notes.get().strip(), self.current_user, now))
                self.db.conn.commit()
                values.update({"total_assets": assets, "total_liabilities": liabilities, "net_position": net})
                state["current"] = values
                if state["baseline"]:
                    render_comparison(state["baseline"], values)
                else:
                    comparison_status.configure(text=fix_arabic("تم حفظ اللقطة، لكن لا توجد خانة مرجعية للمقارنة بعد.", for_ui=True), text_color="#8A5A00")
                self.log_action("حفظ لقطة الوضع المالي", "financial_position_snapshots", f"التاريخ: {snap_date}")
                refresh_history()
                self.show_msg("تم الحفظ", "تم حفظ اللقطة الحالية وإظهار المقارنة إن وجد المرجع الأساسي.")
            except (ValueError, sqlite3.Error) as exc:
                self.db.conn.rollback()
                self.show_msg("تعذر حفظ اللقطة", str(exc))

        def refresh_history():
            for item in history_tree.get_children():
                history_tree.delete(item)
            rows = self.db.cursor.execute("SELECT snapshot_date, period_label, snapshot_type, total_assets, total_liabilities, net_position FROM financial_position_snapshots ORDER BY snapshot_date DESC, id DESC LIMIT 12").fetchall()
            for snap_date, label, snap_type, assets, liabilities, net in rows:
                type_label = "مرجع أساسي" if snap_type == "baseline" else "لقطة حالية"
                history_tree.insert("", "end", values=(f"{float(net or 0):,.2f} {CURRENCY}", f"{float(liabilities or 0):,.2f} {CURRENCY}", f"{float(assets or 0):,.2f} {CURRENCY}", fix_arabic(type_label, for_ui=True), snap_date, fix_arabic(label or "", for_ui=True)))

        load_latest_baseline()
        refresh_history()
        fill_current()
        baseline = state.get("baseline")
        if baseline and state.get("current"):
            render_comparison(baseline, state["current"])

    def ui_reports(self):
        for w in self.main_view.winfo_children(): w.destroy()
        self.create_header("التقارير والأرباح")
        f_top = ctk.CTkFrame(self.main_view, fg_color="transparent"); f_top.pack(fill="x", padx=20, pady=(10, 15))
        ctk.CTkButton(f_top, text=fix_arabic("فلترة", for_ui=True), command=self.refresh_reports, font=FONT_BOLD, fg_color=COLOR_CRIMSON, height=40, width=120).pack(side="right", padx=5)
        self.rep_to = ctk.CTkEntry(f_top, placeholder_text="YYYY-MM-DD", width=150, height=40, justify="right", font=FONT_NORMAL_BOLD); self.rep_to.pack(side="right", padx=5)
        ctk.CTkLabel(f_top, text=fix_arabic("إلى:", for_ui=True), font=FONT_BOLD, text_color=COLOR_CRIMSON).pack(side="right", padx=2)
        self.rep_from = ctk.CTkEntry(f_top, placeholder_text="YYYY-MM-DD", width=150, height=40, justify="right", font=FONT_NORMAL_BOLD); self.rep_from.pack(side="right", padx=5)
        ctk.CTkLabel(f_top, text=fix_arabic("من:", for_ui=True), font=FONT_BOLD, text_color=COLOR_CRIMSON).pack(side="right", padx=2)
        ctk.CTkButton(f_top, text=fix_arabic("جرد الكاش اليومي", for_ui=True), command=self.show_cash_reconciliation, font=FONT_BOLD, fg_color="#2e7d32", height=40).pack(side="left", padx=5)
        ctk.CTkButton(f_top, text=fix_arabic("تقرير الأرباح والخسائر P&L", for_ui=True), command=self.show_p_and_l_statement, font=FONT_BOLD, fg_color="#006064", height=40).pack(side="left", padx=5)
        ctk.CTkButton(f_top, text=fix_arabic("التقرير الشهري والإقفال", for_ui=True), command=self.open_monthly_financial_report_dialog, font=FONT_BOLD, fg_color="#6A1B9A", hover_color="#4A148C", height=40).pack(side="left", padx=5)
        
        # Use CTkFrame instead of CTkScrollableFrame to allow it to expand fully within the main scrollable view
        self.rep_body = ctk.CTkFrame(self.main_view, fg_color="transparent"); self.rep_body.pack(fill="both", expand=True, padx=10, pady=10)
        self.refresh_reports()

    def refresh_reports(self):
        for w in self.rep_body.winfo_children(): w.destroy()
        try:
            start, end = self.rep_from.get(), self.rep_to.get()
            where, params = self.date_filter("date", start, end)
            def scalar(query, values=params):
                self.db.cursor.execute(query + (" " + where if where else ""), values); return float(self.db.cursor.fetchone()[0] or 0.0)
            
            s_rev = scalar("SELECT SUM(total) FROM sales")
            s_cogs = scalar("SELECT SUM(buy_cost) FROM sales")
            s_prof = s_rev - s_cogs
            
            m_rev = scalar("SELECT SUM(revenue) FROM maintenance")
            m_cost = scalar("SELECT SUM(internal_cost) FROM maintenance")
            m_prof = m_rev - m_cost
            
            t_comm = scalar("SELECT SUM(commission) FROM transfers")
            exp = scalar("SELECT SUM(amount) FROM expenses")
            purch = scalar("SELECT SUM(qty * cost) FROM purchases")
            
            self.db.cursor.execute("SELECT COALESCE(SUM(buy_price * stock),0), COALESCE(SUM(sell_price * stock),0) FROM products")
            stock_buy, stock_sell = self.db.cursor.fetchone(); stock_buy, stock_sell = float(stock_buy or 0), float(stock_sell or 0)
            
            net_profit = s_prof + m_prof + t_comm - exp
            
            # 1. Main Summary Table (Gray/White alternating)
            f_sum = ctk.CTkFrame(self.rep_body, corner_radius=15, border_width=1, fg_color="#EEEEEE"); f_sum.pack(fill="x", pady=10, padx=10)
            items = [
                ("إجمالي المبيعات", s_rev, "#1565C0"),
                ("قيمة المنتجات المباعة (من رأس المال - COGS)", s_cogs, "#C62828"),
                ("ربح المبيعات الصافي", s_prof, "#2E7D32"),
                ("إجمالي إيرادات الصيانة", m_rev, "#1565C0"),
                ("تكلفة قطع الصيانة", m_cost, "#C62828"),
                ("ربح الصيانة الصافي", m_prof, "#2E7D32"),
                ("إجمالي عمولات الحوالات والفواتير", t_comm, "#00838F"),
                ("إجمالي المصاريف", exp, "#C62828"),
                ("إجمالي المشتريات (الكمية × تكلفة القطعة)", purch, "#5D4037")
            ]
            for i, (label, val, color) in enumerate(items):
                row_bg = "#FFFFFF" if i % 2 == 0 else "#F5F5F5"
                row = ctk.CTkFrame(f_sum, fg_color=row_bg, corner_radius=0); row.pack(fill="x", padx=2, pady=1)
                ctk.CTkLabel(row, text=fix_arabic(f"{label}", for_ui=True), font=FONT_BOLD, text_color=COLOR_TEXT_DARK).pack(side="right", padx=20, pady=8)
                ctk.CTkLabel(row, text=fix_arabic(f"{val:.2f} {CURRENCY}", for_ui=True), font=FONT_BOLD, text_color=color).pack(side="left", padx=20, pady=8)
            
            # 2. Inventory Valuation
            f_inv = ctk.CTkFrame(self.rep_body, corner_radius=15, border_width=2, border_color="#2e7d32", fg_color="#F1F8E9"); f_inv.pack(fill="x", pady=15, padx=10)
            ctk.CTkLabel(f_inv, text=fix_arabic("تقييم المخزون الحالي", for_ui=True), font=FONT_BOLD, text_color="#1B5E20").pack(pady=5)
            row_inv = ctk.CTkFrame(f_inv, fg_color="transparent"); row_inv.pack(fill="x", padx=20, pady=10)
            ctk.CTkLabel(row_inv, text=fix_arabic(f"قيمة المخزون (سعر الشراء): {stock_buy:.2f} {CURRENCY}", for_ui=True), font=FONT_NORMAL_BOLD, text_color="#1B5E20").pack(side="right", padx=20)
            ctk.CTkLabel(row_inv, text=fix_arabic(f"القيمة المتوقعة (سعر البيع): {stock_sell:.2f} {CURRENCY}", for_ui=True), font=FONT_NORMAL_BOLD, text_color="#1565C0").pack(side="left", padx=20)
            
            # 3. Net Profit (Large Gold Box) - Expanded padding for better visibility
            f_profit = ctk.CTkFrame(self.rep_body, corner_radius=15, border_width=2, border_color="#FBC02D", fg_color="#FFFDE7"); f_profit.pack(fill="x", pady=25, padx=10)
            ctk.CTkLabel(f_profit, text=fix_arabic("صافي الربح الفعلي", for_ui=True), font=("Arial", 22, "bold"), text_color="#F57F17").pack(pady=(15, 10))
            ctk.CTkLabel(f_profit, text=fix_arabic(f"{net_profit:.2f} {CURRENCY}", for_ui=True), font=("Arial", 42, "bold"), text_color="#2E7D32").pack(pady=(0, 20))
            
            # Extra spacer at the bottom to ensure full scroll reach
            ctk.CTkLabel(self.rep_body, text="", height=50).pack()
            
        except Exception as exc: self.show_msg("خطأ في التقرير", str(exc))


    def show_p_and_l_statement(self):
        try:
            start, end = self.rep_from.get(), self.rep_to.get()
            where, params = self.date_filter("date", start, end)
            
            def scalar(query, values=params):
                self.db.cursor.execute(query + (" " + where if where else ""), values)
                return float(self.db.cursor.fetchone()[0] or 0.0)

            # Revenue Components
            s_rev = scalar("SELECT SUM(total) FROM sales")
            m_rev = scalar("SELECT SUM(revenue) FROM maintenance")
            t_comm = scalar("SELECT SUM(commission) FROM transfers")
            total_revenue = s_rev + m_rev + t_comm

            # Cost Components
            s_cogs = scalar("SELECT SUM(buy_cost) FROM sales")
            m_cost = scalar("SELECT SUM(internal_cost) FROM maintenance")
            expenses = scalar("SELECT SUM(amount) FROM expenses")
            total_costs = s_cogs + m_cost + expenses

            net_profit = total_revenue - total_costs
            
            win = ctk.CTkToplevel(self); win.title(fix_arabic("تقرير الأرباح والخسائر P&L Statement", is_title=True))
            win.geometry("600x750"); win.attributes("-topmost", True); win.grab_set()
            
            ctk.CTkLabel(win, text=fix_arabic("بيان الأرباح والخسائر الرسمي", for_ui=True), font=("Arial", 22, "bold"), text_color=COLOR_CRIMSON).pack(pady=20)
            ctk.CTkLabel(win, text=fix_arabic(f"الفترة: {start or 'البداية'} إلى {end or 'اليوم'}", for_ui=True), font=FONT_NORMAL_BOLD).pack(pady=5)
            
            # 1. Revenue Frame
            f_rev = ctk.CTkFrame(win, fg_color="#E3F2FD", corner_radius=15, border_width=1); f_rev.pack(fill="x", padx=30, pady=10)
            ctk.CTkLabel(f_rev, text=fix_arabic("أولاً: إجمالي الإيرادات (Revenue)", for_ui=True), font=FONT_BOLD, text_color="#0D47A1").pack(pady=10)
            rev_items = [("مبيعات المنتجات", s_rev), ("إيرادات الصيانة", m_rev), ("عمولات الخدمات", t_comm)]
            for lbl, val in rev_items:
                r = ctk.CTkFrame(f_rev, fg_color="transparent"); r.pack(fill="x", padx=20, pady=2)
                ctk.CTkLabel(r, text=fix_arabic(lbl, for_ui=True), font=FONT_NORMAL_BOLD).pack(side="right")
                ctk.CTkLabel(r, text=f"{val:.2f} {CURRENCY}", font=FONT_BOLD).pack(side="left")
            ctk.CTkLabel(f_rev, text=f"-------------------------", text_color="gray").pack()
            ctk.CTkLabel(f_rev, text=fix_arabic(f"مجموع الإيرادات: {total_revenue:.2f} {CURRENCY}", for_ui=True), font=FONT_BOLD, text_color="#1565C0").pack(pady=10)

            # 2. Costs Frame
            f_cost = ctk.CTkFrame(win, fg_color="#FFEBEE", corner_radius=15, border_width=1); f_cost.pack(fill="x", padx=30, pady=10)
            ctk.CTkLabel(f_cost, text=fix_arabic("ثانياً: التكاليف والمصاريف (Costs)", for_ui=True), font=FONT_BOLD, text_color="#C62828").pack(pady=10)
            cost_items = [("تكلفة البضاعة المباعة", s_cogs), ("تكلفة الصيانة الداخلية", m_cost), ("المصاريف التشغيلية", expenses)]
            for lbl, val in cost_items:
                r = ctk.CTkFrame(f_cost, fg_color="transparent"); r.pack(fill="x", padx=20, pady=2)
                ctk.CTkLabel(r, text=fix_arabic(lbl, for_ui=True), font=FONT_NORMAL_BOLD).pack(side="right")
                ctk.CTkLabel(r, text=f"{val:.2f} {CURRENCY}", font=FONT_BOLD).pack(side="left")
            ctk.CTkLabel(f_cost, text=f"-------------------------", text_color="gray").pack()
            ctk.CTkLabel(f_cost, text=fix_arabic(f"مجموع التكاليف: {total_costs:.2f} {CURRENCY}", for_ui=True), font=FONT_BOLD, text_color="#D32F2F").pack(pady=10)

            # 3. Net Profit Frame
            f_net = ctk.CTkFrame(win, fg_color="#E8F5E9", corner_radius=15, border_width=2, border_color="#2E7D32"); f_net.pack(fill="x", padx=30, pady=20)
            ctk.CTkLabel(f_net, text=fix_arabic("صافي الربح الحقيقي (Net Profit)", for_ui=True), font=("Arial", 20, "bold"), text_color="#1B5E20").pack(pady=10)
            ctk.CTkLabel(f_net, text=f"{net_profit:.2f} {CURRENCY}", font=("Arial", 32, "bold"), text_color="#2E7D32").pack(pady=10)
            ctk.CTkLabel(f_net, text=fix_arabic("هذا المبلغ يمثل صافي الربح القابل للسحب بعد تغطية كافة التكاليف.", for_ui=True), font=("Arial", 11), text_color="#388E3C").pack(pady=5)

            ctk.CTkButton(win, text=fix_arabic("إغلاق التقرير", for_ui=True), command=win.destroy, font=FONT_BOLD, fg_color=COLOR_CRIMSON, height=45).pack(pady=20)

        except Exception as e:
            self.show_msg("خطأ في التقرير", str(e))

    def show_cash_reconciliation(self):
        today = datetime.datetime.now().strftime("%Y-%m-%d")
        
        # Payment breakdown queries
        def get_pm_sum(table, col, pm, extra_where=""):
            w = f"date=? AND payment_method=?" + (f" AND ({extra_where})" if extra_where else "")
            self.db.cursor.execute(f"SELECT COALESCE(SUM({col}),0) FROM {table} WHERE {w}", (today, pm))
            return self.db.cursor.fetchone()[0] or 0.0

        # Sales by PM
        s_cash = get_pm_sum("sales", "total", "Cash")
        s_visa = get_pm_sum("sales", "total", "Visa")
        s_cliq = get_pm_sum("sales", "total", "CLIQ")
        s_sum = s_cash + s_visa + s_cliq
        
        # Maintenance by PM
        m_cash = get_pm_sum("maintenance", "revenue", "Cash")
        m_visa = get_pm_sum("maintenance", "revenue", "Visa")
        m_cliq = get_pm_sum("maintenance", "revenue", "CLIQ")
        m_sum = m_cash + m_visa + m_cliq
        
        # Transfers by PM
        def get_transfer_pm(t_type, pm):
            self.db.cursor.execute(f"SELECT COALESCE(SUM(amount + commission),0) FROM transfers WHERE type=? AND payment_method=? AND date=?", (t_type, pm, today))
            return self.db.cursor.fetchone()[0] or 0.0

        # دفع فاتورة حسب طريقة الدفع
        def get_bill_pm(pm):
            self.db.cursor.execute("SELECT COALESCE(SUM(amount + commission),0) FROM transfers WHERE type='دفع فاتورة' AND payment_method=? AND date=?", (pm, today))
            return self.db.cursor.fetchone()[0] or 0.0

        # دخول حوالة حسب طريقة الدفع
        def get_in_pm(pm):
            self.db.cursor.execute("SELECT COALESCE(SUM(amount + commission),0) FROM transfers WHERE type='دخول حوالة' AND payment_method=? AND date=?", (pm, today))
            return self.db.cursor.fetchone()[0] or 0.0

        # خروج حوالة بجميع طرق الدفع (يُخصم النقد الصافي من الدرج: amount - commission)
        def get_out_cash_all():
            self.db.cursor.execute("SELECT COALESCE(SUM(amount - commission),0) FROM transfers WHERE type='خروج حوالة' AND date=?", (today,))
            return self.db.cursor.fetchone()[0] or 0.0

        # خروج حوالة عبر الفيزا أو الكليك (يزيد رصيد الفيزا أو الكليك بقيمة العقد الإجمالية = amount)
        def get_out_digital(pm):
            self.db.cursor.execute("SELECT COALESCE(SUM(amount),0) FROM transfers WHERE type='خروج حوالة' AND payment_method=? AND date=?", (pm, today))
            return self.db.cursor.fetchone()[0] or 0.0

        t_in_cash, t_in_visa, t_in_cliq = get_in_pm("Cash"), get_in_pm("Visa"), get_in_pm("CLIQ")
        b_pay_cash, b_pay_visa, b_pay_cliq = get_bill_pm("Cash"), get_bill_pm("Visa"), get_bill_pm("CLIQ")
        t_out_net_all = get_out_cash_all() # الصافي المخصوم من الدرج لكافة حوالات الخروج
        t_out_visa_raw = get_out_digital("Visa")
        t_out_cliq_raw = get_out_digital("CLIQ")

        # إجمالي الفيزا والكليك: مبيعات + صيانة + دخول حوالة + دفع فاتورة + خروج حوالة (بكامل القيمة)
        total_visa = s_visa + m_visa + t_in_visa + b_pay_visa + t_out_visa_raw
        total_cliq = s_cliq + m_cliq + t_in_cliq + b_pay_cliq + t_out_cliq_raw
        
        # Fetch opening balance
        self.db.cursor.execute("SELECT value FROM settings WHERE key='opening_balance'")
        open_bal = float(self.db.cursor.fetchone()[0] or 0.0)
        
        # الكاش المفترض في الدرج:
        # - رصيد البداية + المبيعات النقدية + إيرادات الصيانة النقدية
        # - دخول حوالة نقداً + دفع فاتورة نقداً
        # - خروج حوالة (تخصم من الدرج بغض النظر عن طريقة الدفع)
        expected_cash = open_bal + s_cash + m_cash + t_in_cash + b_pay_cash - t_out_net_all
        total_liquidity = expected_cash + total_visa + total_cliq
        
        win = ctk.CTkToplevel(self)
        win.title(fix_arabic("جرد الكاش اليومي وتعدد الدفع", is_title=True))
        win.geometry("580x780")
        win.attributes("-topmost", True)
        win.grab_set()
        
        scroll = ctk.CTkScrollableFrame(win, fg_color="transparent")
        scroll.pack(fill="both", expand=True, padx=10, pady=10)
        
        ctk.CTkLabel(scroll, text=fix_arabic(f"جرد الكاش وتفصيل الدفع لتاريخ: {today}", for_ui=True), font=("Arial", 18, "bold"), text_color=COLOR_CRIMSON).pack(pady=10)
        
        # Opening Balance Section
        f_open = ctk.CTkFrame(scroll, fg_color="#FFF9C4", corner_radius=15, border_width=1, border_color="#FBC02D")
        f_open.pack(fill="x", padx=10, pady=5)
        ctk.CTkLabel(f_open, text=fix_arabic("رصيد بداية الصندوق اليومي", for_ui=True), font=FONT_BOLD, text_color="#F57F17").pack(pady=5)
        row_o = ctk.CTkFrame(f_open, fg_color="transparent"); row_o.pack(fill="x", padx=20, pady=5)
        ctk.CTkLabel(row_o, text=fix_arabic("أدخل رصيد البداية:", for_ui=True), font=FONT_NORMAL_BOLD).pack(side="right", padx=10)
        e_open = ctk.CTkEntry(row_o, width=120, justify="center"); e_open.insert(0, str(open_bal)); e_open.pack(side="right", padx=5)
        
        def save_opening():
            try:
                val = float(e_open.get())
                self.db.cursor.execute("UPDATE settings SET value=? WHERE key='opening_balance'", (str(val),))
                self.db.conn.commit()
                win.destroy(); self.show_cash_reconciliation()
            except: pass
            
        ctk.CTkButton(row_o, text=fix_arabic("تحديث الجرد", for_ui=True), command=save_opening, font=FONT_BOLD, width=140, height=40, fg_color="#F57F17", hover_color="#E65100").pack(side="left", padx=10)

        # Breakdown card
        f_break = ctk.CTkFrame(scroll, fg_color=COLOR_BG_LIGHT, corner_radius=15)
        f_break.pack(fill="x", padx=10, pady=5)
        ctk.CTkLabel(f_break, text=fix_arabic("إجمالي السيولة حسب طريقة الدفع", for_ui=True), font=FONT_BOLD, text_color="#1565C0").pack(pady=8)
        
        pm_items = [
            ("رصيد الكاش الفعلي (Cash):", expected_cash),
            ("إجمالي الفيزا (Visa):", total_visa),
            ("إجمالي الكليك (CLIQ):", total_cliq)
        ]
        for lbl, val in pm_items:
            row = ctk.CTkFrame(f_break, fg_color="transparent")
            row.pack(fill="x", padx=15, pady=4)
            ctk.CTkLabel(row, text=fix_arabic(lbl, for_ui=True), font=FONT_NORMAL_BOLD).pack(side="right", padx=10)
            ctk.CTkLabel(row, text=f"{val:.2f} {CURRENCY}", font=FONT_BOLD, text_color="#2E7D32" if val >= 0 else COLOR_CRIMSON).pack(side="left", padx=10)

        f_box = ctk.CTkFrame(scroll, fg_color=COLOR_BG_LIGHT, corner_radius=15)
        f_box.pack(fill="both", expand=True, padx=10, pady=10)
        ctk.CTkLabel(f_box, text=fix_arabic("حركة الدرج النقدي اليومية", for_ui=True), font=FONT_BOLD, text_color=COLOR_CRIMSON).pack(pady=8)
        
        items = [
            ("رصيد البداية (كاش):", open_bal),
            ("المبيعات النقدية:", s_cash),
            ("إيرادات الصيانة النقدية:", m_cash),
            ("استلام حوالة كاش (مع العمولة):", t_in_cash),
            ("دفع فاتورة كاش (مع العمولة):", b_pay_cash),
            ("ارسال حوالة كاش (مخصوماً منها العمولة):", -t_out_net_all)
        ]
        
        for lbl, val in items:
            row = ctk.CTkFrame(f_box, fg_color="transparent")
            row.pack(fill="x", padx=15, pady=5)
            ctk.CTkLabel(row, text=fix_arabic(lbl, for_ui=True), font=FONT_NORMAL_BOLD).pack(side="right", padx=10)
            ctk.CTkLabel(row, text=f"{val:.2f} {CURRENCY}", font=FONT_BOLD, text_color=COLOR_CRIMSON_DARK if val < 0 else COLOR_TEXT_DARK).pack(side="left", padx=10)
            
        # Summary Frame at bottom
        f_total = ctk.CTkFrame(scroll, fg_color="#E8F5E9", corner_radius=15, border_width=2, border_color="#2E7D32")
        f_total.pack(fill="x", padx=10, pady=10)
        
        row_c = ctk.CTkFrame(f_total, fg_color="transparent"); row_c.pack(fill="x", padx=20, pady=5)
        ctk.CTkLabel(row_c, text=fix_arabic("الكاش المفترض في الدرج:", for_ui=True), font=("Arial", 16, "bold"), text_color="#1B5E20").pack(side="right")
        ctk.CTkLabel(row_c, text=f"{expected_cash:.2f} {CURRENCY}", font=("Arial", 20, "bold"), text_color="#2E7D32").pack(side="left")
        
        row_l = ctk.CTkFrame(f_total, fg_color="transparent"); row_l.pack(fill="x", padx=20, pady=5)
        ctk.CTkLabel(row_l, text=fix_arabic("إجمالي السيولة (كاش + بنك):", for_ui=True), font=("Arial", 18, "bold"), text_color="#0D47A1").pack(side="right")
        ctk.CTkLabel(row_l, text=f"{total_liquidity:.2f} {CURRENCY}", font=("Arial", 24, "bold"), text_color="#1565C0").pack(side="left")
        win.update_idletasks()

    def _get_shop_info(self):
        """Fetch current shop settings (name, phone, location) dynamically from database."""
        name, phone, location = SHOP_NAME, PHONE, LOCATION
        try:
            self.db.cursor.execute("SELECT key, value FROM settings WHERE key IN ('shop_name', 'phone', 'location')")
            rows = self.db.cursor.fetchall()
            for k, v in rows:
                if k == 'shop_name' and v: name = v
                elif k == 'phone' and v: phone = v
                elif k == 'location' and v: location = v
        except Exception:
            pass
        return name, phone, location

    def generate_invoice(self, total, type="SALE", extra=None):
        inv_dir = "invoices"
        try:
            row = self.db.cursor.execute("SELECT value FROM settings WHERE key='invoice_dir'").fetchone()
            if row and row[0]:
                inv_dir = row[0]
        except Exception:
            pass
        
        today_folder = datetime.datetime.now().strftime("%Y-%m-%d")
        target_folder = Path(inv_dir) / today_folder
        try:
            target_folder.mkdir(parents=True, exist_ok=True)
        except Exception:
            target_folder = Path("invoices") / today_folder
            target_folder.mkdir(parents=True, exist_ok=True)

        filename = f"Invoice_{type}_{datetime.datetime.now().strftime('%H%M%S_%f')[:10]}.png"
        inv_path = str(target_folder / filename)

        img = Image.new('RGB', (500, 850), color=(255, 255, 255)); d = ImageDraw.Draw(img)
        d.rectangle([0, 0, 500, 100], fill=COLOR_CRIMSON)
        try: font = ImageFont.truetype("arial.ttf", 20); bfont = ImageFont.truetype("arial.ttf", 28)
        except: font = bfont = None
        
        s_name, s_phone, s_loc = self._get_shop_info()
        d.text((250, 50), fix_arabic(s_name, for_ui=False), fill=(255,255,255), font=bfont, anchor="mm")
        d.text((450, 130), fix_arabic(f"الموقع: {s_loc}", for_ui=False), fill=(0,0,0), font=font, anchor="rm")
        d.text((450, 165), fix_arabic(f"الهاتف: {s_phone}", for_ui=False), fill=(0,0,0), font=font, anchor="rm")
        d.text((450, 200), fix_arabic(f"التاريخ: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M')}", for_ui=False), fill=(0,0,0), font=font, anchor="rm")
        d.line([20, 230, 480, 230], fill=(0,0,0), width=2); y = 270
        
        if extra and 'client' in extra:
            d.text((450, y), fix_arabic(f"العميل: {extra['client']}", for_ui=False), fill=(0,0,0), font=font, anchor="rm"); y += 40
            
        if extra and 'payment' in extra:
            d.text((450, y), fix_arabic(f"طريقة الدفع: {extra['payment']}", for_ui=False), fill=(165,42,42), font=font, anchor="rm"); y += 40
            
        if type == "SALE":
            for i in self.cart: 
                d.text((450, y), fix_arabic(f"{i['name']} x{i['qty']} : {i['total']:.2f}", for_ui=False), fill=(0,0,0), font=font, anchor="rm"); y += 40
        elif type == "MAINTENANCE":
            d.text((450, y), fix_arabic(f"الجهاز: {extra['device']}", for_ui=False), fill=(0,0,0), font=font, anchor="rm"); y += 40
            d.text((450, y), fix_arabic(f"الإصلاح: {extra['desc']}", for_ui=False), fill=(0,0,0), font=font, anchor="rm"); y += 40
        elif type == "TRANSFER":
            raw_t = extra.get('type', '')
            # User rule for invoice titles:
            # - دخول حوالة -> ارسال حوالة
            # - خروج حوالة -> استلام حوالة
            # - دفع فاتورة -> دفع فاتورة
            if raw_t == "دخول حوالة":
                inv_t = "ارسال حوالة"
            elif raw_t == "خروج حوالة":
                inv_t = "استلام حوالة"
            else:
                inv_t = "دفع فاتورة"
            d.text((450, y), fix_arabic(f"النوع: {inv_t}", for_ui=False), fill=(0,0,0), font=font, anchor="rm"); y += 40
            d.text((450, y), fix_arabic(f"المرجع: {extra['ref']}", for_ui=False), fill=(0,0,0), font=font, anchor="rm"); y += 40
            
        if extra and "points" in extra and extra['points'] > 0:
            d.text((450, y+20), fix_arabic(f"النقاط المكتسبة: {extra['points']}", for_ui=False), fill=COLOR_CRIMSON, font=font, anchor="rm"); y += 50
            
        d.rectangle([20, y+20, 480, y+100], outline=COLOR_CRIMSON, width=3)
        d.text((250, y+60), fix_arabic(f"الإجمالي: {total:.2f} {CURRENCY}", for_ui=False), fill=(0,0,0), font=bfont, anchor="mm")
        img.save(inv_path)
        
        # V115: Copy image to clipboard for easy WhatsApp sharing
        if sys.platform == "win32":
            try:
                import win32clipboard
                output = io.BytesIO()
                img.convert('RGB').save(output, 'BMP')
                data = output.getvalue()[14:]
                output.close()
                win32clipboard.OpenClipboard()
                win32clipboard.EmptyClipboard()
                win32clipboard.SetClipboardData(win32clipboard.CF_DIB, data)
                win32clipboard.CloseClipboard()
            except: pass

        # Always show image preview for the user (Windows standard behavior)
        try:
            if sys.platform == "win32":
                os.startfile(inv_path)
            else:
                # For non-windows systems (like development environment), just skip or use a viewer if available
                pass
        except Exception:
            pass

        # Direct Thermal Printing for Xprinter XP-Q800 (80mm) in the background
        if sys.platform == "win32":
            try:
                import win32print
                import win32ui
                from PIL import ImageWin
                printer_name = None
                printers = win32print.EnumPrinters(win32print.PRINTER_ENUM_LOCAL | win32print.PRINTER_ENUM_CONNECTIONS)
                for p in printers:
                    if "xprinter" in p[2].lower() or "xp-q800" in p[2].lower() or "pos" in p[2].lower() or "thermal" in p[2].lower():
                        printer_name = p[2]
                        break
                if not printer_name:
                    printer_name = win32print.GetDefaultPrinter()
                
                if printer_name:
                    hPrinter = win32print.OpenPrinter(printer_name)
                    try:
                        hdc = win32ui.CreateDC()
                        hdc.CreatePrinterDC(printer_name)
                        hdc.StartDoc("Trend Center Invoice")
                        hdc.StartPage()
                        
                        # 80mm thermal printer printable width (~576 dots at 203 DPI)
                        w, h = img.size
                        target_w = 576
                        target_h = int(h * (target_w / w))
                        print_img = img.resize((target_w, target_h), Image.Resampling.LANCZOS)
                        
                        dib = ImageWin.Dib(print_img)
                        dib.draw(hdc.GetHandleOutput(), (0, 0, target_w, target_h))
                        
                        hdc.EndPage()
                        hdc.EndDoc()
                        hdc.DeleteDC()
                    finally:
                        win32print.ClosePrinter(hPrinter)
            except Exception:
                # If printing fails, the image is already shown by startfile above
                pass
        
        # WhatsApp Marketing Integration with Loyalty Points Balance
        phone = extra.get('phone') if extra else None
        client = extra.get('client') if extra else "العميل"
        if phone:
            # Fetch total points for customer
            total_pts = 0
            try:
                self.db.cursor.execute("SELECT points FROM customers WHERE phone=?", (phone,))
                res = self.cursor.fetchone()
                if res:
                    total_pts = int(res[0] or 0)
            except Exception:
                pass
            
            earned_pts = extra.get('points', 0)
            service_desc = "المبيعات" if type == "SALE" else ("الصيانة" if type == "MAINTENANCE" else "الخدمات المالية")
            
            s_name, s_phone, s_loc = self._get_shop_info()
            msg = (
                f"مرحباً بك يا {client} 🌸\n"
                f"شكراً لثقتك وزيارتك لـ {s_name} ({s_loc}).\n\n"
                f"✅ تمت خدمة ({service_desc}) بنجاح.\n"
                f"💰 المبلغ الإجمالي: {total:.2f} {CURRENCY}\n"
            )
            if earned_pts > 0:
                msg += f"🎁 النقاط المكتسبة لهذه العملية: +{earned_pts} نقطة\n"
            if total_pts > 0:
                msg += f"🌟 رصيد نقاط الولاء الإجمالي: {total_pts} نقطة\n"
            
            msg += "\nنسعد دائماً بخدمتكم! 🛍️✨"
            
            if messagebox.askyesno(str("تواصل واتساب"), str(f"هل تريد إرسال الفاتورة وتفاصيل الولاء للعميل {client} عبر واتساب فوراً؟")):
                self.send_whatsapp(phone, msg)

    def open_monthly_financial_report_dialog(self):
        """Open the Comprehensive Monthly Financial Report and Month-Closing Dialog."""
        mw = ctk.CTkToplevel(self)
        mw.title(fix_arabic("التقرير المالي الشهري الشامل والإقفال والترحيل", is_title=True))
        mw.geometry("820x680")
        mw.attributes("-topmost", True)
        mw.grab_set()

        ctk.CTkLabel(mw, text=fix_arabic("التقرير المالي الشهري الشامل والإقفال المالي", for_ui=True), font=FONT_BOLD, text_color=COLOR_CRIMSON).pack(pady=10)

        # Period selector frame
        sel_frame = ctk.CTkFrame(mw, fg_color="transparent")
        sel_frame.pack(fill="x", padx=20, pady=5)
        
        ctk.CTkLabel(sel_frame, text=fix_arabic("اختر الشهر (YYYY-MM):", for_ui=True), font=FONT_BOLD).pack(side="right", padx=5)
        now = datetime.datetime.now()
        default_month = f"{now.year:04d}-{now.month:02d}"
        month_entry = ctk.CTkEntry(sel_frame, width=130, height=38, font=FONT_NORMAL_BOLD, justify="center")
        month_entry.pack(side="right", padx=5)
        month_entry.insert(0, default_month)

        content_box = ctk.CTkTextbox(mw, width=780, height=450, font=("Courier", 13))
        content_box.pack(fill="both", expand=True, padx=20, pady=10)

        def generate_report():
            m_prefix = month_entry.get().strip()
            if not m_prefix or len(m_prefix) != 7:
                self.show_msg("تنبيه", "يرجى إدخال الشهر بالصيغة الصحيحة YYYY-MM"); return
            
            try:
                # 1. Opening balance / liquidity carried forward
                # Calculate net cash flows prior to m_prefix
                self.db.cursor.execute("SELECT COALESCE(SUM(total),0) FROM sales WHERE date < ?", (m_prefix + "-01",))
                prev_sales = self.db.cursor.fetchone()[0] or 0.0
                self.db.cursor.execute("SELECT COALESCE(SUM(revenue),0) FROM maintenance WHERE date < ?", (m_prefix + "-01",))
                prev_maint = self.db.cursor.fetchone()[0] or 0.0
                self.db.cursor.execute("SELECT COALESCE(SUM(commission),0) FROM transfers WHERE date < ?", (m_prefix + "-01",))
                prev_trans = self.db.cursor.fetchone()[0] or 0.0
                self.db.cursor.execute("SELECT COALESCE(SUM(amount),0) FROM expenses WHERE date < ?", (m_prefix + "-01",))
                prev_exp = self.db.cursor.fetchone()[0] or 0.0
                self.db.cursor.execute("SELECT COALESCE(SUM(cost * qty),0) FROM purchases WHERE date < ?", (m_prefix + "-01",))
                prev_pur = self.db.cursor.fetchone()[0] or 0.0

                opening_liquidity = (prev_sales + prev_maint + prev_trans) - (prev_exp + prev_pur)

                # 2. Current month revenues
                self.db.cursor.execute("SELECT COALESCE(SUM(total),0), COALESCE(SUM(buy_cost * qty),0), COUNT(*) FROM sales WHERE date LIKE ?", (m_prefix + "%",))
                s_rev, s_cogs, s_count = self.db.cursor.fetchone()

                self.db.cursor.execute("SELECT COALESCE(SUM(revenue),0), COALESCE(SUM(internal_cost),0), COUNT(*) FROM maintenance WHERE date LIKE ?", (m_prefix + "%",))
                m_rev, m_cost, m_count = self.db.cursor.fetchone()

                self.db.cursor.execute("SELECT COALESCE(SUM(commission),0), COUNT(*) FROM transfers WHERE date LIKE ?", (m_prefix + "%",))
                t_comm, t_count = self.db.cursor.fetchone()

                # Expenses & External Purchases
                self.db.cursor.execute("SELECT COALESCE(SUM(amount),0) FROM expenses WHERE date LIKE ?", (m_prefix + "%",))
                total_exp = self.db.cursor.fetchone()[0] or 0.0

                self.db.cursor.execute("SELECT COALESCE(SUM(cost * qty),0), COUNT(*) FROM purchases WHERE date LIKE ?", (m_prefix + "%",))
                pur_total, pur_count = self.db.cursor.fetchone()

                # Payment breakdown (Cash, Visa, CLIQ)
                self.db.cursor.execute("SELECT payment_method, COALESCE(SUM(total),0) FROM sales WHERE date LIKE ? GROUP BY payment_method", (m_prefix + "%",))
                sales_pay = dict(self.db.cursor.fetchall())

                self.db.cursor.execute("SELECT payment_method, COALESCE(SUM(revenue),0) FROM maintenance WHERE date LIKE ? GROUP BY payment_method", (m_prefix + "%",))
                maint_pay = dict(self.db.cursor.fetchall())

                cash_in = sales_pay.get("Cash", 0.0) + maint_pay.get("Cash", 0.0)
                visa_in = sales_pay.get("Visa", 0.0) + maint_pay.get("Visa", 0.0)
                cliq_in = sales_pay.get("CLIQ", 0.0) + maint_pay.get("CLIQ", 0.0)

                total_rev = (s_rev or 0.0) + (m_rev or 0.0) + (t_comm or 0.0)
                total_cogs = (s_cogs or 0.0) + (m_cost or 0.0)
                gross_profit = total_rev - total_cogs
                net_profit = gross_profit - total_exp

                closing_liquidity = opening_liquidity + cash_in + visa_in + cliq_in - total_exp - (pur_total or 0.0)

                report_text = f"""
========================================================================
       التقرير المالي الشهري الشامل والإقفال — Trend Center Jordan
========================================================================
 فترة التقرير: {m_prefix}
 تاريخ الإصدار: {datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")}
------------------------------------------------------------------------
 1. الرصيد المرحّل والافتتاحي:
    • رصيد السيولة المرحّل من الفترات السابقة: {opening_liquidity:.2f} دينار

 2. إيرادات العمليات للشهر ({m_prefix}):
    • إيرادات المبيعات (Sales): {s_rev:.2f} دينار (عدد: {s_count})
    • إيرادات الصيانة (Maintenance): {m_rev:.2f} دينار (عدد: {m_count})
    • عمولات الحوالات (Transfers): {t_comm:.2f} دينار (عدد: {t_count})
    • إجمالي الإيرادات الكلية: {total_rev:.2f} دينار

 3. التكاليف والمصروفات:
    • تكلفة البضاعة المباعة (COGS): {s_cogs:.2f} دينار
    • تكلفة قطع الصيانة المستهلكة: {m_cost:.2f} دينار
    • إجمالي تكلفة البضاعة والقطع: {total_cogs:.2f} دينار
    • مجمل الربح (Gross Profit): {gross_profit:.2f} دينار
    • المصروفات التشغيلية المسجلة: {total_exp:.2f} دينار
    • إجمالي المشتريات من مصادر خارجية: {pur_total:.2f} دينار (عدد الفواتير: {pur_count})

 4. صافي أرباح الشهر (Net Profit):
    • صافي الربح الحقيقي القابل للسحب: {net_profit:.2f} دينار

 5. تدفقات السيولة وحركة الدفع:
    • التحصيل النقدي (Cash In): {cash_in:.2f} دينار
    • تحصيل البطاقات (Visa In): {visa_in:.2f} دينار
    • تحصيل كليك (CLIQ In): {cliq_in:.2f} دينار
    • رصيد السيولة الختامي التقديري: {closing_liquidity:.2f} دينار
========================================================================
"""
                content_box.delete("1.0", "end")
                content_box.insert("1.0", fix_arabic(report_text, for_ui=True))

            except Exception as e:
                self.show_msg("خطأ", f"تعذر إنشاء التقرير: {str(e)}")

        def close_and_roll_month():
            m_prefix = month_entry.get().strip()
            if not m_prefix or len(m_prefix) != 7:
                self.show_msg("تنبيه", "يرجى تحديد الشهر المراد إقفاله بصيغة YYYY-MM"); return
            
            if not messagebox.askyesno(str("تأكيد الإقفال الشهري"), f"هل أنت متأكد من رغبتك في إقفال الشهر {m_prefix} وترحيل الأرصدة؟\nهذا الإجراء سيقوم بتسجيل قفل إداري ولن يسمح بتعديل حركات الشهر بعد اعتماده."):
                return
            
            try:
                now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                self.db.cursor.execute("INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", (f"closed_month_{m_prefix}", f"Closed by {self.current_user} at {now_str}"))
                self.db.conn.commit()
                self.log_action("إقفال شهر مالياً", "settings", f"الشهر المقفل: {m_prefix}")
                self.show_msg("نجاح", f"تم إقفال الشهر {m_prefix} بنجاح وترحيل الأرصدة للسجل المالي.")
                mw.destroy()
            except Exception as e:
                self.db.conn.rollback()
                self.show_msg("خطأ", f"تعذر إقفال الشهر: {str(e)}")

        btn_f = ctk.CTkFrame(mw, fg_color="transparent")
        btn_f.pack(fill="x", padx=20, pady=10)

        ctk.CTkButton(btn_f, text=fix_arabic("عرض وإعداد التقرير", for_ui=True), command=generate_report, font=FONT_BOLD, fg_color=COLOR_CRIMSON, height=45, width=220).pack(side="right", padx=10)
        ctk.CTkButton(btn_f, text=fix_arabic("إقفال الشهر وترحيل الأرصدة", for_ui=True), command=close_and_roll_month, font=FONT_BOLD, fg_color="#C62828", hover_color="#B71C1C", height=45, width=220).pack(side="left", padx=10)

        generate_report() # auto generate on open

if __name__ == "__main__":
    app = TrendCenterApp(); app.mainloop()
