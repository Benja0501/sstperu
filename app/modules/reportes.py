import os
import io
from datetime import date, datetime

import streamlit as st
import pandas as pd
import plotly.express as px

from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from reportlab.lib.units import cm
from reportlab.lib.utils import ImageReader

from utils.supabase_client import get_supabase_client
from utils.email_client import enviar_email
from auth import requerir_rol


def mostrar(usuario):
    requerir_rol(["admin", "sst", "gerente"])

    st.title("📊 Reportes SST")

    tab1, tab2, tab3, tab4 = st.tabs(
        [
            "📌 Resumen general",
            "⚖️ Indicadores legales",
            "📄 Reporte SUNAFIL",
            "📤 Enviar por correo",
        ]
    )

    with tab1:
        resumen_general()

    with tab2:
        indicadores_legales()

    with tab3:
        reporte_sunafil()

    with tab4:
        st.subheader("Enviar resumen por correo")
        st.write(
            "Este botón envía un resumen general del sistema al correo configurado "
            "en ALERTAS_SST_EMAIL."
        )
        if st.button("📧 Enviar resumen ahora"):
            enviar_resumen_por_correo()


# ---------- HELPERS COMUNES ----------

def _obtener_resumen():
    """Devuelve un diccionario con los totales de cada módulo."""
    supabase = get_supabase_client()

    def contar(tabla):
        try:
            data = supabase.table(tabla).select("id").execute().data
            return len(data or [])
        except Exception:
            return 0

    return {
        "riesgos": contar("riesgos"),
        "inspecciones": contar("inspecciones"),
        "hallazgos": contar("hallazgos"),
        "incidentes": contar("incidentes"),
        "capacitaciones": contar("capacitaciones"),
        "documentos": contar("documentos"),
        "epp": contar("epp_asignaciones"),
    }


def generar_graficos():
    """
    Genera los mismos gráficos que el dashboard:
    - Riesgos por área (barra)
    - Incidentes por tipo en el mes actual (torta)
    Devuelve (fig_riesgos, fig_incidentes), pudiendo ser None si no hay datos.
    """
    supabase = get_supabase_client()
    hoy = date.today()
    primer_dia_mes = hoy.replace(day=1)

    fig_riesgos = None
    fig_incidentes = None

    # ---- Riesgos por área ----
    try:
        data_r = supabase.table("riesgos").select("area").execute().data or []
        df_r = pd.DataFrame(data_r)
        if not df_r.empty and "area" in df_r.columns:
            df_area = df_r.groupby("area").size().reset_index(name="cantidad")
            fig_riesgos = px.bar(
                df_area,
                x="area",
                y="cantidad",
                title="Riesgos registrados por área",
            )
    except Exception:
        pass

    # ---- Incidentes por tipo (mes actual) ----
    try:
        data_inc = (
            supabase.table("incidentes")
            .select("tipo, fecha_hora")
            .execute()
            .data
        ) or []
        df_inc = pd.DataFrame(data_inc)
        if not df_inc.empty and "fecha_hora" in df_inc.columns:
            df_inc["fecha_hora"] = pd.to_datetime(
                df_inc["fecha_hora"], errors="coerce"
            )
            df_mes = df_inc[
                (df_inc["fecha_hora"].dt.date >= primer_dia_mes)
                & (df_inc["fecha_hora"].dt.date <= hoy)
            ]
            if not df_mes.empty and "tipo" in df_mes.columns:
                df_tipo = (
                    df_mes.groupby("tipo")
                    .size()
                    .reset_index(name="cantidad")
                )
                fig_incidentes = px.pie(
                    df_tipo,
                    names="tipo",
                    values="cantidad",
                    title="Incidentes/accidentes por tipo (mes actual)",
                )
    except Exception:
        pass

    return fig_riesgos, fig_incidentes


def generar_pdf_resumen():
    """
    Genera un PDF en memoria con:
    - Totales del resumen general
    - Gráfico de riesgos por área
    - Gráfico de incidentes por tipo (mes actual)
    Devuelve un BytesIO listo para descargar.
    """
    totales = _obtener_resumen()
    fig_riesgos, fig_incidentes = generar_graficos()

    buffer = io.BytesIO()
    c = canvas.Canvas(buffer, pagesize=A4)
    width, height = A4

    y = height - 2 * cm

    # Título
    c.setFont("Helvetica-Bold", 16)
    c.drawString(2 * cm, y, "Reporte SST - Resumen General")
    y -= 1 * cm

    # Fecha
    c.setFont("Helvetica", 10)
    c.drawString(2 * cm, y, datetime.now().strftime("Generado el %Y-%m-%d %H:%M"))
    y -= 1.5 * cm

    # Totales
    line_height = 0.6 * cm
    lineas = [
        f"Riesgos evaluados: {totales['riesgos']}",
        f"Inspecciones: {totales['inspecciones']}",
        f"Hallazgos: {totales['hallazgos']}",
        f"Incidentes/Accidentes: {totales['incidentes']}",
        f"Capacitaciones: {totales['capacitaciones']}",
        f"Documentos SST: {totales['documentos']}",
        f"EPP asignados: {totales['epp']}",
    ]
    for linea in lineas:
        c.drawString(2 * cm, y, linea)
        y -= line_height

    y -= 0.8 * cm

    # Función auxiliar para dibujar un gráfico Plotly como imagen
    def dibujar_figura(fig, current_y):
        if fig is None:
            return current_y

        # Exportar la figura a PNG (usa kaleido)
        img_bytes = fig.to_image(format="png")
        img = ImageReader(io.BytesIO(img_bytes))

        img_width = width - 4 * cm
        img_height = img_width * 0.5  # proporción aproximada

        # Si no hay espacio, nueva página
        if current_y - img_height < 2 * cm:
            c.showPage()
            current_y = height - 2 * cm

        c.drawImage(
            img,
            2 * cm,
            current_y - img_height,
            width=img_width,
            height=img_height,
            preserveAspectRatio=True,
            mask="auto",
        )

        current_y -= img_height + 1 * cm
        return current_y

    # Dibujar gráficos
    y = dibujar_figura(fig_riesgos, y)
    y = dibujar_figura(fig_incidentes, y)

    c.showPage()
    c.save()
    buffer.seek(0)
    return buffer


