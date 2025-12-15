import hashlib

password = input("Ingresa la contraseña que quieres usar: ")
hash_value = hashlib.sha256(password.encode("utf-8")).hexdigest()
print("Copia este hash en la columna password_hash de Supabase:")
print(hash_value)
