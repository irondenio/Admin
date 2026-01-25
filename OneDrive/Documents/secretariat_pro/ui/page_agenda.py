import streamlit as st
import pandas as pd
import plotly.express as px
from datetime import datetime


def render_agenda(agenda: pd.DataFrame):
    st.header("📅 Agenda du Directeur Général")

    if agenda.empty:
        st.warning("Aucune donnée agenda disponible.")
        return

    df = agenda.copy()

    # ---------------------------
    # Préparation des données
    # ---------------------------
    df["date_debut"] = pd.to_datetime(df["date_debut"], errors="coerce")
    df["date_fin"] = pd.to_datetime(df["date_fin"], errors="coerce")

    df["jour"] = df["date_debut"].dt.date

    # Calcul durée (en heures) si possible
    def calc_duration(row):
        try:
            start = pd.to_datetime(f"{row['date_debut'].date()} {row['heure_debut']}")
            end = pd.to_datetime(f"{row['date_fin'].date()} {row['heure_fin']}")
            return (end - start).total_seconds() / 3600
        except Exception:
            return None

    df["duree_heures"] = df.apply(calc_duration, axis=1)

    # ---------------------------
    # KPIs AGENDA
    # ---------------------------
    col1, col2, col3, col4 = st.columns(4)

    with col1:
        st.metric("Événements", len(df))

    with col2:
        st.metric(
            "Confirmés",
            int((df["statut"].str.lower() == "confirmé").sum())
        )

    with col3:
        st.metric(
            "Reportés / Annulés",
            int(df["statut"].str.lower().isin(["reporté", "annulé"]).sum())
        )

    with col4:
        total_hours = df["duree_heures"].dropna().sum()
        st.metric(
            "Charge horaire (h)",
            round(total_hours, 1) if total_hours else "—"
        )

    st.divider()

    # ---------------------------
    # FILTRES
    # ---------------------------
    st.subheader("Filtres")

    colf1, colf2, colf3, colf4 = st.columns(4)

    with colf1:
        date_min = df["jour"].min()
        date_max = df["jour"].max()
        date_range = st.date_input(
            "Période",
            value=(date_min, date_max),
            min_value=date_min,
            max_value=date_max
        )

    with colf2:
        statut_sel = st.multiselect(
            "Statut",
            sorted(df["statut"].dropna().unique()),
            default=sorted(df["statut"].dropna().unique())
        )

    with colf3:
        type_sel = st.multiselect(
            "Type",
            sorted(df["type"].dropna().unique()),
            default=sorted(df["type"].dropna().unique())
        )

    with colf4:
        priorite_sel = st.multiselect(
            "Priorité",
            sorted(df["priorite"].dropna().unique()),
            default=sorted(df["priorite"].dropna().unique())
        )

    # Application filtres
    if isinstance(date_range, tuple):
        df = df[(df["jour"] >= date_range[0]) & (df["jour"] <= date_range[1])]

    df = df[
        df["statut"].isin(statut_sel)
        & df["type"].isin(type_sel)
        & df["priorite"].isin(priorite_sel)
    ]

    st.divider()

    # ---------------------------
    # GRAPHIQUES
    # ---------------------------
    st.subheader("Analyses visuelles")

    c1, c2 = st.columns(2)

    with c1:
        st.markdown("**Statut des événements**")
        stat_count = (
            df["statut"]
            .value_counts()
            .rename_axis("statut")
            .reset_index(name="volume")
        )
        fig = px.bar(stat_count, x="statut", y="volume")
        st.plotly_chart(fig, use_container_width=True)

    with c2:
        st.markdown("**Interne vs Externe**")
        type_count = (
            df["type"]
            .value_counts()
            .rename_axis("type")
            .reset_index(name="volume")
        )
        fig = px.pie(type_count, names="type", values="volume", hole=0.45)
        st.plotly_chart(fig, use_container_width=True)

    st.markdown("**Événements dans le temps**")
    daily_evt = (
        df.groupby("jour", as_index=False)
        .size()
        .rename(columns={"size": "volume"})
    )

    if len(daily_evt) >= 2:
        fig = px.line(daily_evt, x="jour", y="volume", markers=True)
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("Pas assez de données pour tracer une tendance temporelle.")

    st.divider()

    # ---------------------------
    # TABLE AGENDA
    # ---------------------------
    st.subheader("Planning détaillé")

    display_cols = [
        "date_debut", "heure_debut",
        "date_fin", "heure_fin",
        "titre", "lieu",
        "type", "priorite", "statut",
        "organisateur", "participants",
        "duree_heures"
    ]

    existing_cols = [c for c in display_cols if c in df.columns]

    st.dataframe(
        df[existing_cols].sort_values(["date_debut", "heure_debut"]),
        use_container_width=True
    )
