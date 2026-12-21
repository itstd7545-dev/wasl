from datetime import timedelta

from flask import (
    Flask, render_template, request,
    redirect, url_for, session, flash, send_from_directory
)

from database import create_database, connect
from auth import register_user, login_user, logout_user

from functions import (
    log_action,
    create_complaint,
    get_employee_complaints,
    get_all_complaints,
    get_complaint,
    archive_complaint,
    add_reply,
    change_status,
    record_view,
    get_complaint_views,
    get_users,
    toggle_user,
    get_logs,
    get_login_history
)


app = Flask(__name__)

app.secret_key = "CHANGE-THIS-TO-A-LONG-RANDOM-SECRET-KEY"

# Keep the login active for 30 days, including after closing the browser.
app.config["PERMANENT_SESSION_LIFETIME"] = timedelta(days=30)
app.config["SESSION_REFRESH_EACH_REQUEST"] = True
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
# Enable this only after deploying the site behind HTTPS.
app.config["SESSION_COOKIE_SECURE"] = False

create_database()


@app.route("/manifest.json")
def pwa_manifest():
    return send_from_directory("static", "manifest.json", mimetype="application/manifest+json")


@app.route("/service-worker.js")
def service_worker():
    response = send_from_directory("static", "service-worker.js", mimetype="application/javascript")
    response.headers["Service-Worker-Allowed"] = "/"
    response.headers["Cache-Control"] = "no-cache"
    return response


def current_user():
    return session.get("user")


def role_required(role):
    user = current_user()

    if not user:
        flash("يرجى تسجيل الدخول أولاً.")
        return False

    if user["role"] != role:
        flash("ليس لديك صلاحية الوصول إلى هذه الصفحة.")
        return False

    return True


@app.route("/")
def index():
    user = current_user()

    if not user:
        return redirect(url_for("login"))

    if user["role"] == "employee":
        return redirect(url_for("employee"))

    if user["role"] == "hr":
        return redirect(url_for("hr"))

    if user["role"] == "developer":
        return redirect(url_for("developer"))

    session.clear()
    return redirect(url_for("login"))


# تسجيل الدخول
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        user = login_user(username, password)

        if user:
            session.clear()
            session["user"] = user
            session.permanent = True
            flash("تم تسجيل الدخول بنجاح. سيبقى حسابك مسجلاً لمدة 30 يوماً ما لم تسجل الخروج.")
            return redirect(url_for("index"))

        flash("بيانات الدخول غير صحيحة أو الحساب معطل.")

    return render_template("login.html")


# تسجيل الموظفين فقط
@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":

        full_name = request.form.get("full_name", "").strip()
        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip()
        phone = request.form.get("phone", "").strip()
        employee_code = request.form.get("employee_code", "").strip()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        if not all([
            full_name, username, email,
            phone, employee_code, password
        ]):
            flash("يرجى تعبئة جميع الحقول.")

        elif len(password) < 8:
            flash("كلمة المرور يجب ألا تقل عن 8 أحرف.")

        elif password != confirm_password:
            flash("كلمتا المرور غير متطابقتين.")

        elif len(full_name) > 100 or len(username) > 50:
            flash("الاسم أو اسم المستخدم أطول من الحد المسموح.")

        else:
            success, message = register_user(
                full_name,
                username,
                email,
                phone,
                employee_code,
                password
            )

            flash(message)

            if success:
                return redirect(url_for("login"))

    return render_template("register.html")


# تسجيل الخروج
@app.route("/logout")
def logout():
    user = current_user()

    if user:
        logout_user(user["id"])

    session.clear()
    flash("تم تسجيل الخروج.")
    return redirect(url_for("login"))


# لوحة الموظف
@app.route("/employee")
def employee():
    if not role_required("employee"):
        return redirect(url_for("login"))

    user = current_user()

    complaints = get_employee_complaints(user["id"])

    return render_template(
        "employee.html",
        user=user,
        complaints=complaints
    )


# إرسال شكوى
@app.route("/complaint", methods=["POST"])
def complaint():
    if not role_required("employee"):
        return redirect(url_for("login"))

    title = request.form.get("title", "").strip()
    category = request.form.get("category", "").strip()
    message = request.form.get("message", "").strip()

    anonymous = (
        1 if request.form.get("anonymous") == "on" else 0
    )

    if not title or not category or not message:
        flash("يرجى تعبئة جميع بيانات الشكوى.")

    elif len(title) > 150 or len(message) > 5000:
        flash("عنوان الشكوى أو نصها أطول من الحد المسموح.")

    else:
        user = current_user()

        create_complaint(
            user["id"],
            title,
            category,
            message,
            anonymous
        )

        flash("تم إرسال الشكوى بنجاح.")

    return redirect(url_for("employee"))


