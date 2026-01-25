import streamlit as st
import pandas as pd
import plotly.express as px


def _norm_str(s: pd.Series) -> pd.Series:
    return s.fillna("").astype(str).str.strip()


def render_appels(appels: pd.DataFrame):
    st.header("📞 Gestion des appels")

    if appels is None or appels.empty:
        st.warning("Aucune donnée d'appels disponible.")
        return

    df = appels.copy()

    # ---------------------------
    # Normalisation / parsing
    # ---------------------------
    df["date_heure"] = pd.to_datetime(df.get("date_heure"), errors="coerce")
    df["jour"] = df["date_heure"].dt.date

    for col in ["sens", "urgence", "statut", "motif", "interlocuteur", "transmis_a"]:
        if col in df.columns:
            df[col] = _norm_str(df[col])

    # ---------------------------
    # KPIs
    # ---------------------------
    total = len(df)
    entrants = (df["sens"].str.lower() == "entrant").sum() if "sens" in df.columns else 0
    sortants = (df["sens"].str.lower() == "sortant").sum() if "sens" in df.columns else 0
    clos = (df["statut"].str.lower() == "clos").sum() if "statut" in df.columns else 0
    urgents = df["urgence"].str.lower().isin(["haute", "critique"]).sum() if "urgence" in df.columns else 0

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Volume appels", total)
    c2.metric("Entrants", int(entrants))
    c3.metric("Sortants", int(sortants))
    c4.metric("Taux clos (%)", round((clos / total * 100), 2) if total else 0)

    st.caption(
        f"Taux urgent: {round((urgents / total * 100), 2) if total else 0}%"
    )

    st.divider()

    # ---------------------------
    # Formulaire d’ajout (optionnel)
    # ---------------------------
    with st.expander("➕ Enregistrer un nouvel appel (session)"):
        with st.form("form_add_call", clear_on_submit=True):
            colf1, colf2, colf3 = st.columns(3)
            with colf1:
                sens = st.selectbox("Sens", ["Entrant", "Sortant"])
            with colf2:
                urgence = st.selectbox("Urgence", ["Basse", "Moyenne", "Haute", "Critique"])
            with colf3:
                statut = st.selectbox("Statut", ["Ouvert", "Clos"])

            colf4, colf5 = st.columns(2)
            with colf4:
                interlocuteur = st.text_input("Interlocuteur")
            with colf5:
                telephone = st.text_input("Téléphone")

            motif = st.text_input("Motif")
            transmis_a = st.text_input("Transmis à")
            action = st.text_input("Action / Suite à donner")
            date_rappel = st.text_input("Date rappel (YYYY-MM-DD) - optionnel")
            notes = st.text_area("Notes")

            submitted = st.form_submit_button("Ajouter")

        if submitted:
            # Stockage en session (non persistant). Pour persistance, prévoir export Excel/DB.
            if "appels_session" not in st.session_state:
                st.session_state["appels_session"] = pd.DataFrame(columns=df.columns)

            new_id = f"CALL-{(total + len(st.session_state['appels_session']) + 1):04d}"
            new_row = {
                "id_appel": new_id,
                "date_heure": pd.Timestamp.now(),
                "sens": sens,
                "interlocuteur": interlocuteur,
                "telephone": telephone,
                "motif": motif,
                "urgence": urgence,
                "transmis_a": transmis_a,
                "action": action,
                "date_rappel": date_rappel,
                "statut": statut,
                "notes": notes,
            }

            st.session_state["appels_session"] = pd.concat(
                [st.session_state["appels_session"], pd.DataFrame([new_row])],
                ignore_index=True
            )
            st.success("Appel ajouté (session).")

    # Fusion session + Excel (si existe)
    if "appels_session" in st.session_state and not st.session_state["appels_session"].empty:
        df2 = st.session_state["appels_session"].copy()
        df2["date_heure"] = pd.to_datetime(df2.get("date_heure"), errors="coerce")
        df2["jour"] = df2["date_heure"].dt.date
        df = pd.concat([df, df2], ignore_index=True)

    # ---------------------------
    # Filtres
    # ---------------------------
    st.subheader("Filtres")

    col1, col2, col3, col4 = st.columns(4)

    with col1:
        min_d = df["jour"].min()
        max_d = df["jour"].max()
        if pd.isna(min_d) or pd.isna(max_d):
            date_range = None
            st.info("Dates d'appels manquantes : filtres date indisponibles.")
        else:
            date_range = st.date_input(
                "Période",
                value=(min_d, max_d),
                min_value=min_d,
                max_value=max_d
            )

    with col2:
        sens_sel = st.multiselect(
            "Sens",
            sorted(df["sens"].dropna().unique()),
            default=sorted(df["sens"].dropna().unique())
        )

    with col3:
        statut_sel = st.multiselect(
            "Statut",
            sorted(df["statut"].dropna().unique()),
            default=sorted(df["statut"].dropna().unique())
        )

    with col4:
        urgence_sel = st.multiselect(
            "Urgence",
            sorted(df["urgence"].dropna().unique()),
            default=sorted(df["urgence"].dropna().unique())
        )

    # Filtre texte (interlocuteur/motif)
    q = st.text_input("Recherche (interlocuteur, motif, transmis à)")

    dff = df.copy()

    if date_range and isinstance(date_range, tuple):
        dff = dff[(dff["jour"] >= date_range[0]) & (dff["jour"] <= date_range[1])]

    if sens_sel:
        dff = dff[dff["sens"].isin(sens_sel)]
    if statut_sel:
        dff = dff[dff["statut"].isin(statut_sel)]
    if urgence_sel:
        dff = dff[dff["urgence"].isin(urgence_sel)]

    if q:
        ql = q.lower()
        mask = (
            dff["interlocuteur"].astype(str).str.lower().str.contains(ql, na=False) |
            dff["motif"].astype(str).str.lower().str.contains(ql, na=False) |
            dff["transmis_a"].astype(str).str.lower().str.contains(ql, na=False)
        )
        dff = dff[mask]

    st.divider()

    # ---------------------------
    # Graphiques significatifs
    # ---------------------------
    st.subheader("Analyses visuelles")

    c1, c2, c3 = st.columns(3)

    with c1:
        st.markdown("**Entrants vs Sortants**")
        sens_counts = (
            dff["sens"].value_counts()
            .rename_axis("sens")
            .reset_index(name="volume")
        )
        fig = px.bar(sens_counts, x="sens", y="volume")
        st.plotly_chart(fig, use_container_width=True)

    with c2:
        st.markdown("**Urgence**")
        urg_counts = (
            dff["urgence"].value_counts()
            .rename_axis("urgence")
            .reset_index(name="volume")
        )
        fig = px.bar(urg_counts, x="urgence", y="volume")
        st.plotly_chart(fig, use_container_width=True)

    with c3:
        st.markdown("**Statut**")
        st_counts = (
            dff["statut"].value_counts()
            .rename_axis("statut")
            .reset_index(name="volume")
        )
        fig = px.pie(st_counts, names="statut", values="volume", hole=0.45)
        st.plotly_chart(fig, use_container_width=True)

    st.markdown("**Volume d’appels dans le temps**")
    daily = (
        dff.dropna(subset=["jour"])
        .groupby("jour", as_index=False)
        .size()
        .rename(columns={"size": "volume"})
    )
    if len(daily) >= 2:
        fig = px.line(daily, x="jour", y="volume", markers=True)
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("Pas assez de points pour une tendance temporelle.")

    st.markdown("**Top 10 motifs**")
    top_motifs = (
        dff["motif"].replace("", "Non renseigné").value_counts().head(10)
        .rename_axis("motif").reset_index(name="volume")
    )
    fig = px.bar(top_motifs, x="motif", y="volume")
    st.plotly_chart(fig, use_container_width=True)

    st.divider()

    # ---------------------------
    # Table
    # ---------------------------
    st.subheader("Journal des appels (détaillé)")

    cols_display = [
        "id_appel", "date_heure", "sens", "interlocuteur", "telephone",
        "motif", "urgence", "transmis_a", "action", "date_rappel", "statut", "notes"
    ]
    cols_display = [c for c in cols_display if c in dff.columns]

    st.dataframe(
        dff[cols_display].sort_values(["date_heure"], ascending=False),
        use_container_width=True
    )
