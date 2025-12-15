import streamlit as st
import pandas as pd
from datetime import date, time, datetime

from utils.supabase_client import get_supabase_client
from auth import requerir_rol


def mostrar(usuario):
    requerir_rol(["admin", "sst"])

    st.title("🎓 Capacitaciones")

    tab1, tab2, tab3 = st.tabs(
        ["🗓️ Programar", "✅ Asistencia", "📋 Listado"]
    )

    with tab1:
        programar_capacitacion(usuario)

    with tab2:
        registrar_asistencia()

    with tab3:
        listar_capacitaciones()


def programar_capacitacion(usuario):
    supabase = get_supabase_client()

    st.subheader("Programar nueva capacitación")

    with st.form("form_capacitacion", clear_on_submit=True):
        tema = st.text_input("Tema de la capacitación")
        area_destino = st.text_input("Área destino (opcional)")
        fecha = st.date_input("Fecha programada", value=date.today())
        hora = st.time_input("Hora programada", value=datetime.now().time())
        duracion_horas = st.number_input(
            "Duración (horas)",
            min_value=1,
            max_value=16,
            value=2,
            step=1,
        )
        instructor = st.text_input("Instructor")
        material_url = st.text_input(
            "URL de material (opcional)",
            help="Puede ser un enlace a PDF, PowerPoint, etc.",
        )

        submitted = st.form_submit_button("💾 Guardar capacitación")

        if submitted:
            if not tema:
                st.error("El tema es obligatorio.")
                return

            fecha_hora = datetime.combine(fecha, hora)
            codigo = f"CAP-{datetime.now().strftime('%Y%m%d%H%M%S')}"

            data = {
                "codigo": codigo,
                "tema": tema,
                "area_destino": area_destino or None,
                "fecha_programada": fecha_hora.isoformat(),
                "duracion_horas": int(duracion_horas),
                "instructor": instructor or None,
                "material_url": material_url or None,
                "estado": "programada",
            }

            try:
                supabase.table("capacitaciones").insert(data).execute()
                st.success(f"✅ Capacitación programada con código {codigo}")
            except Exception as e:
                st.error(f"Error al guardar capacitación: {e}")


def registrar_asistencia():
    supabase = get_supabase_client()

    st.subheader("Registrar asistencia a capacitación")

    # Cargar capacitaciones
    try:
        caps = (
            supabase.table("capacitaciones")
            .select("id, codigo, tema, fecha_programada, estado")
            .order("fecha_programada", desc=True)
            .execute()
            .data
        )
    except Exception as e:
        st.error(f"Error cargando capacitaciones: {e}")
        return

    if not caps:
        st.info("No hay capacitaciones registradas.")
        return

    opciones_caps = {
        f"{c['codigo']} - {c['tema']}": c["id"] for c in caps
    }

    # Cargar usuarios
    try:
        usuarios = (
            supabase.table("usuarios")
            .select("id, nombre_completo, rol, activo")
            .eq("activo", True)
            .execute()
            .data
        )
    except Exception as e:
        st.error(f"Error cargando usuarios: {e}")
        return

    if not usuarios:
        st.warning("No hay usuarios activos.")
        return

    df_users = pd.DataFrame(usuarios)
    opciones_usuarios = {
        f"{row['nombre_completo']} ({row['rol']})": row["id"]
        for _, row in df_users.iterrows()
    }

    with st.form("form_asistencia", clear_on_submit=True):
        cap_label = st.selectbox("Capacitación", list(opciones_caps.keys()))
        asistentes_labels = st.multiselect(
            "Asistentes",
            list(opciones_usuarios.keys()),
        )

        submitted = st.form_submit_button("💾 Registrar asistencia")

        if submitted:
            if not asistentes_labels:
                st.error("Selecciona al menos un asistente.")
                return

            registros = []
            for label in asistentes_labels:
                registros.append(
                    {
                        "capacitacion_id": opciones_caps[cap_label],
                        "trabajador_id": opciones_usuarios[label],
                        "asistio": True,
                    }
                )

            try:
                # se insertan uno por uno para evitar choque con unique
                for reg in registros:
                    supabase.table("asistentes_capacitacion").upsert(
                        reg,
                        on_conflict="capacitacion_id,trabajador_id",
                    ).execute()
                st.success("✅ Asistencia registrada.")
            except Exception as e:
                st.error(f"Error al registrar asistencia: {e}")


def listar_capacitaciones():
    supabase = get_supabase_client()

    st.subheader("Capacitaciones registradas")

    try:
        data = (
            supabase.table("capacitaciones")
            .select("*")
            .order("fecha_programada", desc=True)
            .execute()
            .data
        )
    except Exception as e:
        st.error(f"Error al listar capacitaciones: {e}")
        return

    if not data:
        st.info("No hay capacitaciones registradas.")
        return

    df = pd.DataFrame(data)
    st.dataframe(
        df[["codigo", "tema", "area_destino", "fecha_programada", "estado"]],
        use_container_width=True,
    )
