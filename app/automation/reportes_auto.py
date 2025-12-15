from datetime import datetime, timedelta
import json

from app.utils.supabase_client import get_supabase_client
from app.utils.email_client import enviar_email
from app.modules.reportes import cargar_datos_reporte, generar_pdf_reporte  # si ya existen


def _debe_enviar(config):
    """Evalúa si corresponde enviar según frecuencia y ultimo_envio."""
    frecuencia = config.get("frecuencia")
    ultimo_envio = config.get("ultimo_envio")

    ahora = datetime.now()

    if not ultimo_envio:
        return True  # primera vez

    ultimo = datetime.fromisoformat(ultimo_envio)

    if frecuencia == "Diario":
        return (ahora - ultimo) >= timedelta(days=1)
    if frecuencia == "Semanal":
        return (ahora - ultimo) >= timedelta(days=7)
    if frecuencia == "Mensual":
        return (ahora - ultimo) >= timedelta(days=30)

    return False


def procesar_reportes_automaticos():
    """Lee configuraciones y envía reportes por correo."""
    supabase = get_supabase_client()

    configs = (
        supabase.table("configuraciones_reportes")
        .select("*")
        .eq("activo", True)
        .execute()
        .data
    )

    for cfg in configs:
        if not _debe_enviar(cfg):
            continue

        filtros_json = json.loads(cfg["filtros"])

        # Reconstruir filtros para cargar datos
        from datetime import date

        filtros = {
            "fecha_inicio": datetime.fromisoformat(filtros_json["fecha_inicio"]).date(),
            "fecha_fin": datetime.fromisoformat(filtros_json["fecha_fin"]).date(),
            "areas": filtros_json.get("areas", []),
            "tipos_incidente": filtros_json.get("tipos_incidente", []),
            "nivel_riesgo_min": filtros_json.get("nivel_riesgo_min", 1),
            "solo_fechas_limite": filtros_json.get("solo_fechas_limite", False),
        }

        data = cargar_datos_reporte(filtros)
        if not data:
            continue

        # Generar PDF legal SUNAFIL (ya lo tienes en el módulo)
        pdf = generar_pdf_reporte(data, filtros)

        cuerpo = (
            "Adjuntamos el reporte automático de SST según la configuración establecida.\n"
            f"Frecuencia: {cfg['frecuencia']}\n"
        )

        enviar_email(
            destinatarios=cfg["email_destino"],
            asunto="[SST] Reporte automático de Seguridad y Salud en el Trabajo",
            cuerpo_texto=cuerpo,
            adjuntos=[(pdf["filename"], pdf["data"], "application/pdf")],
        )

        # Actualizar ultimo_envio
        supabase.table("configuraciones_reportes").update(
            {"ultimo_envio": datetime.now().isoformat()}
        ).eq("id", cfg["id"]).execute()
