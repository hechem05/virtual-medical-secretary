"""Staff app — reception, doctors, administration. Run: streamlit run ui/staff_app.py --server.port 8502"""
from __future__ import annotations

import sys
from datetime import date, datetime, timedelta
from pathlib import Path

import pandas as pd
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import ApiError, api, banner, pill, setup  # noqa: E402

setup("Les Oliviers — Staff", "🩺")
ss = st.session_state
ss.setdefault("token", None)
ss.setdefault("user", None)
ss.setdefault("lang", "fr")

L = {
    "banner": {"en": "<b>Prototype</b> — fictional clinic and patients. Not for medical use.",
               "fr": "<b>Prototype</b> — centre et patients fictifs. Ne pas utiliser pour des soins."},
    "dashboard": {"en": "🏠 Dashboard", "fr": "🏠 Tableau de bord"},
    "calendar": {"en": "📅 Calendar", "fr": "📅 Agenda"},
    "book": {"en": "➕ New appointment", "fr": "➕ Nouveau rendez-vous"},
    "patients": {"en": "🗂️ Patients", "fr": "🗂️ Patients"},
    "inbox": {"en": "📥 Inbox", "fr": "📥 Messages"},
    "chats": {"en": "💬 Conversations", "fr": "💬 Conversations"},
    "sms": {"en": "📱 SMS sent", "fr": "📱 SMS envoyés"},
    "absences": {"en": "🌴 Absences", "fr": "🌴 Absences"},
    "staff": {"en": "👥 Staff accounts", "fr": "👥 Comptes du personnel"},
    "settings": {"en": "⚙️ Clinic settings", "fr": "⚙️ Paramètres du centre"},
    "analytics": {"en": "📊 Analytics", "fr": "📊 Statistiques"},
    "audit": {"en": "🔎 Audit log", "fr": "🔎 Journal d'audit"},
    "demo": {"en": "🧪 Demo data", "fr": "🧪 Données de démo"},
}
STATUS = {"booked": "Réservé / Booked", "checked_in": "Arrivé / Checked in", "completed": "Terminé / Done",
          "no_show": "Absent / No-show", "cancelled": "Annulé / Cancelled"}


def T(key: str) -> str:
    return L[key].get(ss.lang, L[key]["fr"])


def call(method, path, **kw):
    try:
        return api(method, path, token=ss.token, **kw)
    except ApiError as e:
        if e.status == 401 and ss.token:
            ss.token = ss.user = None
            st.rerun()
        raise


def err(e: ApiError) -> None:
    st.error(str(e))


# ====================================================================== login
def login_screen() -> None:
    st.markdown("## 🩺 Les Oliviers — Espace personnel / Staff")
    banner(T("banner"))
    c, _ = st.columns([1, 1])
    with c.form("login"):
        u = st.text_input("Identifiant / Username")
        p = st.text_input("Mot de passe / Password", type="password")
        ok = st.form_submit_button("Connexion / Log in", type="primary")
    if ok:
        try:
            r = api("POST", "/auth/login", json={"login": u, "password": p})
            if r["user"]["role"] == "patient":
                st.error("Patient accounts use the patient app (port 8501).")
            else:
                ss.token, ss.user = r["token"], r["user"]
                st.rerun()
        except ApiError as e:
            err(e)
    st.caption("Demo: accueil / Accueil2027! · dr.bensalah / Docteur2027! · admin / Admin2027!")


# ====================================================================== emergency alert (refreshes itself)
@st.fragment(run_every=15)
def emergency_alert() -> None:
    try:
        dash = call("GET", "/staff/dashboard")
    except ApiError:
        return
    for e in dash["emergencies"]:
        when = e.get("created_at", "")[11:16]
        who = f'{e.get("patient_name", "?")} — 📞 <b>{e.get("phone") or "no phone"}</b>'
        st.markdown(f'<div class="emergency-box">🚨 <b>URGENCE / EMERGENCY</b> signalée dans le chat à {when} · {who}'
                    f'<br>“{e["patient_text"][:300]}”<br>Le patient a reçu la consigne d\'appeler le SAMU 190. '
                    f'<b>Rappelez-le maintenant.</b> / Told to call SAMU 190 — call the patient back now.</div>',
                    unsafe_allow_html=True)
        c1, c2 = st.columns([2, 5])
        if c1.button("✔ Pris en charge", key=f"ack{e['id']}", type="primary", use_container_width=True):
            call("POST", f"/staff/tickets/{e['id']}/ack")
            st.rerun()
        c2.caption(f"Ticket #{e['id']} — see Inbox for the full conversation")


# ====================================================================== pages
def page_dashboard(clinic: dict) -> None:
    d = call("GET", "/staff/dashboard")
    now = datetime.fromisoformat(d["now"])
    st.markdown(f"#### {now:%A %d %B %Y · %H:%M}")
    ai = call("GET", "/health").get("llm", "off")
    st.caption({"ready": "🧠 Compréhension IA locale / local AI understanding: **active**",
                "loading": "🧠 IA locale en cours de chargement (≈ 1 min) / local AI loading — règles + classifieur",
                "off": "🧠 Compréhension IA désactivée / local AI off — règles + classifieur",
                }.get(ai, f"🧠 IA locale indisponible / local AI unavailable ({ai}) — règles + classifieur utilisés"))
    t = d["today"]
    c = st.columns(6)
    en = ss.lang == "en"
    c[0].metric("Today" if en else "RDV du jour", t["total"])
    c[1].metric("Checked in" if en else "Arrivés", t["checked_in"])
    c[2].metric("Done" if en else "Terminés", t["completed"])
    c[3].metric("No-show" if en else "Absents", t["no_show"])
    c[4].metric("Open msgs" if en else "Messages", d["tickets"]["open"], help=str(d["tickets"]["by_kind"]))
    c[5].metric("Overdue" if en else "En retard", d["tickets"]["overdue"], help="> 24h")
    if d["tickets"]["unassigned_medical"] and ss.user["role"] != "doctor":
        st.warning(f"{d['tickets']['unassigned_medical']} medical question(s) waiting to be assigned to a doctor → Inbox")
    st.markdown("##### Prochains patients / Next patients")
    if not d["next"]:
        st.caption("—")
    for a in d["next"]:
        cols = st.columns([1.2, 3, 2.5, 1.4, 1.4])
        cols[0].markdown(f"**{a['start'][11:16]}**")
        cols[1].markdown(f"{a['patient_name']}  \n<span class='muted'>{a['phone'] or ''} · {a['ref']}</span>",
                         unsafe_allow_html=True)
        cols[2].markdown(f"{a['provider_name']}  \n<span class='muted'>{a['service_names']['fr']}</span>",
                         unsafe_allow_html=True)
        cols[3].markdown(pill(STATUS[a["status"]], a["status"]), unsafe_allow_html=True)
        if a["status"] == "booked" and cols[4].button("Arrivé ✓", key=f"ci{a['ref']}"):
            call("POST", f"/staff/appointments/{a['ref']}/status", json={"status": "checked_in"})
            st.rerun()
    st.caption(f"Cette semaine / this week: {d['week_booked']} RDV · conversations today: {d['chats_today']} · "
               f"SMS today: {d['sms_today']}")


