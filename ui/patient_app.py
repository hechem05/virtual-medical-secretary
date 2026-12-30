"""Patient app — Centre Médical Les Oliviers (fictional). Run: streamlit run ui/patient_app.py --server.port 8501"""
from __future__ import annotations

import sys
from datetime import date, datetime, timedelta
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import ApiError, api, banner, pill, rtl, setup  # noqa: E402

setup("Les Oliviers — Patient")

# ------------------------------------------------------------------ interface texts (EN / FR / AR)
L = {
    "banner": {"en": "<b>Prototype</b> — fictional clinic, not for medical use. <b>Emergency: call SAMU 190.</b>",
               "fr": "<b>Prototype</b> — centre fictif, ne pas utiliser pour des soins. <b>Urgence : appelez le SAMU 190.</b>",
               "ar": "<b>نموذج تجريبي</b> — مركز خيالي، موش للاستعمال الطبي. <b>في حالة استعجالية: عيّط للسامو 190.</b>"},
    "title": {"en": "Centre Médical Les Oliviers", "fr": "Centre Médical Les Oliviers", "ar": "المركز الطبي الزياتين"},
    "subtitle": {"en": "Your virtual secretary — 24/7", "fr": "Votre secrétaire virtuelle — 24h/24",
                 "ar": "السكريتيرة الافتراضية متاعك — 24/24"},
    "login": {"en": "Log in", "fr": "Connexion", "ar": "الدخول"},
    "register": {"en": "Create an account", "fr": "Créer un compte", "ar": "حساب جديد"},
    "forgot": {"en": "Forgot password", "fr": "Mot de passe oublié", "ar": "نسيت كلمة السر"},
    "visitor": {"en": "Ask a question (no account)", "fr": "Poser une question (sans compte)",
                "ar": "اسأل سؤال (بلا حساب)"},
    "phone": {"en": "Mobile number", "fr": "Numéro de mobile", "ar": "رقم البورتابل"},
    "password": {"en": "Password", "fr": "Mot de passe", "ar": "كلمة السر"},
    "pw_rule": {"en": "At least 8 characters, with a letter and a digit.",
                "fr": "Au moins 8 caractères, avec une lettre et un chiffre.",
                "ar": "على الأقل 8 حروف، فيهم حرف ورقم."},
    "first": {"en": "First name", "fr": "Prénom", "ar": "الاسم"},
    "last": {"en": "Last name", "fr": "Nom", "ar": "اللقب"},
    "sex": {"en": "Sex", "fr": "Sexe", "ar": "الجنس"},
    "dob": {"en": "Date of birth", "fr": "Date de naissance", "ar": "تاريخ الولادة"},
    "insurance": {"en": "Health insurance", "fr": "Assurance maladie", "ar": "التأمين على المرض"},
    "cnam": {"en": "CNAM number (optional)", "fr": "N° CNAM (facultatif)", "ar": "رقم الكنام (اختياري)"},
    "email": {"en": "Email (optional)", "fr": "E-mail (facultatif)", "ar": "الإيميل (اختياري)"},
    "chat_lang": {"en": "Preferred language for SMS", "fr": "Langue préférée pour les SMS", "ar": "اللغة المفضلة للـSMS"},
    "consent": {"en": "I agree that the clinic stores my data to manage my appointments (fictional prototype).",
                "fr": "J'accepte que le centre conserve mes données pour gérer mes rendez-vous (prototype fictif).",
                "ar": "نقبل المركز يحفظ المعطيات متاعي باش يتصرف في المواعيد (نموذج خيالي)."},
    "code_sent": {"en": "We sent a 6-digit code by SMS.", "fr": "Nous avons envoyé un code à 6 chiffres par SMS.",
                  "ar": "بعثنالك كود فيه 6 أرقام بالـSMS."},
    "code": {"en": "Code", "fr": "Code", "ar": "الكود"},
    "confirm": {"en": "Confirm", "fr": "Confirmer", "ar": "أكّد"},
    "resend": {"en": "Send a new code", "fr": "Renvoyer un code", "ar": "ابعث كود جديد"},
    "new_pw": {"en": "New password", "fr": "Nouveau mot de passe", "ar": "كلمة سر جديدة"},
    "send_code": {"en": "Send me a code", "fr": "M'envoyer un code", "ar": "ابعثلي كود"},
    "demo_sms": {"en": "📱 Demo SMS inbox (prototype — no real SMS is sent)",
                 "fr": "📱 Boîte SMS de démonstration (prototype — aucun vrai SMS)",
                 "ar": "📱 صندوق SMS تجريبي (نموذج — ما يتبعث حتى SMS حقيقي)"},
    "nav_chat": {"en": "💬 Assistant", "fr": "💬 Assistant", "ar": "💬 المساعد"},
    "nav_appts": {"en": "📅 My appointments", "fr": "📅 Mes rendez-vous", "ar": "📅 المواعيد متاعي"},
    "nav_book": {"en": "➕ Book", "fr": "➕ Réserver", "ar": "➕ احجز"},
    "nav_msgs": {"en": "✉️ Messages", "fr": "✉️ Messages", "ar": "✉️ الرسائل"},
    "nav_family": {"en": "👨‍👩‍👧 Family", "fr": "👨‍👩‍👧 Famille", "ar": "👨‍👩‍👧 العائلة"},
    "nav_profile": {"en": "👤 Profile", "fr": "👤 Profil", "ar": "👤 الحساب"},
    "nav_sms": {"en": "📱 SMS (demo)", "fr": "📱 SMS (démo)", "ar": "📱 SMS (تجربة)"},
    "logout": {"en": "Log out", "fr": "Se déconnecter", "ar": "اخرج"},
    "chat_hint": {"en": "Write in English, French, Tunisian Arabic or Arabizi…",
                  "fr": "Écrivez en français, anglais, tunisien ou arabizi…",
                  "ar": "اكتب بالتونسي، بالفرنسي، بالإنجليزي ولا بالعربيزي…"},
    "chat_intro": {"en": "Ask me about hours, doctors, prices… or say: “appointment with a GP tomorrow morning”.",
                   "fr": "Demandez-moi les horaires, les médecins, les tarifs… ou écrivez : « rendez-vous avec un généraliste demain matin ».",
                   "ar": "اسألني على الأوقات، الأطباء، الأسوام… ولا اكتب: «نحب موعد مع طبيب عام غدوة الصباح»."},
    "new_chat": {"en": "New conversation", "fr": "Nouvelle conversation", "ar": "محادثة جديدة"},
    "upcoming": {"en": "Upcoming", "fr": "À venir", "ar": "الجايين"},
    "history": {"en": "History", "fr": "Historique", "ar": "اللي فاتو"},
    "none": {"en": "Nothing here yet.", "fr": "Rien pour l'instant.", "ar": "ما فما شي."},
    "cancel_appt": {"en": "Cancel", "fr": "Annuler", "ar": "بطّل"},
    "sure_cancel": {"en": "Yes, cancel this appointment", "fr": "Oui, annuler ce rendez-vous", "ar": "إيه، بطّل الموعد"},
    "for": {"en": "For", "fr": "Pour", "ar": "لـ"},
    "fee": {"en": "Fee", "fr": "Tarif", "ar": "السوم"},
    "specialty": {"en": "Specialty", "fr": "Spécialité", "ar": "الاختصاص"},
    "doctor": {"en": "Doctor", "fr": "Médecin", "ar": "الطبيب"},
    "any": {"en": "Any available", "fr": "Peu importe", "ar": "أي واحد"},
    "who": {"en": "Patient", "fr": "Patient", "ar": "المريض"},
    "from": {"en": "From", "fr": "À partir du", "ar": "من نهار"},
    "period": {"en": "Time of day", "fr": "Moment", "ar": "الوقت"},
    "morning": {"en": "Morning", "fr": "Matin", "ar": "الصباح"},
    "afternoon": {"en": "Afternoon", "fr": "Après-midi", "ar": "العشية"},
    "search": {"en": "Find times", "fr": "Voir les créneaux", "ar": "لوّج على وقت"},
    "book_this": {"en": "Book", "fr": "Réserver", "ar": "احجز"},
    "reason": {"en": "Reason for visit (optional, not medical advice)", "fr": "Motif (facultatif)",
               "ar": "سبب الزيارة (اختياري)"},
    "booked": {"en": "Booked! Reference", "fr": "Réservé ! Référence", "ar": "تحجز! المرجع"},
    "new_msg": {"en": "Write to reception", "fr": "Écrire à l'accueil", "ar": "اكتب للاستقبال"},
    "send": {"en": "Send", "fr": "Envoyer", "ar": "ابعث"},
    "msg_note": {"en": "For administrative questions. Medical questions are forwarded to a doctor. Not for emergencies (call 190).",
                 "fr": "Pour les questions administratives. Les questions médicales sont transmises à un médecin. Pas pour les urgences (appelez le 190).",
                 "ar": "للأسئلة الإدارية. الأسئلة الطبية تتبعث لطبيب. موش للحالات المستعجلة (عيّط 190)."},
    "add_child": {"en": "Add a family member", "fr": "Ajouter un membre de la famille", "ar": "زيد فرد من العائلة"},
    "relation": {"en": "Relation", "fr": "Lien", "ar": "القرابة"},
    "child": {"en": "Child", "fr": "Enfant", "ar": "صغير"},
    "other": {"en": "Other dependant", "fr": "Autre personne à charge", "ar": "شخص آخر"},
    "save": {"en": "Save", "fr": "Enregistrer", "ar": "سجّل"},
    "change_pw": {"en": "Change password", "fr": "Changer le mot de passe", "ar": "بدّل كلمة السر"},
    "old_pw": {"en": "Current password", "fr": "Mot de passe actuel", "ar": "كلمة السر الحالية"},
    "saved": {"en": "Saved.", "fr": "Enregistré.", "ar": "تسجّل."},
    "unread": {"en": "new", "fr": "nouveau(x)", "ar": "جديد"},
    "team": {"en": "Clinic team", "fr": "Équipe du centre", "ar": "فريق المركز"},
    "you": {"en": "You", "fr": "Vous", "ar": "إنت"},
    "status": {"booked": {"en": "Booked", "fr": "Réservé", "ar": "محجوز"},
               "checked_in": {"en": "At the clinic", "fr": "Arrivé", "ar": "وصل"},
               "completed": {"en": "Done", "fr": "Effectué", "ar": "تعدّى"},
               "no_show": {"en": "Missed", "fr": "Absent", "ar": "ما جاش"},
               "cancelled": {"en": "Cancelled", "fr": "Annulé", "ar": "تبطّل"}},
}
INS = {"cnam": "CNAM", "mutuelle": "Mutuelle / assurance privée", "none": "—"}


