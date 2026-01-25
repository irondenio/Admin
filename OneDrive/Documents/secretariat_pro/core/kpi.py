import pandas as pd
from datetime import datetime

def _to_date(s):
    return pd.to_datetime(s, errors="coerce").dt.date

def kpi_documents_entrants(df: pd.DataFrame) -> dict:
    d = df.copy()
    d["date_reception"] = pd.to_datetime(d.get("date_reception"), errors="coerce")
    d["date_echeance"] = pd.to_datetime(d.get("date_echeance"), errors="coerce")
    d["date_traitement"] = pd.to_datetime(d.get("date_traitement"), errors="coerce")

    total = len(d)
    traites = (d["statut"].astype(str).str.lower() == "traité").sum()
    backlog = d["statut"].astype(str).str.lower().isin(["à traiter", "en cours"]).sum()

    # délai moyen en jours (si date_traitement existe)
    delai = (d["date_traitement"] - d["date_reception"]).dt.days
    delai_moyen = float(delai.dropna().mean()) if delai.notna().any() else None

    # respect échéance (traité <= échéance)
    ok = (d["date_traitement"].notna() & d["date_echeance"].notna() & (d["date_traitement"] <= d["date_echeance"])).sum()
    denom = (d["date_traitement"].notna() & d["date_echeance"].notna()).sum()
    respect = (ok / denom * 100) if denom else None

    return {
        "Volume entrants": total,
        "Taux de traitement (%)": (traites / total * 100) if total else 0,
        "Backlog": int(backlog),
        "Délai moyen de traitement (jours)": delai_moyen,
        "Respect des échéances (%)": respect,
    }

def kpi_appels(df: pd.DataFrame) -> dict:
    d = df.copy()
    total = len(d)
    clos = (d["statut"].astype(str).str.lower() == "clos").sum()
    urgents = d["urgence"].astype(str).str.lower().isin(["haute", "critique"]).sum()
    entrants = (d["sens"].astype(str).str.lower() == "entrant").sum()

    return {
        "Volume appels": total,
        "Appels entrants": int(entrants),
        "Taux clos (%)": (clos / total * 100) if total else 0,
        "Taux urgent (%)": (urgents / total * 100) if total else 0,
    }

def kpi_agenda(df: pd.DataFrame) -> dict:
    d = df.copy()
    total = len(d)
    confirme = (d["statut"].astype(str).str.lower() == "confirmé").sum()
    reporte_annule = d["statut"].astype(str).str.lower().isin(["reporté", "annulé"]).sum()
    externe = (d["type"].astype(str).str.lower() == "externe").sum()
    sans_prep = d["preparation"].isna().sum() + (d["preparation"].astype(str).str.strip() == "").sum()

    return {
        "Événements": total,
        "Taux confirmé (%)": (confirme / total * 100) if total else 0,
        "Taux report/annulation (%)": (reporte_annule / total * 100) if total else 0,
        "Part externe (%)": (externe / total * 100) if total else 0,
        "Sans préparation": int(sans_prep),
    }

def kpi_resolutions(df: pd.DataFrame) -> dict:
    d = df.copy()
    d["date_echeance"] = pd.to_datetime(d.get("date_echeance"), errors="coerce")
    today = pd.Timestamp(datetime.now().date())

    total = len(d)
    termine = (d["statut"].astype(str).str.lower() == "terminé").sum()
    a_risque = (d["statut"].astype(str).str.lower() == "à risque").sum()

    overdue = ((d["date_echeance"].notna()) & (d["date_echeance"] < today) & (d["statut"].astype(str).str.lower() != "terminé")).sum()
    avancement_moyen = float(pd.to_numeric(d.get("avancement_pct"), errors="coerce").dropna().mean()) if total else None

    actifs = d["statut"].astype(str).str.lower().isin(["à faire", "en cours", "à risque"]).sum()

    return {
        "Résolutions (total)": total,
        "Actives": int(actifs),
        "Taux complétion (%)": (termine / total * 100) if total else 0,
        "Taux à risque (%)": (a_risque / total * 100) if total else 0,
        "Overdue": int(overdue),
        "Avancement moyen (%)": avancement_moyen,
    }
