from database import connect
from werkzeug.security import generate_password_hash, check_password_hash


def register_user(full_name, username, email, phone,
                  employee_code, password):

    conn = connect()

    try:
        conn.execute("""
            INSERT INTO users
            (full_name, username, email, phone,
             employee_code, password, role)
            VALUES (?, ?, ?, ?, ?, ?, 'employee')
        """, (
            full_name,
            username,
            email,
            phone,
            employee_code,
            generate_password_hash(password)
        ))

        conn.commit()
        return True, "تم إنشاء حساب الموظف بنجاح."

    except Exception:
        return False, "هناك بيانات مستخدمة مسبقاً، تحقق من اسم المستخدم أو البريد أو الهاتف أو الرمز الوظيفي."

    finally:
        conn.close()


def login_user(username, password):
    conn = connect()

    user = conn.execute("""
        SELECT * FROM users
        WHERE username = ?
    """, (username,)).fetchone()

    if user is None:
        conn.close()
        return None

    if user["active"] != 1:
        conn.close()
        return None

    if not check_password_hash(user["password"], password):
        conn.close()
        return None

    user_data = dict(user)

    conn.execute("""
        INSERT INTO login_history (user_id, action)
        VALUES (?, 'تسجيل دخول')
    """, (user["id"],))

    conn.execute("""
        INSERT INTO audit_logs (user_id, action, details)
        VALUES (?, 'login', 'تسجيل دخول إلى النظام')
    """, (user["id"],))

    conn.commit()
    conn.close()

    return user_data


def logout_user(user_id):
    conn = connect()

    conn.execute("""
        INSERT INTO login_history (user_id, action)
        VALUES (?, 'تسجيل خروج')
    """, (user_id,))

    conn.execute("""
        INSERT INTO audit_logs (user_id, action, details)
        VALUES (?, 'logout', 'تسجيل خروج من النظام')
    """, (user_id,))

    conn.commit()
    conn.close()