def T(key: str, sub: str | None = None) -> str:
    v = L[key]
    if sub is not None:
        v = v[sub]
    return v.get(st.session_state.ui_lang, v["fr"])


ss = st.session_state
ss.setdefault("ui_lang", "fr")
ss.setdefault("token", None)
ss.setdefault("user", None)
ss.setdefault("conv_id", None)
ss.setdefault("chat", [])
ss.setdefault("fresh_chat", False)
ss.setdefault("pending_phone", None)

# ------------------------------------------------------------------ header
top_l, top_r = st.columns([4, 1])
with top_r:
    choice = st.selectbox("🌐", ["Français", "English", "العربية"], label_visibility="collapsed",
                          index={"fr": 0, "en": 1, "ar": 2}[ss.ui_lang])
    ss.ui_lang = {"Français": "fr", "English": "en", "العربية": "ar"}[choice]
rtl(ss.ui_lang == "ar")
with top_l:
    st.markdown(f"### 🫒 {T('title')}")
    st.caption(T("subtitle"))
banner(T("banner"))


def call(method, path, **kw):
    try:
        return api(method, path, token=ss.token, **kw)
    except ApiError as e:
        if e.status == 401 and ss.token:
            ss.token, ss.user = None, None
            st.warning("Session expired — please log in again.")
            st.rerun()
        raise


