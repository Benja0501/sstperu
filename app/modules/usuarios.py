import streamlit as st
import pandas as pd
import hashlib

from utils.supabase_client import get_supabase_client
from auth import requerir_rol


def _hash_password(password: str) -> str:
    """Mismo hash que en auth.py (SHA-256)."""
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


def mostrar(usuario):
    # Solo admin puede administrar usuarios
    requerir_rol(["admin"])

    st.title("👥 Gestión de Usuarios")

    tab1, tab2 = st.tabs(["➕ Crear usuario", "📋 Listar usuarios"])

    with tab1:
        crear_usuario()

    with tab2:
        listar_usuarios()


def crear_usuario():
    supabase = get_supabase_client()

    st.subheader("Crear nuevo usuario")

    roles_opciones = {
        "Administrador (admin)": "admin",
        "Responsable SST (sst)": "sst",
        "Supervisor": "supervisor",
        "Trabajador": "trabajador",
        "Gerente": "gerente",
    }

    with st.form("form_crear_usuario", clear_on_submit=True):
        nombre = st.text_input("Nombre completo")
        email = st.text_input("Email")
        rol_label = st.selectbox("Rol", list(roles_opciones.keys()))
        area = st.text_input("Área (opcional)")
        activo = st.checkbox("Activo", value=True)

        st.markdown("### Contraseña")
        password = st.text_input("Contraseña", type="password")
        password2 = st.text_input("Repetir contraseña", type="password")

        submitted = st.form_submit_button("💾 Crear usuario")

        if submitted:
            # Validaciones básicas
            if not nombre or not email or not password or not password2:
                st.error("Nombre, email y contraseña son obligatorios.")
                return

            if password != password2:
                st.error("Las contraseñas no coinciden.")
                return

            rol = roles_opciones[rol_label]
            password_hash = _hash_password(password)

            data = {
                "email": email,
                "password_hash": password_hash,
                "nombre_completo": nombre,
                "rol": rol,
                "area": area or None,
                "activo": activo,
            }

            try:
                supabase.table("usuarios").insert(data).execute()
                st.success(f"✅ Usuario '{nombre}' creado correctamente.")
            except Exception as e:
                st.error(f"Error al crear usuario: {e}")


def listar_usuarios():
    supabase = get_supabase_client()

    st.subheader("Usuarios registrados")

    col1, col2 = st.columns(2)
    with col1:
        filtro_rol = st.multiselect(
            "Filtrar por rol",
            ["admin", "sst", "supervisor", "trabajador", "gerente"],
        )
    with col2:
        filtro_activo = st.selectbox(
            "Estado",
            ["todos", "activos", "inactivos"],
        )

    query = supabase.table("usuarios").select(
        "id, email, nombre_completo, rol, area, activo, fecha_registro"
    )

    if filtro_rol:
        query = query.in_("rol", filtro_rol)

    if filtro_activo == "activos":
        query = query.eq("activo", True)
    elif filtro_activo == "inactivos":
        query = query.eq("activo", False)

    try:
        data = (
            query.order("fecha_registro", desc=True)
            .execute()
            .data
        )
    except Exception as e:
        st.error(f"Error al listar usuarios: {e}")
        return

    if not data:
        st.info("No hay usuarios con esos filtros.")
        return

    df = pd.DataFrame(data)

    columnas = [
        "nombre_completo",
        "email",
        "rol",
        "area",
        "activo",
        "fecha_registro",
    ]
    columnas_existentes = [c for c in columnas if c in df.columns]

    st.dataframe(df[columnas_existentes], use_container_width=True)
