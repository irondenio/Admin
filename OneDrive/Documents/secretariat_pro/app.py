import streamlit as st
import pandas as pd
import plotly.express as px
import numpy as np
import os
from pathlib import Path
from ui.page_agenda import render_agenda
from ui.page_appels import render_appels
from ui.page_documents import render_documents
from ui.page_resolutions import render_resolutions
from ui.page_contact import render_contact



from core.io import load_workbook
from core.kpi import kpi_documents_entrants, kpi_appels, kpi_agenda, kpi_resolutions

st.set_page_config(page_title="Secrétariat Pro", layout="wide")

st.title("Secrétariat Pro — Documents, Appels, Agenda DG, Résolutions")

# ---- Source Excel: default + upload
st.sidebar.header("Source de données")

DEFAULT_PATH = os.path.join("data", "secretariat_pro_source.xlsx")

uploaded = st.sidebar.file_uploader(
    "Charger votre fichier Excel (même structure)",
    type=["xlsx"]
)


st.sidebar.divider()
st.sidebar.markdown("### Modèle Excel")
model_bytes = Path(DEFAULT_PATH).read_bytes()
st.sidebar.download_button(
    label="Télécharger le modèle Excel",
    data=model_bytes,
    file_name="secretariat_pro_source.xlsx",
    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
)


# Sélection source
source = uploaded if uploaded is not None else DEFAULT_PATH

# Chargement + contrôle
try:
    data = load_workbook(source)
    if uploaded is None:
        st.sidebar.success("Source utilisée : fichier par défaut")
    else:
        st.sidebar.success("Source utilisée : fichier uploadé")
except Exception as e:
    st.error(f"Impossible de charger le fichier : {e}")
    st.info("Vérifie les onglets et colonnes exigés (structure identique au modèle).")
    st.stop()
# ---- Navigation
pages = ["Dashboard KPI", "Documents", "Appels", "Agenda DG", "Résolutions"]
page = st.sidebar.radio("Navigation", pages)

docs_in = data["documents_entrants"]
docs_out = data["documents_sortants"]
calls = data["appels"]
agenda = data["agenda"]
res = data["resolutions"]