def show_error(e: ApiError) -> None:
    st.error(str(e))


# ------------------------------------------------------------------ chat (shared by visitor and patient)
def chat_panel(logged_in: bool) -> None:
    c1, c2 = st.columns([5, 1])
    c1.caption(T("chat_intro"))
    if c2.button(T("new_chat"), use_container_width=True):
        ss.chat, ss.conv_id, ss.fresh_chat = [], None, True
        st.rerun()
    if logged_in and not ss.chat and not ss.fresh_chat:  # after "New conversation", don't bring the old one back
        try:
            h = call("GET", "/chat/history")
            ss.conv_id = h["conversation_id"]
            ss.chat = [{"role": "user" if m["sender"] == "patient" else "assistant", "text": m["text"]}
                       for m in h["messages"]]
        except ApiError:
            pass
    box = st.container(height=480)
    with box:
        for m in ss.chat:
            with st.chat_message(m["role"], avatar="🧑" if m["role"] == "user" else "🫒"):
                if m.get("emergency"):
                    st.markdown(f'<div class="emergency-box">{m["text"].replace(chr(10), "<br>")}</div>',
                                unsafe_allow_html=True)
                else:
                    st.markdown(m["text"].replace("\n", "  \n"))
    suggestions = ss.chat[-1].get("suggestions", []) if ss.chat else []
    clicked = None
    if suggestions:
        cols = st.columns(min(len(suggestions), 6))
        for i, s in enumerate(suggestions[:6]):
            label = {"yes": {"en": "Yes", "fr": "Oui", "ar": "إيه"}, "no": {"en": "No", "fr": "Non", "ar": "لا"}}.get(
                s, {}).get(ss.ui_lang, s)
            if cols[i].button(label, key=f"sug{len(ss.chat)}_{i}", use_container_width=True):
                clicked = label if s not in ("yes", "no") else {"yes": "oui" if ss.ui_lang == "fr" else
                                                                 "yes" if ss.ui_lang == "en" else "إيه",
                                                                 "no": "non" if ss.ui_lang == "fr" else
                                                                 "no" if ss.ui_lang == "en" else "لا"}[s]
    text = st.chat_input(T("chat_hint")) or clicked
    if text:
        ss.chat.append({"role": "user", "text": text})
        try:
            with st.chat_message("user"):
                st.markdown(text)
            with st.spinner({"en": "Reading your message…", "fr": "Je lis votre message…",
                             "ar": "قاعدة نقرا في رسالتك…"}.get(ss.ui_lang, "…")):
                # the local language model answers in 1–2 s (≈ 1 min for its very first load)
                r = call("POST", "/chat", json={"text": text, "conversation_id": ss.conv_id,
                                                "new_conversation": ss.fresh_chat,
                                                "lang": ss.ui_lang if not ss.chat[:-1] else None}, timeout=120)
            ss.conv_id, ss.fresh_chat = r["conversation_id"], False
            ss.chat.append({"role": "assistant", "text": r["text"], "emergency": r["action"] == "emergency",
                            "suggestions": r.get("suggestions", [])})
        except ApiError as e:
            ss.chat.append({"role": "assistant", "text": f"⚠️ {e}"})
        st.rerun()


