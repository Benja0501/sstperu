import streamlit as st
import pandas as pd
from datetime import date
import os

from utils.supabase_client import get_supabase_client
from utils.email_client import enviar_email
from auth import requerir_rol



def mostrar(usuario):
    requerir_rol(["admin", "sst", "supervisor"])

    st.title("📋 Inspecciones")

    tab1, tab2, tab3 = st.tabs(
        ["🧾 Checklists", "🗓️ Inspecciones", "❗ Hallazgos"]
    )

    with tab1:
        gestionar_checklists()

    with tab2:
        gestionar_inspecciones(usuario)

    with tab3:
        gestionar_hallazgos(usuario)


# ---------- CHECKLISTS ----------

def gestionar_checklists():
    supabase = get_supabase_client()

    st.subheader("Crear checklist de inspección")

    with st.form("form_checklist", clear_on_submit=True):
        nombre = st.text_input("Nombre del checklist")
        area = st.text_input("Área aplicable (ej. Producción, Almacén)")
        items_texto = st.text_area(
            "Items (un ítem por línea)",
            help="Ejemplo:\nOrden y limpieza\nGuardas de seguridad instaladas\nUso de EPP adecuado",
        )

        submitted = st.form_submit_button("💾 Guardar checklist")

        if submitted:
            if not nombre or not items_texto:
                st.error("Nombre e items son obligatorios.")
                return

            items = []
            for linea in items_texto.splitlines():
                linea = linea.strip()
                if linea:
                    items.append(
                        {"pregunta": linea, "tipo": "si_no", "categoria": "general"}
                    )

            data = {
                "nombre": nombre,
                "area": area or None,
                "items": items,
                "activo": True,
            }

            try:
                supabase.table("checklists").insert(data).execute()
                st.success("✅ Checklist creado correctamente.")
            except Exception as e:
                st.error(f"Error al guardar checklist: {e}")

    st.markdown("---")
    st.subheader("Checklists existentes")

    try:
        data = supabase.table("checklists").select("*").eq("activo", True).execute().data
    except Exception as e:
        st.error(f"Error al listar checklists: {e}")
        return

    if not data:
        st.info("No hay checklists creados.")
        return

    df = pd.DataFrame(data)
    st.dataframe(df[["id", "nombre", "area"]], use_container_width=True)


# ---------- INSPECCIONES ----------

def gestionar_inspecciones(usuario):
    supabase = get_supabase_client()

    st.subheader("Programar inspección")

    # Cargar checklists activos
    try:
        checklists = (
            supabase.table("checklists")
            .select("id, nombre")
            .eq("activo", True)
            .execute()
            .data
        )
    except Exception as e:
        st.error(f"Error cargando checklists: {e}")
        return

    if not checklists:
        st.warning("Primero crea al menos un checklist.")
        return

    opciones_chk = {c["nombre"]: c["id"] for c in checklists}

    with st.form("form_inspeccion", clear_on_submit=True):
        checklist_nombre = st.selectbox("Checklist", list(opciones_chk.keys()))
        area = st.selectbox(
            "Área",
            ["Producción", "Almacén", "Oficinas", "Mantenimiento"],
        )
        fecha_programada = st.date_input(
            "Fecha programada",
            value=date.today(),
        )

        submitted = st.form_submit_button("💾 Programar inspección")

        if submitted:
            data = {
                "checklist_id": opciones_chk[checklist_nombre],
                "area": area,
                "fecha_programada": fecha_programada.isoformat(),
                "supervisor_id": usuario["id"],
                "estado": "programada",
            }

            try:
                supabase.table("inspecciones").insert(data).execute()
                st.success("✅ Inspección programada.")
            except Exception as e:
                st.error(f"Error al programar inspección: {e}")

    st.markdown("---")
    st.subheader("Inspecciones programadas / realizadas")

    try:
        data = (
            supabase.table("inspecciones")
            .select("id, checklist_id, area, fecha_programada, fecha_realizada, estado")
            .order("fecha_programada", desc=True)
            .execute()
            .data
        )
    except Exception as e:
        st.error(f"Error al listar inspecciones: {e}")
        return

    if not data:
        st.info("No hay inspecciones registradas.")
        return

    df = pd.DataFrame(data)
    st.dataframe(df, use_container_width=True)


