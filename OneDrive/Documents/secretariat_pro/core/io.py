import pandas as pd

REQUIRED = {
    "documents_entrants": [
        "id_doc","date_reception","expediteur","objet","type_doc","canal","priorite",
        "confidentialite","service_concerne","responsable_traitement","date_echeance",
        "statut","date_traitement","emplacement","lien_fichier","commentaires"
    ],
    "documents_sortants": [
        "id_doc","date_envoi","destinataire","objet","type_doc","canal","mode_envoi",
        "priorite","confidentialite","signataire","reference_interne","statut",
        "preuve_envoi","lien_fichier","commentaires"
    ],
    "appels": [
        "id_appel","date_heure","sens","interlocuteur","telephone","motif","urgence",
        "transmis_a","action","date_rappel","statut","notes"
    ],
    "agenda": [
        "id_evenement","titre","date_debut","heure_debut","date_fin","heure_fin","lieu",
        "organisateur","participants","type","priorite","statut","preparation","lien_visio","notes"
    ],
    "resolutions": [
        "id_resolution","date_decision","instance","titre","description","responsable",
        "co_responsables","priorite","date_echeance","avancement_pct","statut",
        "risques_blocages","prochaine_action","date_prochaine_action","preuves_liens","commentaires"
    ],
    "referentiels": ["liste","valeurs"],
}

def load_workbook(xlsx_file) -> dict[str, pd.DataFrame]:
    xls = pd.ExcelFile(xlsx_file)
    data = {}
    for sheet, cols in REQUIRED.items():
        if sheet not in xls.sheet_names:
            raise ValueError(f"Onglet manquant: {sheet}")

        df = pd.read_excel(xls, sheet_name=sheet)
        missing = [c for c in cols if c not in df.columns]
        if missing:
            raise ValueError(f"Colonnes manquantes dans '{sheet}': {missing}")

        data[sheet] = df

    return data