def page_calendar() -> None:
    c1, c2, c3, _ = st.columns([0.6, 2, 0.6, 3])
    ss.setdefault("cal_day", date.fromisoformat(call("GET", "/health")["now"][:10]))
    if c1.button("◀"):
        ss.cal_day -= timedelta(days=1)
    if c3.button("▶"):
        ss.cal_day += timedelta(days=1)
    ss.cal_day = c2.date_input("Jour", value=ss.cal_day, label_visibility="collapsed")
    cal = call("GET", "/staff/calendar", params={"day": ss.cal_day.isoformat()})
    st.markdown(f"#### {ss.cal_day:%A %d/%m/%Y}")
    if cal["holiday"]:
        st.info(f"Jour férié / Public holiday: {cal['holiday'].get('fr')}")
    working = [c for c in cal["columns"] if c["hours"] or c["appointments"]]
    if not working:
        st.caption("Centre fermé / Clinic closed")
        return
    cols = st.columns(len(working))
    for col, c in zip(cols, working):
        with col:
            hours = ", ".join(f"{a}–{b}" for a, b in c["hours"]) or "—"
            st.markdown(f"**{c['name']}**  \n<span class='muted'>{hours}</span>", unsafe_allow_html=True)
            for ab in c["absences"]:
                st.markdown(f"🌴 *{ab['start'][11:16]}–{ab['end'][11:16]} {ab['reason'] or ''}*")
            for a in c["appointments"]:
                if a["status"] == "cancelled":
                    continue
                with st.popover(f"{a['start'][11:16]} {a['patient_name'].split()[0]} · {a['status'][:6]}",
                                use_container_width=True):
                    motif = f"  \nMotif: {a['reason']}" if a["reason"] else ""
                    st.markdown(f"**{a['patient_name']}** · {a['phone'] or ''}  \n{a['service_names']['fr']} · "
                                f"{a['start'][11:16]}–{a['end'][11:16]} · {a['ref']}  \nCanal / channel: {a['channel']}"
                                + motif)
                    st.markdown(pill(STATUS[a["status"]], a["status"]), unsafe_allow_html=True)
                    b = st.columns(3)
                    for i, (stt, lab) in enumerate([("checked_in", "Arrivé"), ("completed", "Terminé"),
                                                    ("no_show", "Absent")]):
                        if b[i].button(lab, key=f"{stt}{a['ref']}"):
                            try:
                                call("POST", f"/staff/appointments/{a['ref']}/status", json={"status": stt})
                                st.rerun()
                            except ApiError as e:
                                err(e)
                    if ss.user["role"] in ("receptionist", "admin"):
                        if st.button("Annuler le RDV / Cancel", key=f"x{a['ref']}"):
                            try:
                                call("POST", f"/staff/appointments/{a['ref']}/cancel", json={"reason": "desk"})
                                st.rerun()
                            except ApiError as e:
                                err(e)


def patient_picker(key: str) -> dict | None:
    q = st.text_input("Rechercher un patient (nom, téléphone, n° CNAM) / Search patient", key=f"q{key}")
    if not q:
        return None
    res = call("GET", "/staff/patients", params={"q": q})
    if not res:
        st.caption("Aucun résultat / no match")
        return None
    return st.selectbox("Patient", res, key=f"sel{key}", format_func=lambda p: (
        f"{p['first_name']} {p['last_name']} · {p['date_of_birth'] or '?'} · {p['phone']}"
        + (f" (compte de {p['account_holder']})" if p["relation"] != "self" else "")))


def page_book(clinic: dict) -> None:
    st.markdown("Réservation au guichet ou par téléphone / Booking at the desk or by phone. "
                "Le personnel peut dépasser la limite de 3 RDV (tracé dans l'audit).")
    p = patient_picker("book")
    with st.expander("➕ Nouveau patient / New patient (walk-in)"):
        with st.form("walkin", clear_on_submit=True):
            a, b = st.columns(2)
            first, last = a.text_input("Prénom"), b.text_input("Nom")
            phone = a.text_input("Mobile")
            dob = b.date_input("Date de naissance", value=date(1990, 1, 1), min_value=date(1900, 1, 1))
            sex = a.radio("Sexe", ["F", "M"], horizontal=True)
            ins = b.selectbox("Assurance", ["cnam", "mutuelle", "none"])
            ok = st.form_submit_button("Créer / Create", type="primary")
        if ok:
            try:
                r = call("POST", "/staff/patients", json={"phone": phone, "first_name": first, "last_name": last,
                                                          "date_of_birth": dob.isoformat(), "sex": sex, "insurance": ins})
                st.success(f"Patient créé (compte #{r['account_id']}). Recherchez-le ci-dessus.")
            except ApiError as e:
                err(e)
    if not p:
        return
    specs = {k: v["fr"] for k, v in clinic["specialties"].items()}
    a, b, c = st.columns(3)
    sp = a.selectbox("Spécialité", list(specs), format_func=specs.get)
    provs = [x for x in clinic["providers"] if x["specialty"] == sp]
    prov = b.selectbox("Médecin", [x["key"] for x in provs], format_func=lambda k: next(
        x["name"] for x in provs if x["key"] == k))
    svcs = [s for s in clinic["services"] if sp in s["specialties"]]
    svc = c.selectbox("Acte / service", [s["code"] for s in svcs], format_func=lambda k: next(
        f"{s['names']['fr']} ({s['duration_min']} min)" for s in svcs if s["code"] == k))
    day = st.date_input("À partir du / from", value=date.fromisoformat(clinic["now"][:10]))
    slots = call("GET", "/slots", params={"provider": prov, "service": svc, "day_from": day.isoformat(),
                                          "day_to": (day + timedelta(days=6)).isoformat(), "patient_id": p["patient_id"],
                                          "limit": 40})
    if not slots:
        st.caption("Aucun créneau libre cette semaine / no free time this week")
        return
    by_day: dict[str, list] = {}
    for s in slots:
        by_day.setdefault(s["start"][:10], []).append(s)
    reason = st.text_input("Motif (facultatif)")
    for d, items in by_day.items():
        st.markdown(f"**{datetime.fromisoformat(d):%A %d/%m}**")
        cols = st.columns(8)
        for i, s in enumerate(items):
            if cols[i % 8].button(s["start"][11:16], key=f"slot{s['start']}"):
                try:
                    r = call("POST", "/staff/appointments", json={"patient_id": p["patient_id"], "provider_key": prov,
                                                                   "service_code": svc, "start": s["start"],
                                                                   "reason": reason or None})
                    st.success(f"✅ {r['ref']} — {p['first_name']} {p['last_name']}, {s['start'].replace('T', ' ')}. "
                               "SMS de confirmation envoyé.")
                except ApiError as e:
                    err(e)


