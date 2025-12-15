import streamlit as st
import pandas as pd
import plotly.express as px
from datetime import date, datetime

from auth import autenticar_usuario, cerrar_sesion
from utils.supabase_client import get_supabase_client
from modules import (
    usuarios,
    riesgos,
    inspecciones,
    capacitaciones,
    incidentes,
    epp,
    documental,
    reportes,
)

st.set_page_config(
    page_title="Sistema SST Perú",
    layout="wide",
    initial_sidebar_state="expanded",
)


def mostrar_dashboard(usuario):
    st.title("🏠 Dashboard SST - Ley 29783")

    supabase = get_supabase_client()
    hoy = date.today()
    primer_dia_mes = hoy.replace(day=1)

    # Valores por defecto
    riesgos_pendientes = 0
    inspecciones_hoy = 0
    incidentes_mes = 0
    epp_por_vencer = 0

    df_riesgos = pd.DataFrame()
    df_incidentes = pd.DataFrame()

    # ---------- RIESGOS ----------
    try:
        resp_r = supabase.table("riesgos").select("*").execute()
        data_r = resp_r.data or []
        df_riesgos = pd.DataFrame(data_r)

        if not df_riesgos.empty:
            if "estado" in df_riesgos.columns:
                riesgos_pendientes = int(
                    (df_riesgos["estado"] == "pendiente").sum()
                )
    except Exception as e:
        st.warning(f"⚠️ No se pudieron cargar los riesgos: {e}")

    # ---------- INSPECCIONES ----------
    try:
        resp_i = supabase.table("inspecciones").select(
            "id, fecha_programada, fecha_realizada"
        ).execute()
        data_ins = resp_i.data or []
        df_ins = pd.DataFrame(data_ins)

        if not df_ins.empty:
            for col in ["fecha_programada", "fecha_realizada"]:
                if col in df_ins.columns:
                    df_ins[col] = pd.to_datetime(
                        df_ins[col], errors="coerce"
                    )

            inspecciones_hoy = int(
                (
                    (df_ins.get("fecha_programada", pd.Series([], dtype="datetime64[ns]")).dt.date == hoy)
                    | (df_ins.get("fecha_realizada", pd.Series([], dtype="datetime64[ns]")).dt.date == hoy)
                ).sum()
            )
    except Exception as e:
        st.warning(f"⚠️ No se pudieron cargar las inspecciones: {e}")

    # ---------- INCIDENTES ----------
    try:
        resp_inc = supabase.table("incidentes").select(
            "id, tipo, fecha_hora"
        ).execute()
        data_inc = resp_inc.data or []
        df_incidentes = pd.DataFrame(data_inc)

        if not df_incidentes.empty and "fecha_hora" in df_incidentes.columns:
            df_incidentes["fecha_hora"] = pd.to_datetime(
                df_incidentes["fecha_hora"], errors="coerce"
            )
            mask_mes = (
                (df_incidentes["fecha_hora"].dt.date >= primer_dia_mes)
                & (df_incidentes["fecha_hora"].dt.date <= hoy)
            )
            incidentes_mes = int(mask_mes.sum())
    except Exception as e:
        st.warning(f"⚠️ No se pudieron cargar los incidentes: {e}")

    # ---------- EPP POR VENCER ----------
    try:
        # La vista ya trae solo activos con vencimiento <= 30 días
        resp_epp = (
            supabase.table("v_epp_vencimientos").select("id").execute()
        )
        data_epp = resp_epp.data or []
        epp_por_vencer = len(data_epp)
    except Exception as e:
        st.warning(f"⚠️ No se pudieron cargar los EPP próximos a vencer: {e}")

    # ---------- MÉTRICAS SUPERIORES ----------
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("Riesgos pendientes", riesgos_pendientes)
    with col2:
        st.metric("Inspecciones hoy", inspecciones_hoy)
    with col3:
        st.metric("Incidentes en el mes", incidentes_mes)
    with col4:
        st.metric("EPP por vencer (≤30 días)", epp_por_vencer)

    st.markdown("---")

    # ---------- GRÁFICOS RÁPIDOS ----------
    col_a, col_b = st.columns(2)

    # Riesgos por área / nivel
    with col_a:
        st.subheader("Distribución de riesgos por área")
        if not df_riesgos.empty and "area" in df_riesgos.columns:
            df_area = (
                df_riesgos.groupby("area")
                .size()
                .reset_index(name="cantidad")
            )
            fig = px.bar(
                df_area,
                x="area",
                y="cantidad",
                title="Riesgos registrados por área",
            )
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("Aún no hay riesgos registrados para graficar.")

    # Incidentes por tipo en el mes
    with col_b:
        st.subheader("Incidentes por tipo (mes actual)")
        if (
            not df_incidentes.empty
            and "fecha_hora" in df_incidentes.columns
            and "tipo" in df_incidentes.columns
        ):
            df_inc_mes = df_incidentes[
                (df_incidentes["fecha_hora"].dt.date >= primer_dia_mes)
                & (df_incidentes["fecha_hora"].dt.date <= hoy)
            ]
            if not df_inc_mes.empty:
                df_tipo = (
                    df_inc_mes.groupby("tipo")
                    .size()
                    .reset_index(name="cantidad")
                )
                fig2 = px.pie(
                    df_tipo,
                    names="tipo",
                    values="cantidad",
                    title="Incidentes/accidentes por tipo (mes actual)",
                )
                st.plotly_chart(fig2, use_container_width=True)
            else:
                st.info("Sin incidentes en el mes actual.")
        else:
            st.info("Aún no hay incidentes registrados para graficar.")


def main():
    usuario = autenticar_usuario()
    if not usuario:
        st.stop()

    rol_usuario = (usuario.get("rol") or "").lower()

    # Sidebar
    st.sidebar.title(f"👤 {usuario.get('nombre_completo', '')}")
    st.sidebar.markdown(f"**Rol:** {rol_usuario.upper()}")
    cerrar_sesion()

    # Opciones de módulos (Usuarios solo para admin)
    modulos = ["🏠 Dashboard"]

    if rol_usuario == "admin":
        modulos.append("👥 Usuarios")

    modulos.extend(
        [
            "⚠️ Gestión de Riesgos",
            "📋 Inspecciones",
            "🎓 Capacitaciones",
            "🚨 Incidentes",
            "🛡️ Gestión de EPP",
            "📚 Documentos",
            "📊 Reportes",
        ]
    )

    modulo = st.sidebar.selectbox("Módulos", modulos)

    if modulo == "🏠 Dashboard":
        mostrar_dashboard(usuario)
    elif modulo == "👥 Usuarios":
        usuarios.mostrar(usuario)
    elif modulo == "⚠️ Gestión de Riesgos":
        riesgos.mostrar(usuario)
    elif modulo == "📋 Inspecciones":
        inspecciones.mostrar(usuario)
    elif modulo == "🎓 Capacitaciones":
        capacitaciones.mostrar(usuario)
    elif modulo == "🚨 Incidentes":
        incidentes.mostrar(usuario)
    elif modulo == "🛡️ Gestión de EPP":
        epp.mostrar(usuario)
    elif modulo == "📚 Documentos":
        documental.mostrar(usuario)
    elif modulo == "📊 Reportes":
        reportes.mostrar(usuario)


if __name__ == "__main__":
    main()