def sms_inbox(phone: str | None) -> None:
    st.caption(T("demo_sms"))
    if not phone:
        return
    try:
        for m in api("GET", "/auth/demo-sms", params={"phone": phone}):
            st.markdown(f'<div class="card"><span class="muted">{m["at"].replace("T", " ")[:16]} · {m["kind"]}</span>'
                        f'<br>{m["text"]}</div>', unsafe_allow_html=True)
    except ApiError as e:
        show_error(e)


# ------------------------------------------------------------------ logged-out screens
def logged_out() -> None:
    tabs = st.tabs([T("login"), T("register"), T("forgot"), T("visitor")])
    with tabs[0]:
        with st.form("login"):
            phone = st.text_input(T("phone"), placeholder="22 123 456")
            pw = st.text_input(T("password"), type="password")
            ok = st.form_submit_button(T("login"), type="primary")
        if ok:
            try:
                r = api("POST", "/auth/login", json={"login": phone, "password": pw})
                if r["user"]["role"] != "patient":
                    st.error("Staff accounts use the staff app (port 8502).")
                else:
                    ss.token, ss.user = r["token"], r["user"]
                    ss.ui_lang = r["user"]["preferred_lang"] if r["user"]["preferred_lang"] in ("en", "fr", "ar") \
                        else ("ar" if r["user"]["preferred_lang"] == "arabizi" else ss.ui_lang)
                    ss.chat, ss.conv_id, ss.fresh_chat = [], None, False
                    st.rerun()
            except ApiError as e:
                if isinstance(e.detail, dict) and e.detail.get("code") == "verify_phone":
                    ss.pending_phone = phone
                show_error(e)
        st.caption("Demo: 22 123 456 / Patient2027!")
    with tabs[1]:
        if ss.pending_phone:
            verify_step()
        else:
            with st.form("register"):
                a, b = st.columns(2)
                first, last = a.text_input(T("first")), b.text_input(T("last"))
                phone = a.text_input(T("phone"), placeholder="22 123 456")
                pw = b.text_input(T("password"), type="password", help=T("pw_rule"))
                sex = a.radio(T("sex"), ["F", "M"], horizontal=True)
                dob = b.date_input(T("dob"), value=date(1990, 1, 1), min_value=date(1900, 1, 1),
                                   max_value=date.today())
                ins = a.selectbox(T("insurance"), list(INS), format_func=INS.get)
                cnam = b.text_input(T("cnam"))
                email = a.text_input(T("email"))
                lang = b.selectbox(T("chat_lang"), ["fr", "ar", "arabizi", "en"],
                                   format_func={"fr": "Français", "ar": "العربية (تونسي)", "arabizi": "Tounsi (arabizi)",
                                                "en": "English"}.get)
                consent = st.checkbox(T("consent"))
                ok = st.form_submit_button(T("register"), type="primary")
            if ok:
                try:
                    api("POST", "/auth/register", json={"phone": phone, "password": pw, "first_name": first,
                                                        "last_name": last, "sex": sex, "date_of_birth": dob.isoformat(),
                                                        "insurance": ins, "cnam_number": cnam or None,
                                                        "email": email or None, "preferred_lang": lang,
                                                        "consent": consent})
                    ss.pending_phone = phone
                    st.rerun()
                except ApiError as e:
                    show_error(e)
    with tabs[2]:
        with st.form("forgot"):
            phone = st.text_input(T("phone"), key="fp_phone")
            ok = st.form_submit_button(T("send_code"))
        if ok:
            try:
                api("POST", "/auth/forgot", json={"phone": phone})
                ss.reset_phone = phone
                st.success(T("code_sent"))
            except ApiError as e:
                show_error(e)
        if ss.get("reset_phone"):
            with st.form("reset"):
                code = st.text_input(T("code"), max_chars=6)
                pw = st.text_input(T("new_pw"), type="password", help=T("pw_rule"))
                ok2 = st.form_submit_button(T("confirm"), type="primary")
            if ok2:
                try:
                    api("POST", "/auth/reset", json={"phone": ss.reset_phone, "code": code, "new_password": pw})
                    st.success(T("saved"))
                    ss.reset_phone = None
                except ApiError as e:
                    show_error(e)
            with st.expander(T("demo_sms")):
                sms_inbox(ss.reset_phone)
    with tabs[3]:
        chat_panel(logged_in=False)


