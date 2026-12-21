import sqlite3
from werkzeug.security import generate_password_hash

DATABASE = "wasl.db"


def connect():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def create_database():
    conn = connect()

    conn.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            full_name TEXT NOT NULL DEFAULT '',
            username TEXT UNIQUE NOT NULL,
            email TEXT UNIQUE NOT NULL,
            phone TEXT UNIQUE,
            employee_code TEXT UNIQUE,
            password TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'employee',
            active INTEGER DEFAULT 1,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS complaints (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            category TEXT NOT NULL,
            message TEXT NOT NULL,
            anonymous INTEGER DEFAULT 0,
            status TEXT DEFAULT 'جديدة',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(user_id) REFERENCES users(id)
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS replies (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            complaint_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            message TEXT NOT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(complaint_id) REFERENCES complaints(id),
            FOREIGN KEY(user_id) REFERENCES users(id)
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS login_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            action TEXT NOT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(user_id) REFERENCES users(id)
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS audit_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            action TEXT NOT NULL,
            details TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS complaint_views (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            complaint_id INTEGER NOT NULL,
            viewer_id INTEGER NOT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(complaint_id) REFERENCES complaints(id),
            FOREIGN KEY(viewer_id) REFERENCES users(id)
        )
    """)

    # تحديث قاعدة البيانات القديمة إن كانت موجودة
    columns = conn.execute(
        "PRAGMA table_info(users)"
    ).fetchall()

    column_names = [column["name"] for column in columns]

    if "full_name" not in column_names:
        conn.execute(
            "ALTER TABLE users ADD COLUMN full_name TEXT DEFAULT ''"
        )

    if "phone" not in column_names:
        conn.execute(
            "ALTER TABLE users ADD COLUMN phone TEXT"
        )

    if "employee_code" not in column_names:
        conn.execute(
            "ALTER TABLE users ADD COLUMN employee_code TEXT"
        )

    # حقول الأرشفة: إخفاء من القوائم مع الاحتفاظ بسجل الشكوى والردود
    complaint_columns = [column["name"] for column in conn.execute(
        "PRAGMA table_info(complaints)"
    ).fetchall()]
    if "archived" not in complaint_columns:
        conn.execute("ALTER TABLE complaints ADD COLUMN archived INTEGER DEFAULT 0")
    if "archived_at" not in complaint_columns:
        conn.execute("ALTER TABLE complaints ADD COLUMN archived_at TEXT")
    if "archived_by" not in complaint_columns:
        conn.execute("ALTER TABLE complaints ADD COLUMN archived_by INTEGER")

    # حساب HR واحد فقط
    hr_exists = conn.execute("""
        SELECT id FROM users WHERE role = 'hr'
    """).fetchone()

    if not hr_exists:
        conn.execute("""
            INSERT INTO users
            (full_name, username, email, password, role)
            VALUES (?, ?, ?, ?, 'hr')
        """, (
            "إدارة الموارد البشرية",
            "hr",
            "hr@wasl.local",
            generate_password_hash("Hr123456!")
        ))

    # حساب مطور واحد فقط
    developer_exists = conn.execute("""
        SELECT id FROM users WHERE role = 'developer'
    """).fetchone()

    if not developer_exists:
        conn.execute("""
            INSERT INTO users
            (full_name, username, email, password, role)
            VALUES (?, ?, ?, ?, 'developer')
        """, (
            "مدير النظام",
            "developer",
            "developer@wasl.local",
            generate_password_hash("Dev123456!")
        ))

    conn.commit()
    conn.close()


if __name__ == "__main__":
    create_database()
    print("WASL database created successfully.")