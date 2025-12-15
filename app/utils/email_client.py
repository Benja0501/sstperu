import os
import smtplib
from email.message import EmailMessage
from dotenv import load_dotenv

# Cargar variables de entorno desde .env
load_dotenv()

SMTP_HOST = os.getenv("SMTP_HOST")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USER = os.getenv("SMTP_USER")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD")
EMAIL_FROM = os.getenv("EMAIL_FROM", SMTP_USER)


def enviar_email(
    destinatarios,
    asunto: str,
    cuerpo_texto: str,
):
    """
    Enviar email simple en texto plano.

    destinatarios: str o lista de str
    asunto: asunto del correo
    cuerpo_texto: cuerpo en texto plano
    """

    if isinstance(destinatarios, str):
        destinatarios = [destinatarios]

    msg = EmailMessage()
    msg["Subject"] = asunto
    msg["From"] = EMAIL_FROM
    msg["To"] = ", ".join(destinatarios)
    msg.set_content(cuerpo_texto)

    with smtplib.SMTP(SMTP_HOST, SMTP_PORT) as server:
        server.starttls()
        server.login(SMTP_USER, SMTP_PASSWORD)
        server.send_message(msg)
