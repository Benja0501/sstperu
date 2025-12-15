import streamlit as st
import pandas as pd
from datetime import date

from utils.supabase_client import get_supabase_client
from auth import requerir_rol


def mostrar(usuario):
    requerir_rol(["admin", "sst"])

    st.title("🛡️ Gestión de EPP")

    tab1, tab2, tab3 = st.tabs(
        ["📚 Catálogo de EPP", "📦 Asignaciones", "⏰ Próximos a vencer"]
    )

    with tab1:
        gestionar_catalogo()

    with tab2:
        gestionar_asignaciones()

    with tab3:
        ver_vencimientos()


# ---------- CATÁLOGO ----------

def gestionar_catalogo():
    supabase = get_supabase_client()

    st.subheader("Registrar nuevo EPP")

    with st.form("form_epp_catalogo", clear_on_submit=True):
        nombre = st.text_input("Nombre del EPP")
        descripcion = st.text_area("Descripción")
        certificacion = st.text_input("Certificación (ej. ANSI, EN)")
        vida_util_meses = st.number_input(
            "Vida útil (meses)",
            min_value=1,
            max_value=60,
            value=12,
            step=1,
        )

        submitted = st.form_submit_button("💾 Guardar en catálogo")

        if submitted:
            if not nombre:
                st.error("El nombre es obligatorio.")
                return

            data = {
                "nombre": nombre,
                "descripcion": descripcion or None,
                "certificacion": certificacion or None,
                "vida_util_meses": int(vida_util_meses),
            }

            try:
                supabase.table("epp_catalogo").insert(data).execute()
                st.success("✅ EPP registrado en el catálogo.")
            except Exception as e:
                st.error(f"Error al registrar EPP: {e}")

    st.markdown("---")
    st.subheader("Catálogo actual")

    try:
        data = supabase.table("epp_catalogo").select("*").execute().data
    except Exception as e:
        st.error(f"Error al listar catálogo: {e}")
        return

    if not data:
        st.info("No hay EPP registrados todavía.")
        return

    df = pd.DataFrame(data)
    st.dataframe(df, use_container_width=True)


# ---------- ASIGNACIONES ----------

def gestionar_asignaciones():
    supabase = get_supabase_client()

    st.subheader("Registrar entrega de EPP a trabajador")

    # Cargar trabajadores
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
        st.warning("No hay usuarios activos para asignar EPP.")
        return

    df_usuarios = pd.DataFrame(usuarios)
    opciones_trab = {
        f"{row['nombre_completo']} ({row['rol']})": row["id"]
        for _, row in df_usuarios.iterrows()
    }

    # Cargar catálogo de EPP
    try:
        epp_list = supabase.table("epp_catalogo").select("*").execute().data
    except Exception as e:
        st.error(f"Error cargando catálogo de EPP: {e}")
        return

    if not epp_list:
        st.warning("Primero registra EPP en el catálogo.")
        return

    df_epp = pd.DataFrame(epp_list)
    opciones_epp = {
        f"{row['nombre']} (vida útil {row.get('vida_util_meses','?')} meses)": row["id"]
        for _, row in df_epp.iterrows()
    }

    with st.form("form_epp_asignacion", clear_on_submit=True):
        trabajador_label = st.selectbox("Trabajador", list(opciones_trab.keys()))
        epp_label = st.selectbox("Tipo de EPP", list(opciones_epp.keys()))
        fecha_entrega = st.date_input("Fecha de entrega", value=date.today())
        fecha_vencimiento = st.date_input("Fecha de vencimiento")

        submitted = st.form_submit_button("💾 Registrar entrega")

        if submitted:
            if fecha_vencimiento <= fecha_entrega:
                st.error("La fecha de vencimiento debe ser posterior a la de entrega.")
                return

            data = {
                "trabajador_id": opciones_trab[trabajador_label],
                "epp_id": opciones_epp[epp_label],
                "fecha_entrega": fecha_entrega.isoformat(),
                "fecha_vencimiento": fecha_vencimiento.isoformat(),
                "estado": "activo",
            }

            try:
                supabase.table("epp_asignaciones").insert(data).execute()
                st.success("✅ Entrega registrada correctamente.")
            except Exception as e:
                st.error(f"Error al registrar entrega de EPP: {e}")

    st.markdown("---")
    st.subheader("Asignaciones registradas")

    try:
        asignaciones = supabase.table("epp_asignaciones").select("*").execute().data
    except Exception as e:
        st.error(f"Error al listar asignaciones: {e}")
        return

    if not asignaciones:
        st.info("No hay asignaciones registradas.")
        return

    df_asig = pd.DataFrame(asignaciones)
    st.dataframe(df_asig, use_container_width=True)


# ---------- VENCIMIENTOS ----------

def ver_vencimientos():
    supabase = get_supabase_client()

    st.subheader("EPP próximos a vencer (vista v_epp_vencimientos)")

    try:
        data = supabase.table("v_epp_vencimientos").select("*").execute().data
    except Exception as e:
        st.error(f"Error al consultar vencimientos: {e}")
        return

    if not data:
        st.info("No hay EPP próximos a vencer.")
        return

    df = pd.DataFrame(data)
    st.dataframe(df, use_container_width=True)