def verify_step() -> None:
    st.info(f"{T('code_sent')} ({ss.pending_phone})")
    with st.form("verify"):
        code = st.text_input(T("code"), max_chars=6)
        ok = st.form_submit_button(T("confirm"), type="primary")
    if ok:
        try:
            r = api("POST", "/auth/verify", json={"phone": ss.pending_phone, "code": code})
            ss.token, ss.user, ss.pending_phone = r["token"], r["user"], None
            st.rerun()
        except ApiError as e:
            show_error(e)
    if st.button(T("resend")):
        api("POST", "/auth/resend", json={"phone": ss.pending_phone})
    with st.expander(T("demo_sms"), expanded=True):
        sms_inbox(ss.pending_phone)


# ------------------------------------------------------------------ logged-in screens
def appt_card(a: dict, people_names: dict, cancellable: bool) -> None:
    names = a["service_names"]
    svc = names.get(ss.ui_lang, names["fr"])
    status = T("status", a["status"])
    start = datetime.fromisoformat(a["start"])
    st.markdown(
        f'<div class="card"><h4>{start:%d/%m/%Y · %H:%M} — {svc}</h4>'
        f'{a["provider_name"]} · {T("for")}: {a["patient_name"]} · {T("fee")}: {a["fee"]} TND '
        f'&nbsp;{pill(status, a["status"])}<br><span class="muted">{a["ref"]}</span></div>', unsafe_allow_html=True)
    if cancellable and a["status"] == "booked":
        late = start - datetime.fromisoformat(ss.now) < timedelta(hours=2)
        with st.popover(T("cancel_appt"), disabled=late):
            if st.button(T("sure_cancel"), key=f"c_{a['ref']}", type="primary"):
                try:
                    call("POST", f"/me/appointments/{a['ref']}/cancel")
                    st.toast("✅")
                    st.rerun()
                except ApiError as e:
                    show_error(e)