def page_patients() -> None:
    p = patient_picker("pat")
    if not p:
        return
    f = call("GET", f"/staff/patients/{p['account_id']}")
    acc = f["account"]
    st.markdown(f"### {acc['first_name']} {acc['last_name']}")
    st.markdown(f"📞 {acc['phone']} · né(e) le {acc['date_of_birth'] or '?'} · assurance: {acc['insurance'] or '—'} "
                f"{acc['cnam_number'] or ''} · langue: {acc['preferred_lang']}")
    st.markdown("**Famille / people on this account:** " + ", ".join(
        f"{x['first_name']} ({x['relation']}, {x['date_of_birth'] or '?'})" for x in f["people"]))
    t1, t2, t3 = st.tabs(["Rendez-vous", "Messages", "Conversations"])
    with t1:
        rows = [{"Réf": a["ref"], "Date": a["start"].replace("T", " ")[:16], "Patient": a["patient_name"],
                 "Médecin": a["provider_name"], "Acte": a["service_names"]["fr"], "Statut": a["status"],
                 "Canal": a["channel"]} for a in f["upcoming"] + f["history"]]
        st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True)
        if f["upcoming"]:
            ref = st.selectbox("Déplacer un RDV / move", [a["ref"] for a in f["upcoming"]])
            a = next(x for x in f["upcoming"] if x["ref"] == ref)
            slots = call("GET", "/slots", params={"provider": a["provider_key"], "service": a["service_code"],
                                                  "limit": 12, "patient_id": a["patient_id"]})
            new = st.selectbox("Nouveau créneau", [s["start"] for s in slots], format_func=lambda s: s.replace("T", " "))
            if st.button("Déplacer / Move"):
                try:
                    call("POST", f"/staff/appointments/{ref}/move", json={"start": new})
                    st.success("Déplacé. SMS envoyé.")
                    st.rerun()
                except ApiError as e:
                    err(e)
    with t2:
        for t in f["tickets"]:
            st.markdown(f"**#{t['id']} {t['subject']}** · {t['status']} · {t['created_at'][:16]}  \n> {t['patient_text']}")
    with t3:
        for c in f["conversations"]:
            st.markdown(f"#{c['id']} · {c['started_at'][:16]} · {c['lang']}")


