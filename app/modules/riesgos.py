# app/modules/riesgos.py

import streamlit as st
import pandas as pd
import plotly.express as px

from utils.supabase_client import get_supabase_client
from auth import requerir_rol


def mostrar(usuario: dict):
    """
    Módulo de Gestión de Riesgos Laborales.
    """
    # Solo ciertos roles pueden acceder
    requerir_rol(["admin", "sst", "supervisor"])

    st.title("⚠️ Gestión de Riesgos Laborales")

    tab1, tab2, tab3 = st.tabs(
        ["📝 Registrar Riesgo", "📋 Listar Riesgos", "📊 Dashboard"]
    )

    with tab1:
        registrar_riesgo(usuario)

    with tab2:
        listar_riesgos()

    with tab3:
        dashboard_riesgos()


def registrar_riesgo(usuario: dict):
    """Formulario para registrar una evaluación de riesgo."""
    supabase = get_supabase_client()

    with st.form("form_riesgo", clear_on_submit=True):
        st.subheader("Matriz de Riesgo")

        col1, col2 = st.columns(2)
        with col1:
            area = st.selectbox(
                "Área",
                ["Producción", "Almacén", "Oficinas", "Mantenimiento"],
            )
            puesto = st.text_input("Puesto de trabajo")
            actividad = st.text_area("Actividad")
        with col2:
            peligro = st.text_area("Peligro identificado")
            tipo_peligro = st.selectbox(
                "Tipo de peligro",
                [
                    "Físico",
                    "Químico",
                    "Biológico",
                    "Ergonómico",
                    "Psicosocial",
                    "Mecánico",
                ],
            )

        st.markdown("### Evaluación de riesgo")
        col3, col4 = st.columns(2)
        with col3:
            probabilidad = st.slider("Probabilidad (1-5)", 1, 5, 3)
            severidad = st.slider("Severidad (1-5)", 1, 5, 3)

        # Solo para mostrar en la UI; en BD se calcula solo
        nivel_riesgo = probabilidad * severidad

        with col4:
            st.metric("NIVEL DE RIESGO", nivel_riesgo)
            if nivel_riesgo >= 15:
                st.error("🚨 RIESGO ALTO - Requiere control inmediato")
            elif nivel_riesgo >= 8:
                st.warning("⚠️ RIESGO MEDIO - Requiere control a corto plazo")
            else:
                st.success("✅ RIESGO BAJO")

        controles = st.text_area("Controles actuales")

        submitted = st.form_submit_button("💾 Guardar evaluación")

        if submitted:
            # OJO: NO mandamos nivel_riesgo porque es columna generada
            data = {
                "codigo": f"R-{pd.Timestamp.now().strftime('%Y%m%d%H%M%S')}",
                "area": area,
                "puesto_trabajo": puesto,
                "actividad": actividad,
                "peligro": peligro,
                "tipo_peligro": tipo_peligro,
                "probabilidad": probabilidad,
                "severidad": severidad,
                "controles_actuales": controles,
                "responsable_id": usuario["id"],
            }

            try:
                supabase.table("riesgos").insert(data).execute()
                st.success("✅ Riesgo registrado exitosamente")
            except Exception as e:
                st.error(f"Error al guardar riesgo: {e}")


def listar_riesgos():
    """Listado con filtros básicos de los riesgos registrados."""
    supabase = get_supabase_client()

    col1, col2 = st.columns([3, 1])
    with col1:
        filtro_area = st.multiselect(
            "Filtrar por área",
            ["Producción", "Almacén", "Oficinas", "Mantenimiento"],
        )
    with col2:
        filtro_estado = st.selectbox(
            "Estado",
            ["todos", "pendiente", "en_mitigacion", "controlado"],
        )

    query = supabase.table("riesgos").select("*")
    if filtro_area:
        query = query.in_("area", filtro_area)
    if filtro_estado != "todos":
        # comenta esta línea si tu tabla aún no tiene columna estado
        query = query.eq("estado", filtro_estado)

    resp = query.execute()

    if resp.data:
        df = pd.DataFrame(resp.data)
        st.dataframe(df, use_container_width=True)
    else:
        st.info("No se encontraron riesgos con los filtros seleccionados.")


def dashboard_riesgos():
    """Gráficos simples a partir de la tabla de riesgos."""
    supabase = get_supabase_client()
    resp = supabase.table("riesgos").select("*").execute()
    data = resp.data

    if not data:
        st.warning("No hay datos para mostrar aún.")
        return

    df = pd.DataFrame(data)

    st.subheader("Riesgos por área")
    df_area = df.groupby("area").size().reset_index(name="cantidad")

    fig1 = px.bar(
        df_area,
        x="area",
        y="cantidad",
        title="Riesgos por área",
    )
    st.plotly_chart(fig1, use_container_width=True)

    if "nivel_riesgo" in df.columns:
        st.subheader("Distribución por nivel de riesgo")
        df["rango_riesgo"] = pd.cut(
            df["nivel_riesgo"],
            bins=[0, 7, 14, 25],
            labels=["Bajo", "Medio", "Alto"],
        )

        conteo = df["rango_riesgo"].value_counts().sort_index()
        fig2 = px.pie(
            values=conteo.values,
            names=conteo.index,
            title="Distribución de nivel de riesgo",
        )
        st.plotly_chart(fig2, use_container_width=True)
    else:
        st.info(
            "La columna 'nivel_riesgo' no está disponible en la consulta (ver esquema en Supabase)."
        )