# ---------- HALLAZGOS ----------

def gestionar_hallazgos(usuario):
    supabase = get_supabase_client()

    st.subheader("Registrar hallazgos de inspección")

    # Cargar inspecciones
    try:
        inspecciones = (
            supabase.table("inspecciones")
            .select("id, area, fecha_programada, estado")
            .order("fecha_programada", desc=True)
            .execute()
            .data
        )
    except Exception as e:
        st.error(f"Error cargando inspecciones: {e}")
        return

    if not inspecciones:
        st.info("No hay inspecciones para registrar hallazgos.")
        return

    opciones_ins = {
        f"{i['id']} - {i['area']} ({i['fecha_programada']})": i["id"]
        for i in inspecciones
    }

    with st.form("form_hallazgo", clear_on_submit=True):
        inspeccion_label = st.selectbox("Inspección", list(opciones_ins.keys()))
        descripcion = st.text_area("Descripción del hallazgo")
        categoria = st.text_input("Categoría (ej. Orden, EPP, Maquinaria)")
        fecha_limite = st.date_input(
            "Fecha límite para corrección",
            value=date.today(),
        )

        submitted = st.form_submit_button("💾 Registrar hallazgo")

        if submitted:
            if not descripcion:
                st.error("La descripción es obligatoria.")
                return

            inspeccion_id = opciones_ins[inspeccion_label]

            data = {
                "inspeccion_id": inspeccion_id,
                "descripcion": descripcion,
                "categoria": categoria or None,
                "estado": "abierto",
                "responsable_id": usuario["id"],
                "fecha_limite": fecha_limite.isoformat(),
            }

            try:
                supabase.table("hallazgos").insert(data).execute()
                st.success("✅ Hallazgo registrado.")

                # ==== ENVÍO DE CORREO ====
                email_alertas = os.getenv("ALERTAS_SST_EMAIL")

                if email_alertas:
                    # Buscar datos de la inspección seleccionada
                    inspeccion = next(
                        (i for i in inspecciones if i["id"] == inspeccion_id), None
                    )

                    area = inspeccion.get("area") if inspeccion else "N/A"
                    fecha_prog = (
                        inspeccion.get("fecha_programada") if inspeccion else "N/A"
                    )

                    cuerpo = (
                        "Se ha registrado un nuevo hallazgo en el sistema SST.\n\n"
                        f"Área: {area}\n"
                        f"Fecha programada de inspección: {fecha_prog}\n"
                        f"Descripción del hallazgo: {descripcion}\n"
                        f"Categoría: {categoria or 'N/A'}\n"
                        f"Fecha límite de corrección: {fecha_limite}\n"
                    )

                    asunto = f"[SST] Nuevo hallazgo registrado en área {area}"

                    try:
                        enviar_email(
                            destinatarios=email_alertas,
                            asunto=asunto,
                            cuerpo_texto=cuerpo,
                        )
                        st.info("📧 Se envió una notificación de hallazgo por correo.")
                    except Exception as e:
                        st.warning(f"No se pudo enviar el correo de hallazgos: {e}")
                else:
                    st.info(
                        "No se ha configurado ALERTAS_SST_EMAIL en .env, "
                        "por eso no se envió correo."
                    )
                # ==========================

            except Exception as e:
                st.error(f"Error al registrar hallazgo: {e}")

    st.markdown("---")
    st.subheader("Hallazgos registrados")

    try:
        data = (
            supabase.table("hallazgos")
            .select("id, inspeccion_id, descripcion, categoria, estado, fecha_limite")
            .order("fecha_limite", desc=True)
            .execute()
            .data
        )
    except Exception as e:
        st.error(f"Error al listar hallazgos: {e}")
        return

    if not data:
        st.info("No hay hallazgos registrados.")
        return

    df = pd.DataFrame(data)
    st.dataframe(df, use_container_width=True)