def page_inbox() -> None:
    role = ss.user["role"]
    flt = st.radio("Filtre", ["active", "open", "assigned", "answered", "closed"], horizontal=True,
                   format_func={"active": "À traiter / active", "open": "Nouveaux", "assigned": "Assignés",
                                "answered": "Répondus", "closed": "Clos"}.get)
    items = call("GET", "/staff/tickets", params={"status": flt})
    if not items:
        st.caption("Rien à traiter / nothing to do 🎉")
        return
    left, right = st.columns([2, 3])
    with left:
        for t in items:
            od = " ⏰" if t["overdue"] else ""
            label = f"{'🚨' if t['kind'] == 'emergency' else '🩺' if t['kind'] == 'medical' else '💬'} #{t['id']} " \
                    f"{t.get('patient_name', '?')} — {t['subject'][:40]}{od}"
            if st.button(label, key=f"t{t['id']}", use_container_width=True):
                ss.ticket = t["id"]
    tid = ss.get("ticket") or items[0]["id"]
    with right:
        try:
            t = call("GET", f"/staff/tickets/{tid}")
        except ApiError as e:
            err(e)
            return
        st.markdown(f"#### #{t['id']} {t['subject']}")
        st.markdown(f"{pill(t['priority'], t['priority'])} · {t['status']} · {t.get('patient_name', '')} "
                    f"{t.get('phone') or ''} · {t['created_at'][:16].replace('T', ' ')}"
                    f"{' · assigné à ' + t['assigned_to'] if t['assigned_to'] else ''}", unsafe_allow_html=True)
        st.info(t["patient_text"])
        if t["transcript"]:
            with st.expander("Conversation complète / full chat"):
                for m in t["transcript"]:
                    who = "🧑" if m["sender"] == "patient" else "🫒"
                    flag = f" ⚠️{m['safety']}" if m.get("safety") else ""
                    st.markdown(f"{who} {m['text']}{flag}".replace("\n", "  \n"))
        for r in t["replies"]:
            st.markdown(f"{'🔒 note interne' if r['internal'] else '↩️'} **{r['author']}** ({r['at'][:16]}): {r['text']}")
        if t["kind"] == "medical" and role in ("receptionist", "admin"):
            docs = call("GET", "/staff/doctors")
            d = st.selectbox("Assigner à / assign to", [x["user_id"] for x in docs],
                             format_func=lambda i: next(f"{x['name']} ({x['specialty']})" for x in docs
                                                        if x["user_id"] == i))
            if st.button("Assigner / Assign"):
                call("POST", f"/staff/tickets/{tid}/assign", json={"doctor_user_id": d})
                st.rerun()
        with st.form(f"reply{tid}", clear_on_submit=True):
            text = st.text_area("Réponse au patient / reply (visible by the patient)")
            internal = st.checkbox("Note interne (invisible pour le patient)",
                                   value=t["kind"] == "medical" and role == "receptionist")
            close = st.checkbox("Clore après envoi / close after sending")
            ok = st.form_submit_button("Envoyer / Send", type="primary")
        if ok and text.strip():
            try:
                call("POST", f"/staff/tickets/{tid}/reply", json={"text": text, "internal": internal, "close": close})
                st.rerun()
            except ApiError as e:
                err(e)
        c1, c2 = st.columns(2)
        if t["kind"] == "emergency" and not t["acknowledged_at"] and c1.button("✔ Acknowledge emergency"):
            call("POST", f"/staff/tickets/{tid}/ack")
            st.rerun()
        if t["status"] != "closed" and c2.button("Clore / Close"):
            call("POST", f"/staff/tickets/{tid}/close")
            st.rerun()


def page_chats() -> None:
    flag = st.radio("Filtre", [None, "emergency", "medical", "unknown"], horizontal=True,
                    format_func=lambda x: {None: "Toutes", "emergency": "🚨 Urgences", "medical": "🩺 Médical",
                                           "unknown": "❓ Incompris"}[x])
    convs = call("GET", "/staff/conversations", params={"flag": flag} if flag else None)
    left, right = st.columns([2, 3])
    with left:
        for c in convs:
            if st.button(f"#{c['id']} {c['patient']} · {c['lang']} · {c['messages']} msg · {c['outcome']}",
                         key=f"cv{c['id']}", use_container_width=True):
                ss.conv = c["id"]
    if ss.get("conv"):
        with right:
            c = call("GET", f"/staff/conversations/{ss.conv}")
            for m in c["messages"]:
                if m["sender"] == "patient":
                    conf = f" · {m['intent']} {m['confidence']:.2f}" if m.get("confidence") is not None else ""
                    st.markdown(f"🧑 **{m['text']}**  \n<span class='muted'>{m['at'][11:16]}{conf}"
                                f"{' · ⚠️ ' + m['safety'] if m['safety'] else ''}</span>", unsafe_allow_html=True)
                else:
                    st.markdown(f"🫒 {m['text']}".replace("\n", "  \n") +
                                f"  \n<span class='muted'>→ {m['intent']}</span>", unsafe_allow_html=True)


