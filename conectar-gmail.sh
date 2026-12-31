#!/bin/sh
# Conecta el envío de correos con Gmail. La clave se escribe acá y queda solo en .env (fuera de Git).
#   sh conectar-gmail.sh
set -eu
cd "$(dirname "$0")"
cuenta=argossupportit@gmail.com
env_file=${ARGOS_ENV:-.env}
[ -f "$env_file" ] || { echo "No existe $env_file" >&2; exit 1; }

printf 'Contraseña de aplicación de %s (no se ve al escribir): ' "$cuenta"
stty -echo 2>/dev/null || true
read -r clave
stty echo 2>/dev/null || true
echo
clave=$(printf '%s' "$clave" | tr -d ' ')
case $clave in
    ????????????????) case $clave in *[!a-zA-Z]*) mal=1 ;; *) mal= ;; esac ;;
    *) mal=1 ;;
esac
[ -z "$mal" ] || { echo "No parece una contraseña de aplicación: son 16 letras. No cambié nada." >&2; exit 1; }

copia=$(mktemp)
cp "$env_file" "$copia"
trap 'rm -f "$copia"' EXIT
# Saca la configuración anterior (buzón de prueba y bloque comentado) y escribe la de Gmail.
grep -v -E '^#?ARGOS_(SMTP_[A-Z]+|CORREO_ORIGEN|CORREO_SOPORTE)=|^# (Envío real|estas líneas|Correo de prueba)' "$copia" > "$env_file"
cat >> "$env_file" <<FIN
ARGOS_SMTP_HOST=smtp.gmail.com
ARGOS_SMTP_PUERTO=587
ARGOS_SMTP_SEGURIDAD=starttls
ARGOS_SMTP_USUARIO=$cuenta
ARGOS_SMTP_CLAVE=$clave
ARGOS_CORREO_ORIGEN=$cuenta
ARGOS_CORREO_SOPORTE=$cuenta
FIN
chmod 600 "$env_file"
[ -z "${ARGOS_SIN_PROBAR:-}" ] || exit 0

echo "Probando: me mando un correo a $cuenta…"
if docker compose up -d --wait api >/dev/null 2>&1 && docker compose exec -T api python -c \
    'from app import correo; correo.enviar(correo.soporte(), "Argos: prueba de envío", "El correo de Argos funciona.")' >/dev/null 2>&1
then
    echo "Listo. Revisá la bandeja de $cuenta."
else
    cp "$copia" "$env_file"
    docker compose up -d --wait api >/dev/null 2>&1 || true
    echo "No se pudo enviar (revisá la contraseña). Dejé la configuración como estaba." >&2
    exit 1
fi
