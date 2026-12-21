$(function () {
    const main = document.querySelector("main");
    if (!main) return;

    const roleTitle = document.title.includes("HR") ? "الموارد البشرية" :
        document.title.includes("المطوّر") ? "المطوّر" : "الموظف";
    const userKey = "wasl-settings-" + (document.querySelector(".nav-actions span")?.textContent.trim() || roleTitle);

    // شريط تنقل جانبي يُبنى من عناوين أقسام الصفحة
    const shell = document.createElement("div");
    shell.className = "wasl-shell";
    const sidebar = document.createElement("aside");
    sidebar.className = "wasl-sidebar";
    sidebar.innerHTML = `<div class="side-brand">WASL <small>${roleTitle}</small>
        <button type="button" class="sidebar-toggle" aria-label="طي القائمة">☰</button></div>
        <div class="side-links"></div>
        <div class="side-bottom">
          <button type="button" class="side-action" id="openSettings">⚙ الإعدادات</button>
          <a class="side-action" href="/logout">↪ تسجيل الخروج</a>
        </div>`;
    main.parentNode.insertBefore(shell, main);
    shell.appendChild(sidebar);
    shell.appendChild(main);
    main.classList.add("wasl-main");

    const links = sidebar.querySelector(".side-links");
    const headings = [...main.querySelectorAll("[data-nav]")];
    headings.forEach((h, i) => {
        if (!h.id) h.id = "wasl-section-" + i;
        const a = document.createElement("a");
        a.href = "#" + h.id;
        a.className = "side-link";
        a.textContent = h.dataset.nav || h.querySelector("h2,h4,h5")?.textContent.trim() || h.textContent.trim();
        links.appendChild(a);
    });

    sidebar.querySelector(".sidebar-toggle").addEventListener("click", () => {
        sidebar.classList.toggle("collapsed");
    });

    // إعدادات خاصة بالمستخدم على هذا المتصفح
    function getSettings() {
        try { return JSON.parse(localStorage.getItem(userKey)) || {}; }
        catch (_) { return {}; }
    }
    function applySettings() {
        const s = getSettings();
        document.documentElement.dataset.theme = s.theme || "light";
        document.documentElement.lang = s.language || "ar";
        document.documentElement.dir = s.language === "en" ? "ltr" : "rtl";
    }
    applySettings();

    const modal = document.createElement("div");
    modal.className = "wasl-settings-backdrop";
    modal.innerHTML = `<section class="wasl-settings">
      <button type="button" class="settings-close" aria-label="إغلاق">×</button>
      <h3>إعدادات WASL</h3>
      <label>نمط الواجهة<select id="waslTheme" class="form-select">
        <option value="light">فاتح</option><option value="dark">داكن</option></select></label>
      <label>لغة الواجهة<select id="waslLanguage" class="form-select">
        <option value="ar">العربية</option><option value="en">English (اتجاه الواجهة)</option></select></label>
      <label class="sound-row"><input type="checkbox" id="waslSound"> تفعيل صوت الإشعارات</label>
      <p class="muted small">تُحفظ التفضيلات على هذا الجهاز والمتصفح.</p>
      <button type="button" class="btn btn-wasl" id="saveWaslSettings">حفظ الإعدادات</button>
    </section>`;
    document.body.appendChild(modal);
    function showSettings() {
        const s = getSettings();
        modal.querySelector("#waslTheme").value = s.theme || "light";
        modal.querySelector("#waslLanguage").value = s.language || "ar";
        modal.querySelector("#waslSound").checked = !!s.sound;
        modal.classList.add("visible");
    }
    sidebar.querySelector("#openSettings").addEventListener("click", showSettings);
    modal.querySelector(".settings-close").addEventListener("click", () => modal.classList.remove("visible"));
    modal.addEventListener("click", e => { if (e.target === modal) modal.classList.remove("visible"); });
    modal.querySelector("#saveWaslSettings").addEventListener("click", () => {
        localStorage.setItem(userKey, JSON.stringify({
            theme: modal.querySelector("#waslTheme").value,
            language: modal.querySelector("#waslLanguage").value,
            sound: modal.querySelector("#waslSound").checked
        }));
        applySettings();
        modal.classList.remove("visible");
    });

    let lastSnapshot = "";
    function snapshot() { return main.innerHTML; }
    lastSnapshot = snapshot();

    async function refreshContent() {
        if (document.hidden || main.querySelector(":focus")) return;
        try {
            const response = await fetch(location.href, { headers: { "X-WASL-Live": "1" }, cache: "no-store" });
            if (!response.ok) return;
            const html = await response.text();
            const doc = new DOMParser().parseFromString(html, "text/html");
            const fresh = doc.querySelector("main");
            if (!fresh) return;
            const incoming = fresh.innerHTML;
            if (incoming !== lastSnapshot) {
                const oldCount = main.querySelectorAll(".complaint-card, .panel").length;
                main.innerHTML = incoming;
                lastSnapshot = incoming;
                rebuildNavigation();
                const newCount = main.querySelectorAll(".complaint-card, .panel").length;
                if (newCount > oldCount && getSettings().sound) {
                    try {
                        const audio = new Audio("data:audio/wav;base64,UklGRiQAAABXQVZFZm10IBAAAAABAAEAQB8AAEAfAAABAAgAZGF0YQAAAAA=");
                        audio.play().catch(() => {});
                    } catch (_) {}
                }
            }
        } catch (_) { /* انقطاع الشبكة لا يوقف الواجهة */ }
    }
    function rebuildNavigation() {
        links.innerHTML = "";
        [...main.querySelectorAll("[data-nav]")].forEach((h, i) => {
            if (!h.id) h.id = "wasl-section-" + i;
            const a = document.createElement("a");
            a.href = "#" + h.id;
            a.className = "side-link";
            a.textContent = h.dataset.nav || h.querySelector("h2,h4,h5")?.textContent.trim() || h.textContent.trim();
            links.appendChild(a);
        });
    }

    // إرسال النماذج دون إعادة تحميل المتصفح
    document.addEventListener("submit", async function (event) {
        const form = event.target;
        if (!(form instanceof HTMLFormElement) || !main.contains(form)) return;
        if (form.classList.contains("confirm-action") &&
            !confirm("هل أنت متأكد من تنفيذ هذا الإجراء؟")) {
            event.preventDefault(); return;
        }
        event.preventDefault();
        const button = form.querySelector('[type="submit"]');
        if (button) button.disabled = true;
        try {
            const response = await fetch(form.action || location.href, {
                method: (form.method || "POST").toUpperCase(),
                body: new FormData(form),
                headers: { "X-WASL-AJAX": "1" },
                redirect: "follow"
            });
            const html = await response.text();
            const doc = new DOMParser().parseFromString(html, "text/html");
            const fresh = doc.querySelector("main");
            if (fresh) {
                main.innerHTML = fresh.innerHTML;
                lastSnapshot = main.innerHTML;
                rebuildNavigation();
            } else {
                await refreshContent();
            }
        } catch (_) {
            alert("تعذر الاتصال بالخادم. تحقق من اتصالك ثم حاول مجدداً.");
        } finally {
            if (button) button.disabled = false;
        }
    });

    // تحديث الشكاوى والردود والسجلات لجميع الأدوار دون Refresh
    setInterval(refreshContent, 2500);
    document.addEventListener("visibilitychange", () => { if (!document.hidden) refreshContent(); });

    // تأكيدات عامة
    document.addEventListener("click", e => {
        const a = e.target.closest(".side-link");
        if (a) {
            document.querySelectorAll(".side-link").forEach(x => x.classList.remove("active"));
            a.classList.add("active");
        }
    });
});