if page == "Dashboard KPI":
    st.subheader("KPIs de pilotage")

    # --- KPIs (cartes)
    k1 = kpi_documents_entrants(docs_in)
    k2 = kpi_appels(calls)
    k3 = kpi_agenda(agenda)
    k4 = kpi_resolutions(res)

    page == "Agenda DG",
    render_agenda(agenda)

    page == "Appels",
    render_appels(calls)

    page == "Documents",
    render_documents(docs_in, docs_out)

    page == "Résolutions",
    render_resolutions(res)

    pages = ["Dashboard KPI", "Documents", "Appels", "Agenda DG", "Résolutions", "Contact"]
    page = st.sidebar.radio("Navigation", pages)

    page == "Contact",
    render_contact()





    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.markdown("**Documents entrants**")
        for k, v in k1.items():
            st.metric(k, "—" if v is None else (round(v, 2) if isinstance(v, float) else v))
    with col2:
        st.markdown("**Appels**")
        for k, v in k2.items():
            st.metric(k, "—" if v is None else (round(v, 2) if isinstance(v, float) else v))
    with col3:
        st.markdown("**Agenda DG**")
        for k, v in k3.items():
            st.metric(k, "—" if v is None else (round(v, 2) if isinstance(v, float) else v))
    with col4:
        st.markdown("**Résolutions**")
        for k, v in k4.items():
            st.metric(k, "—" if v is None else (round(v, 2) if isinstance(v, float) else v))

    st.divider()
    st.subheader("Visualisations KPI")

    # -------------------------
    # 1) DOCUMENTS ENTRANTS
    # -------------------------
    d = docs_in.copy()
    d["date_reception"] = pd.to_datetime(d.get("date_reception"), errors="coerce")
    d["date_echeance"] = pd.to_datetime(d.get("date_echeance"), errors="coerce")
    d["date_traitement"] = pd.to_datetime(d.get("date_traitement"), errors="coerce")

    c1, c2 = st.columns(2)

    with c1:
        st.markdown("**Backlog par statut (documents entrants)**")
        status_counts = (
            d["statut"].fillna("Inconnu").astype(str)
            .value_counts().rename_axis("statut").reset_index(name="volume")
        )
        fig = px.bar(status_counts, x="statut", y="volume")
        st.plotly_chart(fig, use_container_width=True)

    with c2:
        st.markdown("**Répartition par priorité (documents entrants)**")
        prio_counts = (
            d["priorite"].fillna("Inconnu").astype(str)
            .value_counts().rename_axis("priorite").reset_index(name="volume")
        )
        fig = px.pie(prio_counts, names="priorite", values="volume", hole=0.45)
        st.plotly_chart(fig, use_container_width=True)

    # Entrants par jour (tendance)
    st.markdown("**Charge entrante dans le temps (documents reçus)**")
    daily_in = (
        d.dropna(subset=["date_reception"])
         .assign(jour=d["date_reception"].dt.date)
         .groupby("jour", as_index=False).size()
         .rename(columns={"size": "volume"})
    )
    if len(daily_in) >= 2:
        fig = px.line(daily_in, x="jour", y="volume", markers=True)
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("Pas assez de dates de réception pour tracer une tendance (minimum 2 points).")

    # Respect des échéances (à l'heure vs en retard) - si données disponibles
    st.markdown("**Respect des échéances (documents traités)**")
    mask = d["date_traitement"].notna() & d["date_echeance"].notna()
    if mask.any():
        tmp = d.loc[mask].copy()
        tmp["respect"] = np.where(tmp["date_traitement"] <= tmp["date_echeance"], "À l'heure", "En retard")
        respect_counts = tmp["respect"].value_counts().rename_axis("statut").reset_index(name="volume")
        fig = px.bar(respect_counts, x="statut", y="volume")
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("Renseigne date_traitement et date_echeance pour activer ce graphique.")

    st.divider()

    # -------------------------
    # 2) APPELS
    # -------------------------
    a = calls.copy()
    a["date_heure"] = pd.to_datetime(a.get("date_heure"), errors="coerce")
    a["jour"] = a["date_heure"].dt.date

    c1, c2, c3 = st.columns(3)
    with c1:
        st.markdown("**Entrants vs Sortants (appels)**")
        sens_counts = (
            a["sens"].fillna("Inconnu").astype(str)
            .value_counts().rename_axis("sens").reset_index(name="volume")
        )
        fig = px.bar(sens_counts, x="sens", y="volume")
        st.plotly_chart(fig, use_container_width=True)

    with c2:
        st.markdown("**Urgence des appels**")
        urg_counts = (
            a["urgence"].fillna("Inconnu").astype(str)
            .value_counts().rename_axis("urgence").reset_index(name="volume")
        )
        fig = px.bar(urg_counts, x="urgence", y="volume")
        st.plotly_chart(fig, use_container_width=True)

    with c3:
        st.markdown("**Statut (Ouvert / Clos)**")
        st_counts = (
            a["statut"].fillna("Inconnu").astype(str)
            .value_counts().rename_axis("statut").reset_index(name="volume")
        )
        fig = px.pie(st_counts, names="statut", values="volume", hole=0.45)
        st.plotly_chart(fig, use_container_width=True)

    st.markdown("**Volume d’appels dans le temps**")
    daily_calls = (
        a.dropna(subset=["jour"])
         .groupby("jour", as_index=False).size()
         .rename(columns={"size": "volume"})
    )
    if len(daily_calls) >= 2:
        fig = px.line(daily_calls, x="jour", y="volume", markers=True)
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("Pas assez de dates pour tracer une tendance des appels.")

    st.divider()

    # -------------------------
    # 3) AGENDA DG
    # -------------------------
    g = agenda.copy()
    g["date_debut"] = pd.to_datetime(g.get("date_debut"), errors="coerce")
    g["jour"] = g["date_debut"].dt.date

    c1, c2, c3 = st.columns(3)
    with c1:
        st.markdown("**Statut des événements**")
        ev_counts = (
            g["statut"].fillna("Inconnu").astype(str)
            .value_counts().rename_axis("statut").reset_index(name="volume")
        )
        fig = px.bar(ev_counts, x="statut", y="volume")
        st.plotly_chart(fig, use_container_width=True)

    with c2:
        st.markdown("**Interne vs Externe**")
        typ_counts = (
            g["type"].fillna("Inconnu").astype(str)
            .value_counts().rename_axis("type").reset_index(name="volume")
        )
        fig = px.pie(typ_counts, names="type", values="volume", hole=0.45)
        st.plotly_chart(fig, use_container_width=True)

    with c3:
        st.markdown("**Priorité des événements**")
        p_counts = (
            g["priorite"].fillna("Inconnu").astype(str)
            .value_counts().rename_axis("priorite").reset_index(name="volume")
        )
        fig = px.bar(p_counts, x="priorite", y="volume")
        st.plotly_chart(fig, use_container_width=True)

    st.markdown("**Événements dans le temps**")
    daily_evt = (
        g.dropna(subset=["jour"])
         .groupby("jour", as_index=False).size()
         .rename(columns={"size": "volume"})
    )
    if len(daily_evt) >= 2:
        fig = px.line(daily_evt, x="jour", y="volume", markers=True)
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("Pas assez de dates pour tracer une tendance agenda.")

    st.divider()

    # -------------------------
    # 4) RÉSOLUTIONS
    # -------------------------
    r = res.copy()
    r["date_echeance"] = pd.to_datetime(r.get("date_echeance"), errors="coerce")
    today = pd.Timestamp(datetime.now().date())

    c1, c2 = st.columns(2)
    with c1:
        st.markdown("**Statut des résolutions**")
        rs_counts = (
            r["statut"].fillna("Inconnu").astype(str)
            .value_counts().rename_axis("statut").reset_index(name="volume")
        )
        fig = px.bar(rs_counts, x="statut", y="volume")
        st.plotly_chart(fig, use_container_width=True)

    with c2:
        st.markdown("**Overdue vs Non overdue**")
        tmp = r.copy()
        tmp["overdue"] = np.where(
            tmp["date_echeance"].notna() & (tmp["date_echeance"] < today) & (tmp["statut"].astype(str).str.lower() != "terminé"),
            "Overdue",
            "Non overdue"
        )
        od_counts = tmp["overdue"].value_counts().rename_axis("etat").reset_index(name="volume")
        fig = px.pie(od_counts, names="etat", values="volume", hole=0.45)
        st.plotly_chart(fig, use_container_width=True)

    st.markdown("**Avancement moyen (%) par responsable**")
    tmp = r.copy()
    tmp["avancement_pct"] = pd.to_numeric(tmp.get("avancement_pct"), errors="coerce")
    by_owner = (
        tmp.dropna(subset=["responsable"])
           .groupby("responsable", as_index=False)["avancement_pct"]
           .mean()
           .sort_values("avancement_pct", ascending=False)
    )
    if len(by_owner):
        fig = px.bar(by_owner, x="responsable", y="avancement_pct")
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("Renseigne la colonne responsable pour activer ce graphique.")

    st.markdown("**Échéances à venir (timeline)**")
    timeline = r.dropna(subset=["date_echeance"]).copy()
    if len(timeline):
        # points par date d'échéance
        timeline["date_echeance"] = timeline["date_echeance"].dt.date
        fig = px.scatter(timeline, x="date_echeance", y="statut", hover_data=["id_resolution", "responsable", "priorite"])
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("Renseigne date_echeance pour visualiser les échéances.")
