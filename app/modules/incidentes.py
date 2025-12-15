import streamlit as st
import pandas as pd
from datetime import datetime, date, time
import os

from utils.supabase_client import get_supabase_client
from utils.email_client import enviar_email
from auth import requerir_rol


def mostrar(usuario):
    requerir_rol(["admin", "sst", "supervisor"])

    st.title("🚨 Gestión de Incidentes")

    tab1, tab2 = st.tabs(["📝 Registrar incidente", "📋 Listar incidentes"])

    with tab1:
        registrar_incidente(usuario)

    with tab2:
        listar_incidentes()


def registrar_incidente(usuario):
    supabase = get_supabase_client()

    with st.form("form_incidente", clear_on_submit=True):
        st.subheader("Registro de incidente / accidente")

        col1, col2 = st.columns(2)

        with col1:
            tipo = st.selectbox(
                "Tipo",
                ["incidente", "accidente", "enfermedad_laboral"],
            )
            fecha = st.date_input(
                "Fecha del incidente",
                value=date.today()
            )
            hora = st.time_input(
                "Hora del incidente",
                value=datetime.now().time()
            )
            area = st.selectbox(
                "Área",
                ["Producción", "Almacén", "Oficinas", "Mantenimiento"],
            )
            puesto_trabajo = st.text_input("Puesto de trabajo")

        with col2:
            descripcion = st.text_area("Descripción del hecho")
            consecuencias = st.text_area(
                "Consecuencias (si las hubo)",
                help="Ejemplo: días perdidos, lesiones, daños materiales",
            )

        submitted = st.form_submit_button("💾 Registrar incidente")

        if submitted:
            if not descripcion:
                st.error("La descripción es obligatoria.")
                return

            fecha_hora = datetime.combine(fecha, hora)
            codigo = f"INC-{datetime.now().strftime('%Y%m%d%H%M%S')}"

            data = {
                "codigo": codigo,
                "tipo": tipo,
                "fecha_hora": fecha_hora.isoformat(),
                "area": area,
                "puesto_trabajo": puesto_trabajo or None,
                "descripcion": descripcion,
                "consecuencias": consecuencias or None,
                "supervisor_id": usuario["id"],
                "estado": "reportado",
            }

            try:
                supabase.table("incidentes").insert(data).execute()
                st.success(f"✅ Incidente registrado con código {codigo}")

                # ====== NOTIFICACIÓN POR CORREO ======
                email_alertas = os.getenv("ALERTAS_SST_EMAIL")

                if email_alertas:
                    cuerpo = (
                        "Se ha registrado un nuevo incidente/accidente en el sistema SST.\n\n"
                        f"Código: {codigo}\n"
                        f"Tipo: {tipo}\n"
                        f"Fecha y hora: {fecha_hora}\n"
                        f"Área: {area}\n"
                        f"Puesto de trabajo: {puesto_trabajo or 'N/A'}\n"
                        f"Registrado por: {usuario.get('nombre_completo', 'N/A')} ({usuario.get('email', '')})\n\n"
                        f"Descripción:\n{descripcion}\n\n"
                        f"Consecuencias:\n{consecuencias or 'N/A'}\n"
                    )

                    try:
                        enviar_email(
                            destinatarios=email_alertas,
                            asunto=f"[SST] Nuevo {tipo} registrado ({codigo})",
                            cuerpo_texto=cuerpo,
                        )
                        st.info("📧 Se envió una notificación del incidente por correo.")
                    except Exception as e:
                        st.warning(f"No se pudo enviar el correo de incidente: {e}")
                else:
                    st.info(
                        "No se ha configurado ALERTAS_SST_EMAIL en .env, "
                        "por eso no se envió correo."
                    )
                # =====================================

            except Exception as e:
                st.error(f"Error al registrar incidente: {e}")


def listar_incidentes():
    supabase = get_supabase_client()

    col1, col2 = st.columns(2)
    with col1:
        filtro_tipo = st.multiselect(
            "Filtrar por tipo",
            ["incidente", "accidente", "enfermedad_laboral"],
        )
    with col2:
        filtro_estado = st.selectbox(
            "Estado",
            ["todos", "reportado", "en_investigacion", "analizado", "cerrado"],
        )

    query = supabase.table("incidentes").select("*")

    if filtro_tipo:
        query = query.in_("tipo", filtro_tipo)
    if filtro_estado != "todos":
        query = query.eq("estado", filtro_estado)

    try:
        resp = query.order("fecha_hora", desc=True).execute()
        data = resp.data
    except Exception as e:
        st.error(f"Error al listar incidentes: {e}")
        return

    if not data:
        st.info("No hay incidentes registrados con esos filtros.")
        return

    df = pd.DataFrame(data)

    columnas = [
        "codigo",
        "tipo",
        "fecha_hora",
        "area",
        "puesto_trabajo",
        "descripcion",
        "estado",
    ]
    columnas_existentes = [c for c in columnas if c in df.columns]

    st.dataframe(df[columnas_existentes], use_container_width=True)