def page_sms() -> None:
    st.caption("Prototype: aucun SMS réel n'est envoyé. Les codes de vérification sont masqués.")
    st.dataframe(pd.DataFrame(call("GET", "/staff/sms")), hide_index=True, use_container_width=True)


def page_absences(clinic: dict) -> None:
    rows = call("GET", "/staff/absences")
    for a in rows:
        c1, c2 = st.columns([5, 1])
        c1.markdown(f"🌴 **{a['provider_key']}** {a['start'].replace('T', ' ')[:16]} → {a['end'].replace('T', ' ')[:16]} "
                    f"{a['reason'] or ''}")
        if c2.button("Supprimer", key=f"ab{a['id']}"):
            call("DELETE", f"/staff/absences/{a['id']}")
            st.rerun()
    with st.form("absence"):
        st.markdown("**Déclarer une absence / add an absence**")
        prov = None
        if ss.user["role"] != "doctor":
            prov = st.selectbox("Médecin", [p["key"] for p in clinic["providers"]], format_func=lambda k: next(
                p["name"] for p in clinic["providers"] if p["key"] == k))
        a, b = st.columns(2)
        d1 = a.date_input("Du / from", value=date.fromisoformat(clinic["now"][:10]))
        d2 = b.date_input("Au / to (inclus)", value=date.fromisoformat(clinic["now"][:10]))
        reason = st.text_input("Motif (congé, formation…)")
        ok = st.form_submit_button("Enregistrer", type="primary")
    if ok:
        try:
            r = call("POST", "/staff/absences", json={"provider_key": prov, "start": f"{d1}T00:00",
                                                      "end": f"{d2 + timedelta(days=1)}T00:00", "reason": reason})
            msg = "Absence enregistrée."
            if r["appointments_to_move"]:
                msg += f" ⚠️ {r['appointments_to_move']} RDV déjà pris pendant cette période sont à déplacer."
            st.success(msg)
        except ApiError as e:
            err(e)


def page_staff(clinic: dict) -> None:
    rows = call("GET", "/admin/staff")
    st.dataframe(pd.DataFrame([{"id": r["id"], "username": r["username"], "role": r["role"],
                                "name": f"{r['first_name']} {r['last_name']}", "doctor": r["provider_key"],
                                "active": r["is_active"], "locked": r["locked"]} for r in rows]),
                 hide_index=True, use_container_width=True)
    c1, c2 = st.columns(2)
    with c1.form("newstaff", clear_on_submit=True):
        st.markdown("**Nouveau compte / new account**")
        u = st.text_input("Username (a-z, 0-9, . _ -)")
        pw = st.text_input("Mot de passe initial", type="password")
        role = st.selectbox("Rôle", ["receptionist", "doctor", "admin"])
        first, last = st.text_input("Prénom"), st.text_input("Nom")
        prov = st.selectbox("Médecin lié (si rôle doctor)", [None] + [p["key"] for p in clinic["providers"]])
        ok = st.form_submit_button("Créer", type="primary")
    if ok:
        try:
            call("POST", "/admin/staff", json={"username": u, "password": pw, "role": role, "first_name": first,
                                               "last_name": last, "provider_key": prov})
            st.rerun()
        except ApiError as e:
            err(e)
    with c2.form("editstaff"):
        st.markdown("**Modifier / edit**")
        uid = st.selectbox("Compte", [r["id"] for r in rows], format_func=lambda i: next(
            f"{r['username']} ({r['role']})" for r in rows if r["id"] == i))
        active = st.radio("Actif", [True, False], horizontal=True)
        pw = st.text_input("Nouveau mot de passe (facultatif)", type="password")
        ok2 = st.form_submit_button("Enregistrer")
    if ok2:
        try:
            call("PATCH", f"/admin/staff/{uid}", json={"is_active": active, **({"password": pw} if pw else {})})
            st.rerun()
        except ApiError as e:
            err(e)


def page_settings() -> None:
    st.markdown("Horaires, jours fériés, médecins, tarifs, durées, règles de réservation. Le fichier est **validé** "
                "avant d'être appliqué (et une copie de sauvegarde est gardée). Les réponses de l'assistant changent "
                "immédiatement.")
    cfg = call("GET", "/admin/clinic-config")["yaml"]
    text = st.text_area("clinic.yaml", value=cfg, height=520)
    if st.button("Valider et appliquer / Validate & apply", type="primary"):
        try:
            r = call("PUT", "/admin/clinic-config", json={"yaml": text})
            st.success(f"Appliqué. Sauvegarde: {r['backup']}")
        except ApiError as e:
            err(e)


