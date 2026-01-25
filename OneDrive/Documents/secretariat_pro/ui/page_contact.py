import streamlit as st
import smtplib
from email.message import EmailMessage
from datetime import datetime
from io import BytesIO


def _smtp_config_ok() -> bool:
    """
    Vérifie la présence des clés SMTP minimales dans st.secrets.
    """
    required = ["SMTP_HOST", "SMTP_PORT", "SMTP_USER", "SMTP_PASSWORD", "SMTP_TO"]
    return all(k in st.secrets and str(st.secrets.get(k, "")).strip() for k in required)


def _send_email_smtp(subject: str, body: str, reply_to: str | None = None) -> None:
    """
    Envoi SMTP (TLS) via Streamlit secrets.
    Clés attendues:
      SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASSWORD, SMTP_TO
    Optionnel:
      SMTP_FROM (sinon SMTP_USER)
    """
    host = st.secrets["SMTP_HOST"]
    port = int(st.secrets["SMTP_PORT"])
    user = st.secrets["SMTP_USER"]
    password = st.secrets["SMTP_PASSWORD"]
    to_addr = st.secrets["SMTP_TO"]
    from_addr = st.secrets.get("SMTP_FROM", user)

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = from_addr
    msg["To"] = to_addr
    if reply_to:
        msg["Reply-To"] = reply_to

    msg.set_content(body)

    # TLS standard
    with smtplib.SMTP(host, port, timeout=20) as server:
        server.ehlo()
        server.starttls()
        server.ehlo()
        server.login(user, password)
        server.send_message(msg)


def render_contact():
    st.header("📩 Contact & Support")

    st.write(
        "Utilise ce formulaire pour contacter l'équipe support (incident, demande d'amélioration, question). "
        "Si l'envoi email n'est pas activé, tu pourras télécharger le message et le transmettre manuellement."
    )

    st.divider()

    # Infos support
    with st.expander("ℹ️ Informations"):
        st.markdown(
            """
**Canaux de support**
- Support applicatif (fonctionnement / bugs)
- Demande d'évolution (nouveaux champs, exports, automatisations)
- Assistance déploiement (GitHub + Streamlit Cloud)

**Données recommandées à fournir**
- Page concernée (Documents / Appels / Agenda / Résolutions)
- ID de l’élément (ex: IN-0002, CALL-0004, RES-0009)
- Étapes pour reproduire
- Capture d’écran si possible
            """
        )

    st.subheader("Formulaire")

    with st.form("contact_form", clear_on_submit=True):
        col1, col2 = st.columns(2)
        with col1:
            name = st.text_input("Nom", value="")
        with col2:
            email = st.text_input("Email", value="")

        col3, col4 = st.columns(2)
        with col3:
            priority = st.selectbox("Priorité", ["Basse", "Moyenne", "Haute", "Critique"], index=1)
        with col4:
            topic = st.selectbox(
                "Catégorie",
                ["Question", "Incident / Bug", "Demande d'amélioration", "Déploiement / Accès", "Autre"],
                index=0
            )

        subject = st.text_input("Objet", value="")
        message = st.text_area("Message", height=180, placeholder="Décris clairement ta demande...")

        submit = st.form_submit_button("Envoyer")

    if not submit:
        return

    # Validation minimale
    if not subject.strip() or not message.strip():
        st.error("Merci de renseigner au minimum l'objet et le message.")
        return

    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    full_subject = f"[Secrétariat Pro][{topic}][{priority}] {subject}".strip()
    full_body = (
        f"Date: {timestamp}\n"
        f"Nom: {name}\n"
        f"Email: {email}\n"
        f"Catégorie: {topic}\n"
        f"Priorité: {priority}\n"
        f"Objet: {subject}\n"
        f"\n--- Message ---\n"
        f"{message}\n"
    )

    # Mode SMTP si configuré, sinon fallback téléchargement
    if _smtp_config_ok():
        try:
            _send_email_smtp(full_subject, full_body, reply_to=email if email.strip() else None)
            st.success("Message envoyé au support.")
        except Exception as e:
            st.error("Envoi email impossible (erreur SMTP).")
            st.info("Tu peux télécharger le message ci-dessous et l'envoyer manuellement.")
            _download_message(full_subject, full_body, error=str(e))
    else:
        st.warning("Envoi email non configuré sur cette application.")
        st.info("Télécharge le message et transmets-le au support (email/WhatsApp).")
        _download_message(full_subject, full_body)


def _download_message(subject: str, body: str, error: str | None = None):
    content = f"SUBJECT: {subject}\n\n{body}"
    if error:
        content += f"\n\n--- Erreur technique (à transmettre au support) ---\n{error}\n"

    b = content.encode("utf-8")
    st.download_button(
        "⬇️ Télécharger le message (TXT)",
        data=b,
        file_name="support_message.txt",
        mime="text/plain"
    )

    st.text_area("Aperçu du message", value=content, height=250)
