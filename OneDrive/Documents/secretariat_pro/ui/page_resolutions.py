import streamlit as st
import pandas as pd
import plotly.express as px
from io import BytesIO
import numpy as np
from datetime import datetime


def _norm_str(s: pd.Series) -> pd.Series:
    return s.fillna("").astype(str).str.strip()


def _to_excel_bytes(df: pd.DataFrame, sheet_name: str = "resolutions_filtre") -> bytes:
    output = BytesIO()
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        df.to_excel(writer, sheet_name=sheet_name[:31], index=False)
    return output.getvalue()


def render_resolutions(resolutions: pd.DataFrame):
    st.header("✅ Suivi des résolutions")

    if resolutions is None or resolutions.empty:
        st.warning("Aucune résolution disponible.")
        return

    df = resolutions.copy()

    # ---------------------------
    # Normalisation / parsing
    # ---------------------------
    for col in ["instance", "titre", "responsable", "co_responsables", "priorite", "statut"]:
        if col in df.columns:
            df[col] = _norm_str(df[col])

    df["date_decision"] = pd.to_datetime(df.get("date_decision"), errors="coerce")
    df["date_echeance"] = pd.to_datetime(df.get("date_echeance"), errors="coerce")
    df["date_prochaine_action"] = pd.to_datetime(df.get("date_prochaine_action"), errors="coerce")

    df["jour_decision"] = df["date_decision"].dt.date
    df["jour_echeance"] = df["date_echeance"].dt.date

    df["avancement_pct"] = pd.to_numeric(df.get("avancement_pct"), errors="coerce")

    today = pd.Timestamp(datetime.now().date())

    # Overdue (échéance passée + non terminé)
    df["overdue"] = np.where(
        df["date_echeance"].notna()
        & (df["date_echeance"] < today)
        & (df["statut"].str.lower() != "terminé"),
        "Overdue",
        "Non overdue"
    )

    # ---------------------------
    # KPIs
    # ---------------------------
    total = len(df)
    termine = (df["statut"].str.lower() == "terminé").sum()
    a_risque = (df["statut"].str.lower() == "à risque").sum()
    actifs = df["statut"].str.lower().isin(["à faire", "en cours", "à risque"]).sum()
    overdue = (df["overdue"] == "Overdue").sum()

    av_mean = float(df["avancement_pct"].dropna().mean()) if df["avancement_pct"].notna().any() else None

    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Résolutions (total)", total)
    c2.metric("Actives", int(actifs))
    c3.metric("Terminées", int(termine))
    c4.metric("À risque", int(a_risque))
    c5.metric("Overdue", int(overdue))

    st.caption(f"Avancement moyen: {'—' if av_mean is None else round(av_mean, 2)}%")

    st.divider()

    # ---------------------------
    # Formulaire ajout (session) - optionnel
    # ---------------------------
    with st.expander("➕ Ajouter une résolution (session)"):
        with st.form("form_add_resolution", clear_on_submit=True):
            colf1, colf2, colf3 = st.columns(3)
            with colf1:
                instance = st.text_input("Instance (ex: CODIR, CA)")
            with colf2:
                priorite = st.selectbox("Priorité", ["Basse", "Moyenne", "Haute", "Critique"])
            with colf3:
                statut = st.selectbox("Statut", ["À faire", "En cours", "À risque", "Terminé", "Suspendu"])

            titre = st.text_input("Titre")
            description = st.text_area("Description")
            responsable = st.text_input("Responsable")
            co_resp = st.text_input("Co-responsables (séparés par ;)")

            colf4, colf5 = st.columns(2)
            with colf4:
                date_decision = st.date_input("Date décision", value=datetime.now().date())
            with colf5:
                date_echeance = st.date_input("Date échéance", value=datetime.now().date())

            avancement = st.number_input("Avancement (%)", min_value=0, max_value=100, value=0, step=5)

            risques = st.text_input("Risques / blocages")
            prochaine_action = st.text_input("Prochaine action")
            date_prochaine_action = st.date_input("Date prochaine action", value=datetime.now().date())

            submitted = st.form_submit_button("Ajouter")

        if submitted:
            if "resolutions_session" not in st.session_state:
                st.session_state["resolutions_session"] = pd.DataFrame(columns=df.columns)

            new_id = f"RES-{(total + len(st.session_state['resolutions_session']) + 1):04d}"

            new_row = {
                "id_resolution": new_id,
                "date_decision": pd.to_datetime(date_decision),
                "instance": instance,
                "titre": titre,
                "description": description,
                "responsable": responsable,
                "co_responsables": co_resp,
                "priorite": priorite,
                "date_echeance": pd.to_datetime(date_echeance),
                "avancement_pct": avancement,
                "statut": statut,
                "risques_blocages": risques,
                "prochaine_action": prochaine_action,
                "date_prochaine_action": pd.to_datetime(date_prochaine_action),
                "preuves_liens": "",
                "commentaires": ""
            }

            st.session_state["resolutions_session"] = pd.concat(
                [st.session_state["resolutions_session"], pd.DataFrame([new_row])],
                ignore_index=True
            )
            st.success("Résolution ajoutée (session).")

    # Fusion session + Excel
    if "resolutions_session" in st.session_state and not st.session_state["resolutions_session"].empty:
        df_s = st.session_state["resolutions_session"].copy()
        for c in ["date_decision", "date_echeance", "date_prochaine_action"]:
            df_s[c] = pd.to_datetime(df_s.get(c), errors="coerce")
        df_s["avancement_pct"] = pd.to_numeric(df_s.get("avancement_pct"), errors="coerce")
        df = pd.concat([df, df_s], ignore_index=True)

        # recalcul overdue après fusion
        df["overdue"] = np.where(
            df["date_echeance"].notna()
            & (df["date_echeance"] < today)
            & (df["statut"].astype(str).str.lower() != "terminé"),
            "Overdue",
            "Non overdue"
        )

    st.divider()

    # ---------------------------
    # Filtres
    # ---------------------------
    st.subheader("Filtres")

    col1, col2, col3, col4 = st.columns(4)

    with col1:
        min_d = df["jour_echeance"].min()
        max_d = df["jour_echeance"].max()
        if pd.isna(min_d) or pd.isna(max_d):
            date_range = None
            st.info("Dates d'échéance manquantes : filtre période indisponible.")
        else:
            date_range = st.date_input(
                "Période (échéance)",
                value=(min_d, max_d),
                min_value=min_d,
                max_value=max_d
            )

    with col2:
        statut_sel = st.multiselect(
            "Statut",
            sorted(df["statut"].replace("", "Non renseigné").unique()),
            default=sorted(df["statut"].replace("", "Non renseigné").unique())
        )

    with col3:
        priorite_sel = st.multiselect(
            "Priorité",
            sorted(df["priorite"].replace("", "Non renseigné").unique()),
            default=sorted(df["priorite"].replace("", "Non renseigné").unique())
        )

    with col4:
        responsables = sorted(df["responsable"].replace("", "Non renseigné").unique())
        responsable_sel = st.multiselect("Responsable", responsables, default=responsables)

    q = st.text_input("Recherche (titre, description, instance, risques, prochaine action)")

    dff = df.copy()
    dff["statut"] = dff["statut"].replace("", "Non renseigné")
    dff["priorite"] = dff["priorite"].replace("", "Non renseigné")
    dff["responsable"] = dff["responsable"].replace("", "Non renseigné")

    if date_range and isinstance(date_range, tuple):
        dff = dff[(dff["jour_echeance"] >= date_range[0]) & (dff["jour_echeance"] <= date_range[1])]

    if statut_sel:
        dff = dff[dff["statut"].isin(statut_sel)]
    if priorite_sel:
        dff = dff[dff["priorite"].isin(priorite_sel)]
    if responsable_sel:
        dff = dff[dff["responsable"].isin(responsable_sel)]

    if q:
        ql = q.lower()
        mask = (
            dff["titre"].astype(str).str.lower().str.contains(ql, na=False) |
            dff["description"].astype(str).str.lower().str.contains(ql, na=False) |
            dff["instance"].astype(str).str.lower().str.contains(ql, na=False) |
            dff["risques_blocages"].astype(str).str.lower().str.contains(ql, na=False) |
            dff["prochaine_action"].astype(str).str.lower().str.contains(ql, na=False)
        )
        dff = dff[mask]

    st.divider()

    # ---------------------------
    # Graphiques significatifs
    # ---------------------------
    st.subheader("Analyses visuelles")

    c1, c2, c3 = st.columns(3)

    with c1:
        st.markdown("**Statut des résolutions**")
        stat = dff["statut"].value_counts().rename_axis("statut").reset_index(name="volume")
        fig = px.bar(stat, x="statut", y="volume")
        st.plotly_chart(fig, use_container_width=True)

    with c2:
        st.markdown("**Overdue vs Non overdue**")
        od = dff["overdue"].value_counts().rename_axis("etat").reset_index(name="volume")
        fig = px.pie(od, names="etat", values="volume", hole=0.45)
        st.plotly_chart(fig, use_container_width=True)

    with c3:
        st.markdown("**Priorité des résolutions**")
        pr = dff["priorite"].value_counts().rename_axis("priorite").reset_index(name="volume")
        fig = px.bar(pr, x="priorite", y="volume")
        st.plotly_chart(fig, use_container_width=True)

    st.markdown("**Avancement moyen (%) par responsable**")
    tmp = dff.dropna(subset=["responsable"]).copy()
    by_owner = (
        tmp.groupby("responsable", as_index=False)["avancement_pct"]
        .mean()
        .sort_values("avancement_pct", ascending=False)
    )
    if len(by_owner):
        fig = px.bar(by_owner, x="responsable", y="avancement_pct")
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("Renseigne la colonne 'responsable' + 'avancement_pct' pour ce graphique.")

    st.markdown("**Timeline des échéances**")
    timeline = dff.dropna(subset=["date_echeance"]).copy()
    if len(timeline):
        timeline["date_echeance"] = timeline["date_echeance"].dt.date
        fig = px.scatter(
            timeline,
            x="date_echeance",
            y="statut",
            hover_data=["id_resolution", "responsable", "priorite", "avancement_pct"],
        )
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("Renseigne 'date_echeance' pour visualiser les échéances.")

    st.divider()

    # ---------------------------
    # Table + export
    # ---------------------------
    st.subheader("Table (résolutions)")

    cols = [
        "id_resolution", "date_decision", "instance", "titre", "description",
        "responsable", "co_responsables", "priorite", "date_echeance",
        "avancement_pct", "statut", "overdue",
        "risques_blocages", "prochaine_action", "date_prochaine_action",
        "preuves_liens", "commentaires"
    ]
    cols = [c for c in cols if c in dff.columns]

    st.dataframe(
        dff[cols].sort_values(["date_echeance"], ascending=True),
        use_container_width=True
    )

    xbytes = _to_excel_bytes(dff[cols])
    st.download_button(
        "⬇️ Exporter les résolutions filtrées (Excel)",
        data=xbytes,
        file_name="resolutions_filtre.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