def page_analytics() -> None:
    days = st.select_slider("Période (jours)", [7, 30, 90], value=30)
    a = call("GET", "/admin/analytics", params={"days": days})
    c = st.columns(4)
    c[0].metric("Conversations", a["conversations"])
    c[1].metric("Messages patients", a["patient_messages"])
    c[2].metric("Compris / understood", f"{(a['understood_rate'] or 0) * 100:.0f}%")
    c[3].metric("1re réponse (médiane, h)", a["median_first_reply_hours"] if a["median_first_reply_hours"] is not None
                else "—")
    c = st.columns(2)
    c[0].metric("Taux d'absence / no-show", f"{(a['no_show_rate'] or 0) * 100:.1f}%")
    c[1].metric("Taux d'annulation", f"{(a['cancel_rate'] or 0) * 100:.1f}%")
    g = st.columns(2)
    for col, key, title in [(g[0], "languages", "Langues"), (g[1], "intents", "Demandes / intents"),
                            (g[0], "bookings_by_channel", "RDV par canal"),
                            (g[1], "bookings_by_specialty", "RDV par spécialité"),
                            (g[0], "outcomes", "Résultats des conversations"), (g[1], "tickets", "Tickets")]:
        with col:
            st.markdown(f"**{title}**")
            if a[key]:
                st.bar_chart(pd.Series(a[key]).sort_values(ascending=False), horizontal=True, height=220)
            else:
                st.caption("—")


def page_audit() -> None:
    action = st.text_input("Filtrer par action (ex. appointment, auth, ticket)")
    rows = call("GET", "/admin/audit", params={"limit": 500, **({"action": action} if action else {})})
    st.dataframe(pd.DataFrame([{**r, "details": str(r["details"])} for r in rows]), hide_index=True,
                 use_container_width=True, height=560)


def page_demo() -> None:
    st.warning("Recrée toute la base de démonstration (patients et rendez-vous fictifs). Tout le reste est effacé.")
    if st.checkbox("Je comprends") and st.button("Réinitialiser la démo", type="primary"):
        with st.spinner("..."):
            r = call("POST", "/admin/demo-reset", timeout=300)
        st.success(str(r))
        ss.token = None
        st.rerun()


# ====================================================================== main
if not ss.token:
    setup_done = True
    login_screen()
    st.stop()

role = ss.user["role"]
try:
    clinic = api("GET", "/clinic")
except ApiError as e:
    err(e)
    st.stop()
pages = {"receptionist": ["dashboard", "calendar", "book", "patients", "inbox", "chats", "sms", "absences"],
         "doctor": ["dashboard", "calendar", "inbox", "absences"],
         "admin": ["dashboard", "calendar", "book", "patients", "inbox", "chats", "sms", "absences", "staff",
                   "settings", "analytics", "audit", "demo"]}[role]
with st.sidebar:
    st.markdown(f"### 🩺 Les Oliviers\n**{ss.user['first_name']} {ss.user['last_name']}**  \n"
                f"<span class='muted'>{role}</span>", unsafe_allow_html=True)
    ss.lang = st.radio("Langue", ["fr", "en"], horizontal=True, label_visibility="collapsed",
                       index=["fr", "en"].index(ss.lang))
    page = st.radio("menu", pages, format_func=T, label_visibility="collapsed")
    st.divider()
    if st.button("Déconnexion / Log out"):
        ss.token = ss.user = None
        st.rerun()
banner(T("banner"))
emergency_alert()
st.markdown(f"## {T(page)}")
try:
    {"dashboard": lambda: page_dashboard(clinic), "calendar": page_calendar, "book": lambda: page_book(clinic),
     "patients": page_patients, "inbox": page_inbox, "chats": page_chats, "sms": page_sms,
     "absences": lambda: page_absences(clinic), "staff": lambda: page_staff(clinic), "settings": page_settings,
     "analytics": page_analytics, "audit": page_audit, "demo": page_demo}[page]()
except ApiError as e:
    err(e)
