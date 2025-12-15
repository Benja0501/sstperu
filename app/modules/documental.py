import streamlit as st
import pandas as pd
from datetime import date

from utils.supabase_client import get_supabase_client
from auth import requerir_rol


def mostrar(usuario):
    requerir_rol(["admin", "sst"])

    st.title("📚 Gestión Documental SST")

    tab1, tab2 = st.tabs(["📝 Registrar documento", "📋 Listar documentos"])

    with tab1:
        registrar_documento(usuario)

    with tab2:
        listar_documentos()


def registrar_documento(usuario):
    supabase = get_supabase_client()

    st.subheader("Registrar documento SST")

    with st.form("form_documento", clear_on_submit=True):
        codigo = st.text_input("Código del documento (ej. SST-P-001)")
        titulo = st.text_input("Título")
        tipo = st.selectbox(
            "Tipo",
            [
                "manual",
                "procedimiento",
                "politica",
                "plan_emergencia",
                "informe_auditoria",
            ],
        )
        version = st.text_input("Versión", value="1.0")
        archivo_url = st.text_input(
            "Ruta o URL del archivo",
            help="Puedes colocar una ruta de red, carpeta compartida o URL de almacenamiento.",
        )
        fecha_vigencia = st.date_input("Fecha de vigencia", value=date.today())
        aprobado = st.checkbox("Aprobado", value=True)

        submitted = st.form_submit_button("💾 Guardar documento")

        if submitted:
            if not codigo or not titulo or not archivo_url:
                st.error("Código, título y archivo son obligatorios.")
                return

            data = {
                "codigo": codigo,
                "titulo": titulo,
                "tipo": tipo,
                "version": version,
                "archivo_url": archivo_url,
                "fecha_vigencia": fecha_vigencia.isoformat(),
                "responsable_id": usuario["id"],
                "aprobado": aprobado,
            }

            try:
                supabase.table("documentos").insert(data).execute()
                st.success("✅ Documento registrado correctamente.")
            except Exception as e:
                st.error(f"Error al registrar documento: {e}")


def listar_documentos():
    supabase = get_supabase_client()

    st.subheader("Documentos registrados")

    try:
        data = (
            supabase.table("documentos")
            .select("*")
            .order("fecha_vigencia", desc=True)
            .execute()
            .data
        )
    except Exception as e:
        st.error(f"Error al listar documentos: {e}")
        return

    if not data:
        st.info("No hay documentos registrados.")
        return

    df = pd.DataFrame(data)

    columnas = [
        "codigo",
        "titulo",
        "tipo",
        "version",
        "fecha_vigencia",
        "aprobado",
        "archivo_url",
    ]
    columnas_existentes = [c for c in columnas if c in df.columns]

    st.dataframe(df[columnas_existentes], use_container_width=True)
