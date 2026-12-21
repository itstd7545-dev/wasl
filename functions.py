from database import connect


def log_action(user_id, action, details=""):
    conn = connect()
    conn.execute("INSERT INTO audit_logs (user_id, action, details) VALUES (?, ?, ?)",
                 (user_id, action, details))
    conn.commit()
    conn.close()


def create_complaint(user_id, title, category, message, anonymous):
    conn = connect()
    conn.execute("""INSERT INTO complaints
        (user_id, title, category, message, anonymous)
        VALUES (?, ?, ?, ?, ?)""", (user_id, title, category, message, anonymous))
    conn.commit()
    conn.close()
    log_action(None, "create_complaint", "تم إرسال شكوى جديدة")


def _attach_replies(conn, item):
    item["replies"] = [dict(r) for r in conn.execute("""
        SELECT replies.*, users.full_name, users.role
        FROM replies JOIN users ON users.id = replies.user_id
        WHERE complaint_id = ? ORDER BY replies.id ASC
    """, (item["id"],)).fetchall()]
    return item


def get_employee_complaints(user_id):
    conn = connect()
    rows = conn.execute("""SELECT * FROM complaints
        WHERE user_id = ? AND COALESCE(archived, 0) = 0 ORDER BY id DESC""",
        (user_id,)).fetchall()
    result = [_attach_replies(conn, dict(row)) for row in rows]
    conn.close()
    return result


def get_all_complaints(reveal_anonymous=False, include_archived=False):
    conn = connect()
    where = "" if include_archived else "WHERE COALESCE(c.archived, 0) = 0"
    rows = conn.execute(f"""
        SELECT c.*,
        CASE WHEN c.anonymous = 1 AND ? = 0 THEN 'موظف مجهول'
             ELSE u.full_name END AS sender,
        u.full_name AS actual_sender, u.username AS sender_username,
        u.phone AS sender_phone, u.employee_code AS sender_code,
        (SELECT COUNT(*) FROM replies r WHERE r.complaint_id = c.id) AS replies_count
        FROM complaints c JOIN users u ON u.id = c.user_id
        {where} ORDER BY c.id DESC
    """, (1 if reveal_anonymous else 0,)).fetchall()
    result = [_attach_replies(conn, dict(row)) for row in rows]
    conn.close()
    return result


def get_complaint(complaint_id, reveal_anonymous=False):
    conn = connect()
    row = conn.execute("""
        SELECT c.*,
        CASE WHEN c.anonymous = 1 AND ? = 0 THEN 'موظف مجهول'
             ELSE u.full_name END AS sender,
        u.full_name AS actual_sender, u.username AS sender_username,
        u.phone AS sender_phone, u.employee_code AS sender_code
        FROM complaints c JOIN users u ON u.id = c.user_id WHERE c.id = ?
    """, (1 if reveal_anonymous else 0, complaint_id)).fetchone()
    item = _attach_replies(conn, dict(row)) if row else None
    conn.close()
    return item


def add_reply(complaint_id, user_id, message):
    conn = connect()
    exists = conn.execute("SELECT id FROM complaints WHERE id=? AND COALESCE(archived,0)=0",
                          (complaint_id,)).fetchone()
    if not exists:
        conn.close()
        return False
    conn.execute("INSERT INTO replies (complaint_id, user_id, message) VALUES (?, ?, ?)",
                 (complaint_id, user_id, message))
    conn.commit()
    conn.close()
    log_action(user_id, "reply", f"إضافة رد على الشكوى رقم {complaint_id}")
    return True


def change_status(complaint_id, status, user_id):
    if status not in ["جديدة", "قيد المراجعة", "تم الحل", "مرفوضة"]:
        return False
    conn = connect()
    cur = conn.execute("""UPDATE complaints SET status=?
        WHERE id=? AND COALESCE(archived,0)=0""", (status, complaint_id))
    conn.commit()
    changed = cur.rowcount > 0
    conn.close()
    if changed:
        log_action(user_id, "change_status", f"تغيير حالة الشكوى رقم {complaint_id} إلى {status}")
    return changed


def archive_complaint(complaint_id, user_id):
    conn = connect()
    row = conn.execute("""SELECT
        (SELECT COUNT(*) FROM replies WHERE complaint_id=c.id) AS reply_count
        FROM complaints c WHERE c.id=? AND COALESCE(c.archived,0)=0""",
        (complaint_id,)).fetchone()
    if not row or row["reply_count"] < 1:
        conn.close()
        return False
    conn.execute("""UPDATE complaints SET archived=1, archived_at=CURRENT_TIMESTAMP,
        archived_by=? WHERE id=?""", (user_id, complaint_id))
    conn.commit()
    conn.close()
    log_action(user_id, "archive_complaint", f"أرشفة الشكوى رقم {complaint_id}")
    return True


def record_view(complaint_id, viewer_id):
    conn = connect()
    conn.execute("INSERT INTO complaint_views (complaint_id, viewer_id) VALUES (?, ?)",
                 (complaint_id, viewer_id))
    conn.commit()
    conn.close()


def get_complaint_views(complaint_id):
    conn = connect()
    rows = conn.execute("""SELECT complaint_views.created_at, users.full_name
        FROM complaint_views JOIN users ON users.id=complaint_views.viewer_id
        WHERE complaint_id=? ORDER BY complaint_views.id DESC""", (complaint_id,)).fetchall()
    conn.close()
    return [dict(row) for row in rows]


def get_users():
    conn = connect()
    rows = conn.execute("""SELECT id, full_name, username, email, phone,
        employee_code, role, active, created_at FROM users
        WHERE role='employee' ORDER BY id DESC""").fetchall()
    conn.close()
    return [dict(row) for row in rows]


def toggle_user(user_id):
    conn = connect()
    row = conn.execute("SELECT active, role FROM users WHERE id=?", (user_id,)).fetchone()
    if not row or row["role"] != "employee":
        conn.close()
        return False
    conn.execute("UPDATE users SET active=? WHERE id=? AND role='employee'",
                 (0 if row["active"] else 1, user_id))
    conn.commit()
    conn.close()
    return True


def get_logs():
    conn = connect()
    rows = conn.execute("""SELECT audit_logs.*, users.username
        FROM audit_logs LEFT JOIN users ON users.id=audit_logs.user_id
        ORDER BY audit_logs.id DESC LIMIT 150""").fetchall()
    conn.close()
    return [dict(row) for row in rows]


def get_login_history():
    conn = connect()
    rows = conn.execute("""SELECT login_history.*, users.username, users.full_name
        FROM login_history JOIN users ON users.id=login_history.user_id
        ORDER BY login_history.id DESC LIMIT 150""").fetchall()
    conn.close()
    return [dict(row) for row in rows]
