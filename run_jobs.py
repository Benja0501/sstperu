from datetime import datetime, date, timedelta
import os

from app.utils.supabase_client import get_supabase_client
from app.utils.email_client import enviar_email


def procesar_notificaciones_epp():
    """
    Envía correo por EPP que vencen en <= 7 días y que aún no tienen notificado_vencimiento = true.
    """
    supabase = get_supabase_client()
    hoy = date.today()
    limite = hoy + timedelta(days=7)

    print(f"[{datetime.now()}] Procesando notificaciones EPP...")

    try:
        resp = (
            supabase.table("epp_asignaciones")
            .select("*")
            .eq("estado", "activo")
            .eq("notificado_vencimiento", False)
            .execute()
        )
        asignaciones = resp.data or []
    except Exception as e:
        print("Error consultando epp_asignaciones:", e)
        return

    if not asignaciones:
        print("No hay asignaciones pendientes de notificar.")
        return

    email_central = os.getenv("ALERTAS_SST_EMAIL")

    for asig in asignaciones:
        try:
            fv_str = asig.get("fecha_vencimiento")
            if not fv_str:
                continue

            fv = datetime.fromisoformat(fv_str).date()
            if fv > limite:
                continue  # todavía falta más de 7 días

            # Obtener datos del trabajador
            trabajador = None
            if asig.get("trabajador_id"):
                trabajador = (
                    supabase.table("usuarios")
                    .select("nombre_completo, email")
                    .eq("id", asig["trabajador_id"])
                    .single()
                    .execute()
                    .data
                )

            # Obtener datos del EPP
            epp = None
            if asig.get("epp_id"):
                epp = (
                    supabase.table("epp_catalogo")
                    .select("nombre")
                    .eq("id", asig["epp_id"])
                    .single()
                    .execute()
                    .data
                )

            trabajador_nombre = trabajador.get("nombre_completo") if trabajador else "N/A"
            trabajador_email = trabajador.get("email") if trabajador else None
            epp_nombre = epp.get("nombre") if epp else "EPP"

            # Destinatarios: central SST + trabajador (si tiene email)
            destinatarios = []
            if email_central:
                destinatarios.append(email_central)
            if trabajador_email:
                destinatarios.append(trabajador_email)

            if not destinatarios:
                continue

            dias_restantes = (fv - hoy).days

            cuerpo = (
                f"Recordatorio de EPP próximo a vencer.\n\n"
                f"Trabajador: {trabajador_nombre}\n"
                f"EPP: {epp_nombre}\n"
                f"Fecha de vencimiento: {fv}\n"
                f"Días restantes: {dias_restantes}\n"
            )

            enviar_email(
                destinatarios=list(set(destinatarios)),
                asunto=f"[SST] EPP próximo a vencer: {epp_nombre}",
                cuerpo_texto=cuerpo,
            )

            # Marcar como notificado
            supabase.table("epp_asignaciones").update(
                {
                    "notificado_vencimiento": True,
                    "fecha_notificacion": datetime.now().isoformat(),
                }
            ).eq("id", asig["id"]).execute()

            print(f"Notificación enviada por EPP asignación id={asig['id']}")

        except Exception as e:
            print("Error procesando una asignación EPP:", e)


def procesar_notificaciones_capacitaciones():
    """
    Envía recordatorios 1 día, 1 hora y 1 minuto antes de la capacitación
    a los asistentes registrados y al correo central.
    """
    supabase = get_supabase_client()
    ahora = datetime.now()

    print(f"[{ahora}] Procesando notificaciones de capacitaciones...")

    try:
        resp = (
            supabase.table("capacitaciones")
            .select("*")
            .eq("estado", "programada")
            .execute()
        )
        caps = resp.data or []
    except Exception as e:
        print("Error consultando capacitaciones:", e)
        return

    if not caps:
        print("No hay capacitaciones programadas.")
        return

    email_central = os.getenv("ALERTAS_SST_EMAIL")

    for cap in caps:
        try:
            fecha_str = cap.get("fecha_programada")
            if not fecha_str:
                continue

            fecha_prog = datetime.fromisoformat(fecha_str)

            delta = fecha_prog - ahora
            minutos = delta.total_seconds() / 60.0

            enviar_1d = (
                60 * 24 - 5 <= minutos <= 60 * 24 + 5
                and not cap.get("recordatorio_1d_enviado", False)
            )
            enviar_1h = (
                60 - 5 <= minutos <= 60 + 5
                and not cap.get("recordatorio_1h_enviado", False)
            )
            enviar_1m = (
                1 - 0.5 <= minutos <= 1 + 0.5
                and not cap.get("recordatorio_1m_enviado", False)
            )

            if not (enviar_1d or enviar_1h or enviar_1m):
                continue

            # Obtener asistentes
            asistentes_resp = (
                supabase.table("asistentes_capacitacion")
                .select("trabajador_id")
                .eq("capacitacion_id", cap["id"])
                .execute()
            )
            asistentes = asistentes_resp.data or []
            ids_trab = [a["trabajador_id"] for a in asistentes if a.get("trabajador_id")]

            destinatarios = set()
            if email_central:
                destinatarios.add(email_central)

            if ids_trab:
                usuarios_resp = (
                    supabase.table("usuarios")
                    .select("id, email, nombre_completo")
                    .in_("id", ids_trab)
                    .execute()
                )
                usuarios_data = usuarios_resp.data or []
                for u in usuarios_data:
                    if u.get("email"):
                        destinatarios.add(u["email"])

            if not destinatarios:
                continue

            tema = cap.get("tema", "Capacitación SST")
            fecha_hora_str = fecha_prog.strftime("%Y-%m-%d %H:%M")

            if enviar_1d:
                asunto = f"[SST] Recordatorio: capacitación mañana - {tema}"
                cuerpo = (
                    f"Recordatorio: mañana se realizará la capacitación '{tema}'.\n"
                    f"Fecha y hora: {fecha_hora_str}\n"
                )
            elif enviar_1h:
                asunto = f"[SST] Recordatorio: capacitación en 1 hora - {tema}"
                cuerpo = (
                    f"Recordatorio: en aproximadamente 1 hora se realizará la capacitación '{tema}'.\n"
                    f"Fecha y hora: {fecha_hora_str}\n"
                )
            else:  # enviar_1m
                asunto = f"[SST] Recordatorio: capacitación en unos minutos - {tema}"
                cuerpo = (
                    f"Recordatorio: en unos minutos se realizará la capacitación '{tema}'.\n"
                    f"Fecha y hora: {fecha_hora_str}\n"
                )

            enviar_email(
                destinatarios=list(destinatarios),
                asunto=asunto,
                cuerpo_texto=cuerpo,
            )

            # Actualizar flags
            update_fields = {}
            if enviar_1d:
                update_fields["recordatorio_1d_enviado"] = True
            if enviar_1h:
                update_fields["recordatorio_1h_enviado"] = True
            if enviar_1m:
                update_fields["recordatorio_1m_enviado"] = True

            if update_fields:
                supabase.table("capacitaciones").update(update_fields).eq(
                    "id", cap["id"]
                ).execute()

            print(
                f"Recordatorio enviado para capacitación id={cap['id']} "
                f"(1d={enviar_1d}, 1h={enviar_1h}, 1m={enviar_1m})"
            )

        except Exception as e:
            print("Error procesando una capacitación:", e)


if __name__ == "__main__":
    procesar_notificaciones_epp()
    procesar_notificaciones_capacitaciones()
