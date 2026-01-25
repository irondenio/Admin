import streamlit as st
import pandas as pd
import plotly.express as px
from io import BytesIO
import numpy as np


def _norm_str(s: pd.Series) -> pd.Series:
    return s.fillna("").astype(str).str.strip()


def _to_excel_bytes(dfs: dict[str, pd.DataFrame]) -> bytes:
    """
    Export multi-onglets (DataFrames) en Excel en mémoire.
    """
    output = BytesIO()
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        for name, df in dfs.items():
            safe = name[:31]  # limite Excel
            df.to_excel(writer, sheet_name=safe, index=False)
    return output.getvalue()


def render_documents(docs_in: pd.DataFrame, docs_out: pd.DataFrame):
    st.header("📄 Gestion des documents (Entrants & Sortants)")

    if docs_in is None or docs_in.empty:
        st.warning("Aucun document entrant disponible.")
    if docs_out is None or docs_out.empty:
        st.warning("Aucun document sortant disponible.")

    if (docs_in is None or docs_in.empty) and (docs_out is None or docs_out.empty):
        return

    tab_in, tab_out = st.tabs(["📥 Entrants", "📤 Sortants"])

    # ==========================================================
    # TAB 1 : DOCUMENTS ENTRANTS
    # ==========================================================
    with tab_in:
        df = docs_in.copy()

        # Normalisation
        for col in [
            "id_doc", "expediteur", "objet", "type_doc", "canal", "priorite",
            "confidentialite", "service_concerne", "responsable_traitement",
            "statut", "emplacement"
        ]:
            if col in df.columns:
                df[col] = _norm_str(df[col])

        df["date_reception"] = pd.to_datetime(df.get("date_reception"), errors="coerce")
        df["date_echeance"] = pd.to_datetime(df.get("date_echeance"), errors="coerce")
        df["date_traitement"] = pd.to_datetime(df.get("date_traitement"), errors="coerce")
        df["jour"] = df["date_reception"].dt.date

        # KPIs
        total = len(df)
        traites = (df["statut"].str.lower() == "traité").sum() if "statut" in df.columns else 0
        backlog = df["statut"].str.lower().isin(["à traiter", "en cours"]).sum() if "statut" in df.columns else 0

        delai = (df["date_traitement"] - df["date_reception"]).dt.days
        delai_moyen = float(delai.dropna().mean()) if delai.notna().any() else None

        mask_sla = df["date_traitement"].notna() & df["date_echeance"].notna()
        if mask_sla.any():
            tmp = df.loc[mask_sla].copy()
            sla_ok = (tmp["date_traitement"] <= tmp["date_echeance"]).sum()
            sla_rate = sla_ok / len(tmp) * 100
        else:
            sla_rate = None

        c1, c2, c3, c4, c5 = st.columns(5)
        c1.metric("Entrants (total)", total)
        c2.metric("Traités", int(traites))
        c3.metric("Backlog", int(backlog))
        c4.metric("Délai moyen (jours)", "—" if delai_moyen is None else round(delai_moyen, 2))
        c5.metric("Respect échéances (%)", "—" if sla_rate is None else round(sla_rate, 2))

        st.divider()

        # Filtres
        st.subheader("Filtres (Entrants)")
        colf1, colf2, colf3, colf4 = st.columns(4)

        with colf1:
            min_d = df["jour"].min()
            max_d = df["jour"].max()
            if pd.isna(min_d) or pd.isna(max_d):
                date_range = None
                st.info("Dates manquantes : filtre période indisponible.")
            else:
                date_range = st.date_input(
                    "Période (réception)",
                    value=(min_d, max_d),
                    min_value=min_d,
                    max_value=max_d
                )

        with colf2:
            statut_sel = st.multiselect(
                "Statut",
                sorted(df["statut"].replace("", "Non renseigné").unique()),
                default=sorted(df["statut"].replace("", "Non renseigné").unique())
            )

        with colf3:
            priorite_sel = st.multiselect(
                "Priorité",
                sorted(df["priorite"].replace("", "Non renseigné").unique()),
                default=sorted(df["priorite"].replace("", "Non renseigné").unique())
            )

        with colf4:
            canal_sel = st.multiselect(
                "Canal",
                sorted(df["canal"].replace("", "Non renseigné").unique()),
                default=sorted(df["canal"].replace("", "Non renseigné").unique())
            )

        q = st.text_input("Recherche (expéditeur, objet, service, responsable)")

        dff = df.copy()
        dff["statut"] = dff["statut"].replace("", "Non renseigné")
        dff["priorite"] = dff["priorite"].replace("", "Non renseigné")
        dff["canal"] = dff["canal"].replace("", "Non renseigné")

        if date_range and isinstance(date_range, tuple):
            dff = dff[(dff["jour"] >= date_range[0]) & (dff["jour"] <= date_range[1])]

        if statut_sel:
            dff = dff[dff["statut"].isin(statut_sel)]
        if priorite_sel:
            dff = dff[dff["priorite"].isin(priorite_sel)]
        if canal_sel:
            dff = dff[dff["canal"].isin(canal_sel)]

        if q:
            ql = q.lower()
            mask = (
                dff["expediteur"].astype(str).str.lower().str.contains(ql, na=False) |
                dff["objet"].astype(str).str.lower().str.contains(ql, na=False) |
                dff["service_concerne"].astype(str).str.lower().str.contains(ql, na=False) |
                dff["responsable_traitement"].astype(str).str.lower().str.contains(ql, na=False)
            )
            dff = dff[mask]

        st.divider()

        # Graphiques significatifs
        st.subheader("Analyses visuelles (Entrants)")
        c1, c2, c3 = st.columns(3)

        with c1:
            st.markdown("**Backlog par statut**")
            sc = dff["statut"].value_counts().rename_axis("statut").reset_index(name="volume")
            fig = px.bar(sc, x="statut", y="volume")
            st.plotly_chart(fig, use_container_width=True)

        with c2:
            st.markdown("**Répartition par priorité**")
            pc = dff["priorite"].value_counts().rename_axis("priorite").reset_index(name="volume")
            fig = px.pie(pc, names="priorite", values="volume", hole=0.45)
            st.plotly_chart(fig, use_container_width=True)

        with c3:
            st.markdown("**Répartition par canal**")
            cc = dff["canal"].value_counts().rename_axis("canal").reset_index(name="volume")
            fig = px.pie(cc, names="canal", values="volume", hole=0.45)
            st.plotly_chart(fig, use_container_width=True)

        st.markdown("**Tendance des entrants (documents reçus)**")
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

        st.markdown("**Respect des échéances (traités)**")
        mask = dff["date_traitement"].notna() & dff["date_echeance"].notna()
        if mask.any():
            tmp = dff.loc[mask].copy()
            tmp["respect"] = np.where(tmp["date_traitement"] <= tmp["date_echeance"], "À l'heure", "En retard")
            rc = tmp["respect"].value_counts().rename_axis("respect").reset_index(name="volume")
            fig = px.bar(rc, x="respect", y="volume")
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("Renseigne date_traitement + date_echeance pour activer ce graphique.")

        st.divider()

        # Table + export
        st.subheader("Table (Entrants)")
        cols = [
            "id_doc","date_reception","expediteur","objet","type_doc","canal","priorite",
            "confidentialite","service_concerne","responsable_traitement","date_echeance",
            "statut","date_traitement","emplacement","lien_fichier","commentaires"
        ]
        cols = [c for c in cols if c in dff.columns]

        st.dataframe(
            dff[cols].sort_values(["date_reception"], ascending=False),
            use_container_width=True
        )

        xbytes = _to_excel_bytes({"documents_entrants_filtre": dff[cols]})
        st.download_button(
            "⬇️ Exporter les entrants filtrés (Excel)",
            data=xbytes,
            file_name="documents_entrants_filtre.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )

    # ==========================================================
    # TAB 2 : DOCUMENTS SORTANTS
    # ==========================================================
    with tab_out:
        df = docs_out.copy()

        for col in [
            "id_doc", "destinataire", "objet", "type_doc", "canal", "mode_envoi",
            "priorite", "confidentialite", "signataire", "reference_interne", "statut",
            "preuve_envoi"
        ]:
            if col in df.columns:
                df[col] = _norm_str(df[col])

        df["date_envoi"] = pd.to_datetime(df.get("date_envoi"), errors="coerce")
        df["jour"] = df["date_envoi"].dt.date

        total = len(df)
        avec_preuve = (df["preuve_envoi"].astype(str).str.strip() != "").sum() if "preuve_envoi" in df.columns else 0

        c1, c2, c3 = st.columns(3)
        c1.metric("Sortants (total)", total)
        c2.metric("Avec preuve d'envoi", int(avec_preuve))
        c3.metric("Taux preuve (%)", round((avec_preuve / total * 100), 2) if total else 0)

        st.divider()

        st.subheader("Filtres (Sortants)")
        colf1, colf2, colf3, colf4 = st.columns(4)

        with colf1:
            min_d = df["jour"].min()
            max_d = df["jour"].max()
            if pd.isna(min_d) or pd.isna(max_d):
                date_range = None
                st.info("Dates manquantes : filtre période indisponible.")
            else:
                date_range = st.date_input(
                    "Période (envoi)",
                    value=(min_d, max_d),
                    min_value=min_d,
                    max_value=max_d
                )

        with colf2:
            statut_sel = st.multiselect(
                "Statut",
                sorted(df["statut"].replace("", "Non renseigné").unique()),
                default=sorted(df["statut"].replace("", "Non renseigné").unique())
            )

        with colf3:
            priorite_sel = st.multiselect(
                "Priorité",
                sorted(df["priorite"].replace("", "Non renseigné").unique()),
                default=sorted(df["priorite"].replace("", "Non renseigné").unique())
            )

        with colf4:
            canal_sel = st.multiselect(
                "Canal",
                sorted(df["canal"].replace("", "Non renseigné").unique()),
                default=sorted(df["canal"].replace("", "Non renseigné").unique())
            )

        q = st.text_input("Recherche (destinataire, objet, signataire, référence)")

        dff = df.copy()
        dff["statut"] = dff["statut"].replace("", "Non renseigné")
        dff["priorite"] = dff["priorite"].replace("", "Non renseigné")
        dff["canal"] = dff["canal"].replace("", "Non renseigné")

        if date_range and isinstance(date_range, tuple):
            dff = dff[(dff["jour"] >= date_range[0]) & (dff["jour"] <= date_range[1])]

        if statut_sel:
            dff = dff[dff["statut"].isin(statut_sel)]
        if priorite_sel:
            dff = dff[dff["priorite"].isin(priorite_sel)]
        if canal_sel:
            dff = dff[dff["canal"].isin(canal_sel)]

        if q:
            ql = q.lower()
            mask = (
                dff["destinataire"].astype(str).str.lower().str.contains(ql, na=False) |
                dff["objet"].astype(str).str.lower().str.contains(ql, na=False) |
                dff["signataire"].astype(str).str.lower().str.contains(ql, na=False) |
                dff["reference_interne"].astype(str).str.lower().str.contains(ql, na=False)
            )
            dff = dff[mask]

        st.divider()

        st.subheader("Analyses visuelles (Sortants)")

        c1, c2, c3 = st.columns(3)
        with c1:
            st.markdown("**Répartition par statut**")
            sc = dff["statut"].value_counts().rename_axis("statut").reset_index(name="volume")
            fig = px.bar(sc, x="statut", y="volume")
            st.plotly_chart(fig, use_container_width=True)

        with c2:
            st.markdown("**Répartition par mode d’envoi**")
            mc = dff["mode_envoi"].replace("", "Non renseigné").value_counts().rename_axis("mode_envoi").reset_index(name="volume")
            fig = px.pie(mc, names="mode_envoi", values="volume", hole=0.45)
            st.plotly_chart(fig, use_container_width=True)

        with c3:
            st.markdown("**Taux de preuve d’envoi**")
            tmp = dff.copy()
            tmp["preuve"] = np.where(tmp["preuve_envoi"].astype(str).str.strip() != "", "Avec preuve", "Sans preuve")
            pc = tmp["preuve"].value_counts().rename_axis("preuve").reset_index(name="volume")
            fig = px.bar(pc, x="preuve", y="volume")
            st.plotly_chart(fig, use_container_width=True)

        st.markdown("**Tendance des sortants (documents envoyés)**")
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

        st.divider()

        st.subheader("Table (Sortants)")
        cols = [
            "id_doc","date_envoi","destinataire","objet","type_doc","canal","mode_envoi",
            "priorite","confidentialite","signataire","reference_interne","statut",
            "preuve_envoi","lien_fichier","commentaires"
        ]
        cols = [c for c in cols if c in dff.columns]

        st.dataframe(
            dff[cols].sort_values(["date_envoi"], ascending=False),
            use_container_width=True
        )

        xbytes = _to_excel_bytes({"documents_sortants_filtre": dff[cols]})
        st.download_button(
            "⬇️ Exporter les sortants filtrés (Excel)",
            data=xbytes,
            file_name="documents_sortants_filtre.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )
