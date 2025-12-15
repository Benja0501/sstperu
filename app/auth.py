import streamlit as st
import hashlib
from utils.supabase_client import get_supabase_client

def _hash_password(password: str) -> str:
    # Para el laboratorio usamos SHA-256 simple.
    # En producción se recomienda bcrypt/argon2.
    return hashlib.sha256(password.encode("utf-8")).hexdigest()

def autenticar_usuario():
    """Pantalla de login y validación contra tabla 'usuarios'."""
    if "usuario" in st.session_state and st.session_state.usuario is not None:
        return st.session_state.usuario

    st.title("🔐 Sistema SST Perú - Acceso")

    email = st.text_input("Email")
    password = st.text_input("Contraseña", type="password")

    if st.button("Iniciar sesión", type="primary"):
        if not email or not password:
            st.error("Ingresa email y contraseña.")
        else:
            supabase = get_supabase_client()
            pwd_hash = _hash_password(password)

            try:
                resp = (
                    supabase.table("usuarios")
                    .select("*")
                    .eq("email", email)
                    .eq("password_hash", pwd_hash)
                    .execute()
                )
                data = resp.data
                if data:
                    usuario = data[0]
                    st.session_state.usuario = usuario
                    st.success("✅ Acceso concedido")
                    st.rerun()
                else:
                    st.error("❌ Credenciales inválidas")
            except Exception as e:
                st.error(f"Error de autenticación: {e}")

    return None

def cerrar_sesion():
    if st.sidebar.button("🚪 Cerrar sesión"):
        st.session_state.clear()
        st.rerun()

def requerir_rol(roles_permitidos: list[str]):
    """Usar al inicio de cada módulo para validar el rol."""
    if "usuario" not in st.session_state or st.session_state.usuario is None:
        st.error("No autenticado")
        st.stop()

    rol = st.session_state.usuario.get("rol")
    if rol not in roles_permitidos:
        st.error(f"Acceso denegado. Rol requerido: {', '.join(roles_permitidos)}")
        st.stop()