def page_appointments() -> None:
    data = call("GET", "/me/appointments")
    st.subheader(T("upcoming"))
    if not data["upcoming"]:
        st.caption(T("none"))
    for a in data["upcoming"]:
        appt_card(a, {}, cancellable=True)
    with st.expander(T("history")):
        for a in data["history"][:30]:
            appt_card(a, {}, cancellable=False)


def page_book(people: list[dict], clinic: dict) -> None:
    lang = ss.ui_lang
    specs = {k: v.get(lang, v["fr"]) for k, v in clinic["specialties"].items()}
    a, b, c = st.columns(3)
    sp = a.selectbox(T("specialty"), list(specs), format_func=specs.get)
    docs = [p for p in clinic["providers"] if p["specialty"] == sp]
    doc = b.selectbox(T("doctor"), [None] + [d["key"] for d in docs],
                      format_func=lambda k: T("any") if k is None else next(d["name"] for d in docs if d["key"] == k))
    who = c.selectbox(T("who"), [p["id"] for p in people],
                      format_func=lambda i: next(f'{p["first_name"]} {p["last_name"]}' for p in people if p["id"] == i))
    d1, d2 = st.columns(2)
    today = datetime.fromisoformat(ss.now).date()
    day_from = d1.date_input(T("from"), value=today, min_value=today, max_value=today + timedelta(days=60))
    period = d2.radio(T("period"), [None, "morning", "afternoon"], horizontal=True,
                      format_func=lambda x: T("any") if x is None else T(x))
    if st.button(T("search"), type="primary"):
        try:
            ss.slots = call("GET", "/slots", params={k: v for k, v in {
                "specialty": sp, "provider": doc, "day_from": day_from.isoformat(),
                "day_to": (day_from + timedelta(days=13)).isoformat(), "part_of_day": period, "patient_id": who,
                "limit": 15}.items() if v})
        except ApiError as e:
            show_error(e)
    reason = st.text_input(T("reason"), max_chars=200)
    slots = ss.get("slots") or []
    if slots:
        cols = st.columns(3)
        for i, s in enumerate(slots):
            start = datetime.fromisoformat(s["start"])
            with cols[i % 3]:
                with st.popover(f"{start:%a %d/%m · %H:%M} — {s['provider_name']}", use_container_width=True):
                    st.write(f"{start:%A %d/%m/%Y %H:%M} — {s['provider_name']}")
                    if st.button(T("confirm"), key=f"b{i}", type="primary"):
                        try:
                            r = call("POST", "/me/appointments", json={"patient_id": who,
                                     "provider_key": s["provider_key"], "service_code": s["service_code"],
                                     "start": s["start"], "reason": reason or None})
                            ss.slots = []
                            st.success(f"{T('booked')} {r['ref']}")
                            st.balloons()
                        except ApiError as e:
                            show_error(e)
    elif "slots" in ss:
        st.caption(T("none"))


def page_messages() -> None:
    data = call("GET", "/me/messages")
    with st.form("msg", clear_on_submit=True):
        st.markdown(f"**{T('new_msg')}**")
        st.caption(T("msg_note"))
        text = st.text_area(T("new_msg"), label_visibility="collapsed", max_chars=2000)
        ok = st.form_submit_button(T("send"), type="primary")
    if ok and text.strip():
        r = call("POST", "/me/messages", json={"text": text})
        if r["emergency"]:
            st.markdown('<div class="emergency-box">🚨 <b>SAMU 190</b></div>', unsafe_allow_html=True)
        st.rerun()
    for t in data["threads"]:
        with st.container(border=True):
            st.markdown(f"**{t['subject']}** · <span class='muted'>{t['created_at'][:16].replace('T', ' ')} · "
                        f"{t['status']}</span>", unsafe_allow_html=True)
            st.markdown(f"🧑 *{T('you')}:* {t['patient_text']}")
            for r in t["replies"]:
                new = "" if r["read"] else f" {pill(T('unread'), 'urgent')}"
                st.markdown(f"🫒 *{r['author']} ({T('team')})*{new}: {r['text']}", unsafe_allow_html=True)
    if data["unread"]:
        call("POST", "/me/messages/read")