# لوحة HR
@app.route("/hr")
def hr():
    if not role_required("hr"):
        return redirect(url_for("login"))

    return render_template(
        "hr.html",
        user=current_user(),
        complaints=get_all_complaints(reveal_anonymous=False),
        selected_complaint=None,
        views=[]
    )


# تفاصيل الشكوى وسجل مشاهداتها
@app.route("/views/<int:complaint_id>")
def views(complaint_id):
    user = current_user()
    if not user or user["role"] not in ("hr", "developer"):
        flash("ليس لديك صلاحية الوصول.")
        return redirect(url_for("login"))
    reveal = user["role"] == "developer"
    item = get_complaint(complaint_id, reveal_anonymous=reveal)
    if item is None:
        flash("الشكوى غير موجودة.")
        return redirect(url_for("developer" if reveal else "hr"))
    record_view(complaint_id, user["id"])
    template = "developer.html" if reveal else "hr.html"
    context = dict(user=user, complaints=get_all_complaints(reveal_anonymous=reveal),
                   selected_complaint=item, views=get_complaint_views(complaint_id))
    if reveal:
        context.update(users=get_users(), logs=get_logs(), history=get_login_history())
    return render_template(template, **context)


@app.route("/reply/<int:complaint_id>", methods=["POST"])
def reply(complaint_id):
    user = current_user()
    if not user or user["role"] not in ("hr", "developer"):
        flash("ليس لديك صلاحية الرد.")
        return redirect(url_for("login"))
    message = request.form.get("message", "").strip()
    if not message or len(message) > 5000:
        flash("اكتب رداً صحيحاً لا يتجاوز 5000 حرف.")
    elif add_reply(complaint_id, user["id"], message):
        flash("تم إرسال الرد.")
    else:
        flash("الشكوى غير موجودة أو مؤرشفة.")
    return redirect(url_for("developer" if user["role"] == "developer" else "hr"))


@app.route("/status/<int:complaint_id>", methods=["POST"])
def status(complaint_id):
    user = current_user()
    if not user or user["role"] not in ("hr", "developer"):
        flash("ليس لديك صلاحية تغيير الحالة.")
        return redirect(url_for("login"))
    if change_status(complaint_id, request.form.get("status", ""), user["id"]):
        flash("تم تحديث حالة الشكوى.")
    else:
        flash("تعذر تحديث حالة الشكوى.")
    return redirect(url_for("developer" if user["role"] == "developer" else "hr"))


@app.route("/archive-complaint/<int:complaint_id>", methods=["POST"])
def archive_complaint_route(complaint_id):
    user = current_user()
    if not user or user["role"] not in ("hr", "developer"):
        flash("ليس لديك صلاحية أرشفة الشكاوى.")
        return redirect(url_for("login"))
    if archive_complaint(complaint_id, user["id"]):
        flash("تمت أرشفة الشكوى مع الاحتفاظ بها في قاعدة البيانات.")
    else:
        flash("لا يمكن أرشفة الشكوى قبل إضافة رد واحد على الأقل.")
    return redirect(url_for("developer" if user["role"] == "developer" else "hr"))


@app.route("/developer")
def developer():
    if not role_required("developer"):
        return redirect(url_for("login"))
    return render_template(
        "developer.html", user=current_user(),
        users=get_users(), logs=get_logs(), history=get_login_history(),
        complaints=get_all_complaints(reveal_anonymous=True),
        selected_complaint=None, views=[]
    )


@app.route("/toggle-user/<int:user_id>", methods=["POST"])
def toggle_user_route(user_id):
    if not role_required("developer"):
        return redirect(url_for("login"))
    if toggle_user(user_id):
        log_action(current_user()["id"], "toggle_user", "تغيير حالة حساب موظف")
        flash("تم تحديث حالة حساب الموظف.")
    else:
        flash("لا يمكن تعديل هذا الحساب أو أن المستخدم غير موجود.")
    return redirect(url_for("developer"))


if __name__ == "__main__":
    app.run(debug=True)