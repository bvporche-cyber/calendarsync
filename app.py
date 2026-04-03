"""
CalendarSync — Superposition d'agendas pour trouver des créneaux libres communs
===============================================================================
Stack  : Python 3.9+ | Streamlit | icalendar | recurring-ical-events | pytz
Auteur : généré via CalendarSync
"""

import io
import pytz
import streamlit as st
import recurring_ical_events

from datetime import datetime, date, time, timedelta
from icalendar import Calendar

# ══════════════════════════════════════════════════════════════════════════════
# CONSTANTES
# ══════════════════════════════════════════════════════════════════════════════

DEFAULT_TZ_NAME = "Europe/Paris"
DEFAULT_START_HOUR = 8
DEFAULT_END_HOUR = 19

# ══════════════════════════════════════════════════════════════════════════════
# PAGE CONFIG — doit être le 1er appel Streamlit
# ══════════════════════════════════════════════════════════════════════════════

st.set_page_config(
    page_title="CalendarSync",
    page_icon="📅",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# ══════════════════════════════════════════════════════════════════════════════
# CSS MOBILE-FIRST
# ══════════════════════════════════════════════════════════════════════════════

st.markdown("""
<style>
  /* ── Layout ── */
  .main .block-container { padding: .75rem 1rem; max-width: 880px; }
  h1 { text-align:center; color:#1a1a2e; font-size:clamp(1.4rem,5vw,2rem); margin-bottom:.25rem; }

  /* ── Slot pills ── */
  .slot {
    display:block; padding:9px 12px; border-radius:8px;
    margin:3px 0; font-size:clamp(.75rem,2.5vw,.88rem);
    font-weight:500; text-align:center; line-height:1.4;
  }
  .slot-busy { background:#ff4d4d; color:#fff; }
  .slot-free { background:#2ec27e; color:#fff; }
  .slot-out  { background:#ececec; color:#aaa; font-style:italic; }

  /* ── Résultats créneaux communs ── */
  .common-slot {
    background:linear-gradient(135deg,#11998e,#38ef7d);
    color:#fff; border-radius:12px;
    padding:14px 18px; margin:5px 0;
    font-size:clamp(.9rem,3vw,1.05rem);
    font-weight:600; text-align:center;
    box-shadow:0 3px 10px rgba(56,239,125,.25);
  }
  .no-slot {
    background:#fff3cd; color:#856404;
    border:1px solid #ffc107; border-radius:10px;
    padding:14px; text-align:center; margin:8px 0;
    font-size:.95rem;
  }

  /* ── User cards ── */
  .user-card { border-radius:12px; padding:12px 16px; margin-bottom:10px; }
  .user-a    { background:linear-gradient(135deg,#4776E6,#8E54E9); color:#fff; }
  .user-b    { background:linear-gradient(135deg,#f093fb,#f5576c); color:#fff; }
  .user-card h3 { margin:0 0 2px 0; font-size:1.05rem; }
  .user-card p  { margin:0; font-size:.8rem; opacity:.85; }

  /* ── Légende ── */
  .legend { display:flex; gap:14px; flex-wrap:wrap; margin:6px 0 10px; font-size:.82rem; color:#555; }
  .leg-dot { width:11px; height:11px; border-radius:50%; display:inline-block; margin-right:4px; vertical-align:middle; }

  /* ── Stats bar ── */
  .stats-bar { font-size:.8rem; color:#888; margin-top:8px; text-align:center; }

  /* ── Responsive: stack columns on narrow screens ── */
  @media (max-width:640px) {
    div[data-testid="column"] { min-width:100% !important; }
  }
</style>
""", unsafe_allow_html=True)


# ══════════════════════════════════════════════════════════════════════════════
# FONCTIONS MÉTIER
# ══════════════════════════════════════════════════════════════════════════════

def parse_ics_file(ics_bytes: bytes, target_date: date, tz_name: str = DEFAULT_TZ_NAME):
    """
    Parse un fichier .ics (RFC 5545) et retourne la liste des intervalles
    occupés sous forme de tuples (datetime, datetime) pour target_date.
    Gère automatiquement les RRULE (récurrences), EXDATE, RDATE via
    la bibliothèque recurring-ical-events.
    """
    tz = pytz.timezone(tz_name)
    cal = Calendar.from_ical(ics_bytes)

    # Fenêtre de recherche = toute la journée cible
    day_start = tz.localize(datetime.combine(target_date, time(0, 0, 0)))
    day_end   = tz.localize(datetime.combine(target_date, time(23, 59, 59)))

    raw_events = recurring_ical_events.of(cal).between(day_start, day_end)

    result = []
    for event in raw_events:
        if event.name != "VEVENT":
            continue

        dtstart_prop = event.get("DTSTART")
        dtend_prop   = event.get("DTEND")
        duration_prop = event.get("DURATION")

        if dtstart_prop is None:
            continue

        dtstart = dtstart_prop.dt

        # Calcul de dtend (DTEND ou DTSTART + DURATION)
        if dtend_prop:
            dtend = dtend_prop.dt
        elif duration_prop:
            dtend = dtstart + duration_prop.dt
        else:
            dtend = dtstart + timedelta(hours=1)

        # Convertir les événements full-day (type date → datetime)
        if isinstance(dtstart, date) and not isinstance(dtstart, datetime):
            dtstart = tz.localize(datetime.combine(dtstart, time(0, 0)))
            dtend   = tz.localize(datetime.combine(dtend,   time(0, 0)))

        # Normaliser le timezone
        if dtstart.tzinfo is None:
            dtstart = tz.localize(dtstart)
        if dtend.tzinfo is None:
            dtend = tz.localize(dtend)

        dtstart = dtstart.astimezone(tz)
        dtend   = dtend.astimezone(tz)

        result.append((dtstart, dtend))

    return result


def manual_to_events(manual_list: list, target_date: date, tz_name: str = DEFAULT_TZ_NAME):
    """
    Convertit une liste de plages manuelles [(start_hour, end_hour), ...]
    en liste de tuples (datetime, datetime).
    """
    tz = pytz.timezone(tz_name)
    result = []
    for (s_h, e_h) in manual_list:
        ev_start = tz.localize(datetime.combine(target_date, time(s_h, 0)))
        ev_end   = tz.localize(datetime.combine(target_date, time(e_h, 0)))
        result.append((ev_start, ev_end))
    return result


def events_to_slots(
    events: list,
    target_date: date,
    start_hour: int,
    end_hour: int,
    tz_name: str = DEFAULT_TZ_NAME,
) -> list[bool]:
    """
    Convertit une liste d'intervalles (datetime, datetime) en tableau
    booléen de slots d'1h.
      slots[i] = True  → créneau occupé
      slots[i] = False → créneau libre
    Détection par chevauchement : un slot est occupé si l'événement
    intersecte même partiellement le créneau.
    """
    tz = pytz.timezone(tz_name)
    n_slots = end_hour - start_hour
    slots = [False] * n_slots

    for (ev_start, ev_end) in events:
        for i in range(n_slots):
            slot_start = tz.localize(datetime.combine(target_date, time(start_hour + i, 0)))
            slot_end   = slot_start + timedelta(hours=1)
            # Chevauchement si les intervalles se croisent
            if ev_start < slot_end and ev_end > slot_start:
                slots[i] = True

    return slots


def find_common_free(slots_a: list[bool], slots_b: list[bool]) -> list[int]:
    """Retourne les indices des slots libres pour les DEUX utilisateurs."""
    return [i for i in range(len(slots_a)) if not slots_a[i] and not slots_b[i]]


# ══════════════════════════════════════════════════════════════════════════════
# FONCTIONS DE RENDU HTML
# ══════════════════════════════════════════════════════════════════════════════

def render_slot_column(slots: list[bool], start_hour: int, user_name: str, card_class: str) -> str:
    """Génère le HTML d'une colonne de slots colorés pour un utilisateur."""
    html = f'<div class="user-card {card_class}"><h3>📅 {user_name}</h3></div>'
    for i, busy in enumerate(slots):
        h     = start_hour + i
        label = f"{h:02d}:00 – {h + 1:02d}:00"
        if busy:
            html += f'<div class="slot slot-busy">{label}<br><small>🔴 Occupé</small></div>'
        else:
            html += f'<div class="slot slot-free">{label}<br><small>🟢 Libre</small></div>'
    return html


def render_common_slots(common_indices: list[int], start_hour: int) -> str:
    """Génère le HTML des créneaux communs libres."""
    if not common_indices:
        return '<div class="no-slot">⚠️ Aucun créneau commun disponible sur cette plage horaire.</div>'
    html = ""
    for i in common_indices:
        h = start_hour + i
        html += f'<div class="common-slot">✅ &nbsp;{h:02d}:00 – {h + 1:02d}:00</div>'
    return html


# ══════════════════════════════════════════════════════════════════════════════
# INTERFACE UTILISATEUR
# ══════════════════════════════════════════════════════════════════════════════

st.markdown("# 📅 CalendarSync")
st.markdown(
    "<p style='text-align:center;color:#666;margin-top:-6px'>"
    "Superposez deux agendas · Trouvez vos créneaux libres communs"
    "</p>",
    unsafe_allow_html=True,
)
st.divider()

# ── Paramètres globaux ─────────────────────────────────────────────────────────
with st.expander("⚙️ Paramètres de recherche", expanded=True):
    pc1, pc2, pc3 = st.columns(3)
    with pc1:
        target_date = st.date_input(
            "📆 Date à analyser",
            value=date.today() + timedelta(days=1),
            min_value=date.today(),
        )
    with pc2:
        start_hour = st.number_input(
            "🕗 Début de plage (h)", min_value=0, max_value=22, value=DEFAULT_START_HOUR
        )
    with pc3:
        end_hour = st.number_input(
            "🕖 Fin de plage (h)", min_value=1, max_value=23, value=DEFAULT_END_HOUR
        )

if int(end_hour) <= int(start_hour):
    st.error("⛔ L'heure de fin doit être strictement supérieure à l'heure de début.")
    st.stop()

n_slots = int(end_hour) - int(start_hour)
st.caption(
    f"**Plage :** {int(start_hour):02d}:00 → {int(end_hour):02d}:00 &nbsp;|&nbsp; "
    f"**{n_slots} créneaux** d'1h &nbsp;|&nbsp; "
    f"**{target_date.strftime('%A %d %B %Y')}**"
)
st.divider()

# ── Saisie des deux utilisateurs ──────────────────────────────────────────────
DEMO_EVENTS = {
    "A": [(9, 10), (11, 13), (14, 16), (17, 18)],
    "B": [(8, 9),  (10, 12), (15, 17)],
}

def user_panel(col, key: str, card_class: str, default_name: str):
    """Affiche le panneau de saisie d'un utilisateur et retourne (name, events_raw, mode)."""
    with col:
        st.markdown(
            f'<div class="user-card {card_class}">'
            f'<h3>{default_name}</h3>'
            f'<p>Importez votre agenda ou saisissez vos événements.</p>'
            f'</div>',
            unsafe_allow_html=True,
        )

        name = st.text_input("Prénom / Nom", value=default_name, key=f"name_{key}")

        mode = st.radio(
            "Mode de saisie",
            options=["📎 Fichier .ics", "✏️ Saisie manuelle", "🎭 Démo"],
            key=f"mode_{key}",
            horizontal=True,
        )

        # ── Mode .ics ──────────────────────────────────────────────────────────
        if mode == "📎 Fichier .ics":
            uploaded = st.file_uploader(
                "Glissez votre fichier .ics ici",
                type=["ics"],
                key=f"ics_{key}",
                help="Format standard RFC 5545 — exportable depuis Google Calendar, Outlook, Apple Calendar…",
            )
            if uploaded:
                try:
                    raw_bytes = uploaded.read()
                    events = parse_ics_file(raw_bytes, target_date)
                    st.success(f"✅ {len(events)} événement(s) importé(s) pour le {target_date}")
                    return name, events, "ics"
                except Exception as exc:
                    st.error(f"❌ Erreur lecture ICS : {exc}")
            return name, [], "ics"

        # ── Mode manuel ────────────────────────────────────────────────────────
        elif mode == "✏️ Saisie manuelle":
            sess_key = f"manual_{key}"
            if sess_key not in st.session_state:
                st.session_state[sess_key] = []

            st.caption("Ajoutez vos plages **occupées** :")
            mc1, mc2, mc3 = st.columns([2, 2, 1])
            with mc1:
                ms = st.selectbox(
                    "De", [f"{h:02d}:00" for h in range(0, 24)],
                    index=9, key=f"ms_{key}"
                )
            with mc2:
                me = st.selectbox(
                    "À",  [f"{h:02d}:00" for h in range(1, 25)],
                    index=1, key=f"me_{key}"
                )
            with mc3:
                st.markdown("<br>", unsafe_allow_html=True)
                if st.button("➕ Ajouter", key=f"add_{key}", use_container_width=True):
                    sh, eh = int(ms[:2]), int(me[:2])
                    if eh > sh:
                        st.session_state[sess_key].append((sh, eh))
                    else:
                        st.warning("L'heure de fin doit être après l'heure de début.")

            manual_list = st.session_state[sess_key]
            if manual_list:
                st.caption(f"Plages enregistrées ({len(manual_list)}) :")
                for idx, (s, e) in enumerate(manual_list):
                    rc1, rc2 = st.columns([5, 1])
                    with rc1:
                        st.markdown(
                            f'<div class="slot slot-busy" style="margin:2px 0">'
                            f'🔴 &nbsp;{s:02d}:00 → {e:02d}:00</div>',
                            unsafe_allow_html=True,
                        )
                    with rc2:
                        if st.button("🗑️", key=f"del_{key}_{idx}", help="Supprimer"):
                            st.session_state[sess_key].pop(idx)
                            st.rerun()

            events = manual_to_events(manual_list, target_date)
            return name, events, "manual"

        # ── Mode démo ─────────────────────────────────────────────────────────
        else:
            demo = DEMO_EVENTS[key]
            st.info(
                "**Événements de démo :** "
                + "  ·  ".join([f"{s:02d}h–{e:02d}h" for s, e in demo])
            )
            events = manual_to_events(demo, target_date)
            return name, events, "demo"


col_a, col_b = st.columns(2)
name_a, events_a, mode_a = user_panel(col_a, "A", "user-a", "Utilisateur A")
name_b, events_b, mode_b = user_panel(col_b, "B", "user-b", "Utilisateur B")

st.divider()

# ── Bouton d'analyse ──────────────────────────────────────────────────────────
btn_col, _ = st.columns([1, 3])
with btn_col:
    analyse = st.button(
        "🔍 Analyser les disponibilités",
        type="primary",
        use_container_width=True,
    )

# ── Résultats ─────────────────────────────────────────────────────────────────
if analyse:
    slots_a = events_to_slots(events_a, target_date, int(start_hour), int(end_hour))
    slots_b = events_to_slots(events_b, target_date, int(start_hour), int(end_hour))
    common  = find_common_free(slots_a, slots_b)

    st.markdown(f"## 📊 Résultats — {target_date.strftime('%A %d %B %Y')}")

    # Légende
    st.markdown("""
    <div class="legend">
      <span><span class="leg-dot" style="background:#ff4d4d"></span>Occupé</span>
      <span><span class="leg-dot" style="background:#2ec27e"></span>Libre</span>
      <span><span class="leg-dot" style="background:#11998e"></span>Créneau commun ✅</span>
    </div>
    """, unsafe_allow_html=True)

    # Vue côte à côte
    res_a, res_b = st.columns(2)
    with res_a:
        st.markdown(
            render_slot_column(slots_a, int(start_hour), name_a, "user-a"),
            unsafe_allow_html=True,
        )
    with res_b:
        st.markdown(
            render_slot_column(slots_b, int(start_hour), name_b, "user-b"),
            unsafe_allow_html=True,
        )

    st.divider()

    # Créneaux communs
    plural = "s" if len(common) > 1 else ""
    st.markdown(f"### ✅ Créneau{plural} libre{plural} commun{plural} — {len(common)} trouvé{plural}")
    st.markdown(render_common_slots(common, int(start_hour)), unsafe_allow_html=True)

    # Statistiques
    occ_a = sum(slots_a)
    occ_b = sum(slots_b)
    st.markdown(
        f"<div class='stats-bar'>"
        f"<b>{name_a}</b> : {occ_a} occupé(s) / {n_slots - occ_a} libre(s) &nbsp;·&nbsp; "
        f"<b>{name_b}</b> : {occ_b} occupé(s) / {n_slots - occ_b} libre(s) &nbsp;·&nbsp; "
        f"<b>{len(common)} créneau(x) commun(x)</b>"
        f"</div>",
        unsafe_allow_html=True,
    )

# ── Footer ────────────────────────────────────────────────────────────────────
st.divider()
st.markdown(
    "<p style='text-align:center;color:#bbb;font-size:.78rem'>"
    "CalendarSync &nbsp;·&nbsp; Formats supportés : .ics RFC 5545 "
    "(Google Calendar, Outlook, Apple Calendar) &nbsp;·&nbsp; "
    "Récurrences gérées via <code>recurring-ical-events</code>"
    "</p>",
    unsafe_allow_html=True,
)