def page_family(people: list[dict]) -> None:
    for p in people:
        rel = {"self": "👤", "child": "🧒", "other": "👥"}[p["relation"]]
        st.markdown(f'<div class="card">{rel} <b>{p["first_name"]} {p["last_name"]}</b> '
                    f'<span class="muted">{p["date_of_birth"] or ""}</span></div>', unsafe_allow_html=True)
    with st.form("family", clear_on_submit=True):
        st.markdown(f"**{T('add_child')}**")
        a, b = st.columns(2)
        first, last = a.text_input(T("first")), b.text_input(T("last"), value=ss.user["last_name"])
        dob = a.date_input(T("dob"), value=date(2020, 1, 1), min_value=date(1900, 1, 1), max_value=date.today())
        sex = b.radio(T("sex"), ["F", "M"], horizontal=True)
        rel = a.radio(T("relation"), ["child", "other"], format_func=T, horizontal=True)
        ok = st.form_submit_button(T("save"), type="primary")
    if ok:
        try:
            call("POST", "/me/family", json={"first_name": first, "last_name": last, "date_of_birth": dob.isoformat(),
                                             "sex": sex, "relation": rel})
            st.rerun()
        except ApiError as e:
            show_error(e)


def page_profile() -> None:
    u = ss.user
    st.markdown(f"**{u['first_name']} {u['last_name']}** · {u['phone']} · {u['date_of_birth'] or ''}")
    with st.form("profile"):
        a, b = st.columns(2)
        email = a.text_input(T("email"), value=u.get("email") or "")
        ins = b.selectbox(T("insurance"), list(INS), format_func=INS.get,
                          index=list(INS).index(u.get("insurance") or "none"))
        cnam = a.text_input(T("cnam"), value=u.get("cnam_number") or "")
        langs = ["fr", "ar", "arabizi", "en"]
        lang = b.selectbox(T("chat_lang"), langs, index=langs.index(u.get("preferred_lang") or "fr"))
        ok = st.form_submit_button(T("save"), type="primary")
    if ok:
        ss.user = call("PATCH", "/me", json={"email": email or None, "insurance": ins, "cnam_number": cnam or None,
                                             "preferred_lang": lang})
        st.success(T("saved"))
    with st.form("pw"):
        st.markdown(f"**{T('change_pw')}**")
        old = st.text_input(T("old_pw"), type="password")
        new = st.text_input(T("new_pw"), type="password", help=T("pw_rule"))
        ok2 = st.form_submit_button(T("change_pw"))
    if ok2:
        try:
            call("POST", "/auth/change-password", json={"old_password": old, "new_password": new})
            st.success(T("saved"))
        except ApiError as e:
            show_error(e)


def logged_in() -> None:
    try:
        me = call("GET", "/me")
        clinic = api("GET", "/clinic")
        unread = call("GET", "/me/messages")["unread"]
    except ApiError as e:
        show_error(e)
        return
    ss.now = clinic["now"]
    people = me["people"]
    with st.sidebar:
        st.markdown(f"**{ss.user['first_name']} {ss.user['last_name']}**  \n{ss.user['phone']}")
        pages = ["nav_chat", "nav_appts", "nav_book", "nav_msgs", "nav_family", "nav_profile", "nav_sms"]
        page = st.radio("menu", pages, label_visibility="collapsed",
                        format_func=lambda k: T(k) + (f" ({unread})" if k == "nav_msgs" and unread else ""))
        st.divider()
        st.caption(f"📞 {clinic['phone']}  \n🚑 SAMU **190**")
        if st.button(T("logout")):
            for k in ("token", "user", "chat", "conv_id", "fresh_chat", "slots"):
                ss.pop(k, None)
            st.rerun()
    if page == "nav_chat":
        chat_panel(logged_in=True)
    elif page == "nav_appts":
        page_appointments()
    elif page == "nav_book":
        page_book(people, clinic)
    elif page == "nav_msgs":
        page_messages()
    elif page == "nav_family":
        page_family(people)
    elif page == "nav_profile":
        page_profile()
    else:
        sms_inbox(ss.user["phone"])


if ss.token:
    logged_in()
else:
    logged_out()