# ---------- RESUMEN GENERAL ----------

def resumen_general():
    totales = _obtener_resumen()

    st.subheader("Resumen de módulos")

    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric("Riesgos evaluados", totales["riesgos"])
        st.metric("Inspecciones", totales["inspecciones"])
        st.metric("Hallazgos", totales["hallazgos"])
    with col2:
        st.metric("Incidentes/Accidentes", totales["incidentes"])
        st.metric("Capacitaciones", totales["capacitaciones"])
    with col3:
        st.metric("Documentos SST", totales["documentos"])
        st.metric("EPP asignados", totales["epp"])

    st.info(
        "Este resumen se alimenta directamente de las tablas del sistema "
        "(riesgos, inspecciones, hallazgos, incidentes, capacitaciones, documentos, epp_asignaciones)."
    )

    st.markdown("---")
    st.subheader("📄 Exportar reporte")

    pdf_buffer = generar_pdf_resumen()

    st.download_button(
        label="⬇️ Descargar reporte en PDF",
        data=pdf_buffer,
        file_name="reporte_sst_resumen.pdf",
        mime="application/pdf",
    )


# ---------- INDICADORES LEGALES ----------

def indicadores_legales():
    st.subheader("Indicadores TF y TS (cálculo simple)")

    col1, col2 = st.columns(2)

    with col1:
        incidentes = st.number_input(
            "Número de accidentes con tiempo perdido (periodo)",
            min_value=0,
            value=0,
            step=1,
        )
        dias_perdidos = st.number_input(
            "Días perdidos por accidentes (periodo)",
            min_value=0,
            value=0,
            step=1,
        )

    with col2:
        horas_hombre = st.number_input(
            "Horas hombre trabajadas en el periodo",
            min_value=0,
            value=0,
            step=1,
            help="Suma de horas trabajadas por todos los trabajadores en el periodo.",
        )

    if horas_hombre > 0:
        tf = (incidentes * 1_000_000) / horas_hombre
        ts = (dias_perdidos * 1_000_000) / horas_hombre
    else:
        tf = ts = 0

    st.markdown("### Resultados")
    col3, col4 = st.columns(2)
    with col3:
        st.metric("TF - Tasa de Frecuencia", f"{tf:.2f}")
    with col4:
        st.metric("TS - Tasa de Severidad", f"{ts:.2f}")

    st.caption(
        "Fórmulas:\n\n"
        "- TF = (N° de accidentes con tiempo perdido × 1,000,000) / Horas hombre trabajadas\n"
        "- TS = (Días perdidos × 1,000,000) / Horas hombre trabajadas"
    )


# ---------- REPORTE SUNAFIL ----------

def reporte_sunafil():
    supabase = get_supabase_client()

    st.subheader("Vista consolidada tipo SUNAFIL")

    try:
        data = (
            supabase.table("v_reporte_legal_sunafil")
            .select("*")
            .execute()
            .data
        )
    except Exception as e:
        st.error(f"Error al consultar vista v_reporte_legal_sunafil: {e}")
        return

    if not data:
        st.info("No hay datos en la vista de reporte legal.")
        return

    df = pd.DataFrame(data)
    st.dataframe(df, use_container_width=True)


# ---------- ENVIAR RESUMEN POR CORREO ----------

def enviar_resumen_por_correo():
    """Envia por correo el resumen general a ALERTAS_SST_EMAIL."""
    email_dest = os.getenv("ALERTAS_SST_EMAIL")

    if not email_dest:
        st.error(
            "No se ha configurado ALERTAS_SST_EMAIL en el archivo .env. "
            "Agrega esa variable para poder enviar correos."
        )
        return

    totales = _obtener_resumen()

    cuerpo = (
        "Resumen actual del sistema SST:\n\n"
        f"- Riesgos evaluados: {totales['riesgos']}\n"
        f"- Inspecciones: {totales['inspecciones']}\n"
        f"- Hallazgos: {totales['hallazgos']}\n"
        f"- Incidentes/Accidentes: {totales['incidentes']}\n"
        f"- Capacitaciones: {totales['capacitaciones']}\n"
        f"- Documentos SST: {totales['documentos']}\n"
        f"- EPP asignados: {totales['epp']}\n"
    )

    try:
        enviar_email(
            destinatarios=email_dest,
            asunto="[SST] Resumen general del sistema",
            cuerpo_texto=cuerpo,
        )
        st.success(f"📧 Resumen enviado correctamente a {email_dest}.")
    except Exception as e:
        st.error(f"Error al enviar el resumen por correo: {e}")
