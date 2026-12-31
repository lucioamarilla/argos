#!/bin/sh
# Argos: inventario de una PC con Linux.
#
# Qué lee: nombre del equipo, distribución y versión, kernel, paquetes instalados (dpkg o rpm),
# snaps y flatpaks. El identificador es un resumen (SHA-256) de /etc/machine-id.
# No lee documentos, contraseñas, historial ni claves. No usa la red. No cambia nada.
#
# Uso:  sh argos-inventario.sh [-g GRUPO] [-o ARCHIVO.json]
set -u
LC_ALL=C
export LC_ALL

grupo="Sin grupo"
salida=""
while getopts "g:o:" opcion; do
    case $opcion in
        g) grupo=$OPTARG ;;
        o) salida=$OPTARG ;;
        *) echo "Uso: sh argos-inventario.sh [-g GRUPO] [-o ARCHIVO.json]" >&2; exit 2 ;;
    esac
done

tmp=$(mktemp -d) || exit 1
trap 'rm -rf "$tmp"' EXIT INT TERM
: > "$tmp/programas"; : > "$tmp/paquetes"; : > "$tmp/avisos"
tab=$(printf '\t')

aviso() { printf '%s\n' "$1" >> "$tmp/avisos"; }
programa() { printf '%s\t%s\t%s\n' "$1" "$2" "$3" >> "$tmp/programas"; }
# Texto seguro dentro de JSON: sin caracteres de control y con comillas escapadas.
# Se corta antes de escapar, y si el corte parte una letra se descarta el pedazo.
utf8() { if command -v iconv >/dev/null 2>&1; then iconv -c -f UTF-8 -t UTF-8; else cat; fi; }
escapar() { printf '%s' "$1" | tr -d '\000-\037' | cut -c1-"${2:-200}" | utf8 | sed 's/\\/\\\\/g; s/"/\\"/g' | tr -d '\n'; }

sistema=""; version=""
if [ -r /etc/os-release ]; then
    sistema=$(. /etc/os-release; printf '%s' "${ID:-}")
    version=$(. /etc/os-release; printf '%s' "${VERSION_ID:-}")
else
    aviso "No se pudo leer /etc/os-release"
fi

equipo=$(uname -n)
if [ -r /etc/machine-id ] && [ -s /etc/machine-id ]; then
    identificador=$(sha256sum /etc/machine-id | cut -c1-32)
else
    identificador=$(printf '%s' "$equipo" | sha256sum | cut -c1-32)
    aviso "No se pudo leer /etc/machine-id: el identificador sale del nombre"
fi

kernel=$(uname -r)
kernel_paquete=""

if command -v dpkg-query >/dev/null 2>&1; then
    # estado, paquete, paquete fuente, versión de la fuente, versión
    if dpkg-query -W -f='${db:Status-Abbrev}\t${binary:Package}\t${source:Package}\t${source:Version}\t${Version}\n' \
            > "$tmp/dpkg" 2>/dev/null; then
        # Todo lo que tiene archivos en disco, también lo que quedó a medio configurar.
        awk -F'\t' '$1 ~ /^.[^nc]/' "$tmp/dpkg" > "$tmp/instalados"
    else
        aviso "No se pudo leer la lista de paquetes"; : > "$tmp/instalados"
    fi

    # De qué repositorio salió cada paquete. Sin apt-cache no se puede saber.
    : > "$tmp/origen"
    if command -v apt-cache >/dev/null 2>&1; then
        apt-cache policy > "$tmp/repos" 2>/dev/null
        cut -f2 "$tmp/instalados" | xargs apt-cache policy > "$tmp/politica" 2>/dev/null
        awk '
            FILENAME == ARGV[1] {
                if ($1 ~ /^-?[0-9]+$/) { clave = $2 " " $3 }
                else if ($1 == "release" && match($0, /o=[^,]*/)) { dueno[clave] = substr($0, RSTART + 2, RLENGTH - 2) }
                next
            }
            /^[^ ].*:$/ { paquete = substr($0, 1, length($0) - 1); actual = 0; otras = 0; next }
            $1 == "***" { actual = 1; next }
            actual && $1 ~ /^-?[0-9]+$/ {
                if ($2 ~ /^\//) next
                o = dueno[$2 " " $3]
                if (!(paquete in origen)) origen[paquete] = (o ~ /^(Ubuntu|UbuntuESM|UbuntuESMApps|Debian|Debian Backports)$/) ? "distro" : "fabricante"
                next
            }
            # Otra versión en la tabla: de qué repositorio es.
            actual { actual = 0 }
            $1 ~ /^-?[0-9]+$/ && $2 ~ /^http/ {
                o = dueno[$2 " " $3]
                if (o ~ /^(Ubuntu|Debian)/) vieja[paquete] = 1
            }
            END {
                for (p in origen) print p "\t" origen[p]
                # Versión que ya no está en ningún repositorio, de un paquete de la distribución.
                for (p in vieja) if (!(p in origen)) print p "\tdistro"
            }
        ' "$tmp/repos" "$tmp/politica" > "$tmp/origen" || aviso "No se pudo saber de dónde salió cada paquete"
        [ -s "$tmp/origen" ] || aviso "No se pudo saber de dónde salió cada paquete"
    else
        aviso "No hay apt-cache: no se sabe de dónde salió cada paquete"
    fi

    # Los paquetes de la distribución van como "paquetes"; el resto, como programas.
    awk -F'\t' -v prog="$tmp/programas" -v paq="$tmp/paquetes" -v arq="$(dpkg --print-architecture 2>/dev/null)" '
        FILENAME == ARGV[1] { origen[$1] = $2; next }
        {
            # apt-cache escribe sin ":arquitectura" los paquetes de la propia.
            nombre = $2; o = origen[nombre]
            if (o == "") { corto = nombre; sub(":" arq "$", "", corto); o = origen[corto] }
            sub(/:.*/, "", nombre)
            if ($5 ~ /snap/ && (nombre == "firefox" || nombre == "thunderbird")) next  # puente a snap
            if (o == "distro") {
                if (nombre ~ /^(firefox|firefox-esr|7zip|7zip-standalone|p7zip|p7zip-full)$/)
                    print nombre "\t" $5 "\tdistro" >> prog
                else
                    print $3 "\t" $4 >> paq
            } else
                print nombre "\t" $5 "\t" o >> prog
        }
    ' "$tmp/origen" "$tmp/instalados" || aviso "No se pudo armar la lista de paquetes"

    for imagen in "linux-image-$kernel" "linux-image-unsigned-$kernel"; do
        kernel_paquete=$(awk -F'\t' -v p="$imagen" '$2 == p || index($2, p ":") == 1 { print $4; exit }' "$tmp/instalados")
        [ -n "$kernel_paquete" ] && break
    done
    [ -n "$kernel_paquete" ] || aviso "No se pudo saber la versión del kernel en uso"

elif command -v rpm >/dev/null 2>&1; then
    if rpm -qa --qf '%{NAME}\t%{SOURCERPM}\t%{EPOCHNUM}:%{VERSION}-%{RELEASE}\t%{VENDOR}\n' > "$tmp/rpm" 2>/dev/null; then
        awk -F'\t' -v prog="$tmp/programas" -v paq="$tmp/paquetes" '
            $1 == "gpg-pubkey" { next }
            $4 ~ /^(Red Hat|Rocky|AlmaLinux|CentOS)/ { print $1 "\t" $3 >> paq; next }
            { print $1 "\t" $3 "\tfabricante" >> prog }
        ' "$tmp/rpm"
    else
        aviso "No se pudo leer la lista de paquetes"
    fi
    kernel_paquete=$(rpm -q --qf '%{EPOCHNUM}:%{VERSION}-%{RELEASE}' "kernel-core-$kernel" 2>/dev/null) || kernel_paquete=""
    [ -n "$kernel_paquete" ] || aviso "No se pudo saber la versión del kernel en uso"
else
    aviso "No hay dpkg ni rpm: no se pudieron leer los paquetes"
fi

if command -v snap >/dev/null 2>&1; then
    if snap list > "$tmp/snap" 2>/dev/null; then
        # Las bases y el propio snapd no son programas.
        awk 'NR > 1 && $NF !~ /(^|,)(base|snapd|core)(,|$)/ { print $1 "\t" $2 "\tsnap" }' "$tmp/snap" >> "$tmp/programas"
    else
        aviso "No se pudo leer la lista de snaps"
    fi
fi

if command -v flatpak >/dev/null 2>&1; then
    if flatpak list --app --columns=name,version > "$tmp/flatpak" 2>/dev/null; then
        awk -F'\t' '$1 != "" && $1 != "Name" { print $1 "\t" $2 "\tflatpak" }' "$tmp/flatpak" >> "$tmp/programas"
    else
        aviso "No se pudo leer la lista de flatpaks"
    fi
fi

if [ ! -s "$tmp/paquetes" ]; then
    aviso "No se juntó ningún paquete del sistema"
fi

[ -n "$salida" ] || salida="argos-$(printf '%s' "$equipo" | tr -c 'A-Za-z0-9._-' '_').json"

# Sin salto de línea ni comas sobrantes: cada lista se une con comas.
juntar() { awk 'NR > 1 { printf ",\n" } { printf "  %s", $0 }'; }
{
    printf '{\n'
    printf ' "identificador": "%s",\n' "$identificador"
    printf ' "equipo": "%s",\n' "$(escapar "$equipo" 128)"
    printf ' "grupo": "%s",\n' "$(escapar "$grupo" 128)"
    printf ' "sistema": "%s",\n' "$(escapar "$sistema" 50)"
    printf ' "version_sistema": "%s",\n' "$(escapar "$version" 50)"
    printf ' "fecha_inventario": "%s",\n' "$(date +%Y-%m-%d)"
    printf ' "kernel": "%s",\n' "$(escapar "$kernel" 100)"
    printf ' "kernel_paquete": "%s",\n' "$(escapar "$kernel_paquete" 100)"
    printf ' "programas": [\n'
    sort -u "$tmp/programas" | while IFS= read -r linea; do
        nombre=${linea%%"$tab"*}; resto=${linea#*"$tab"}
        v=${resto%%"$tab"*}; o=${resto#*"$tab"}
        printf '{"programa":"%s","version":"%s","origen":"%s"}\n' \
            "$(escapar "$nombre" 200)" "$(escapar "$v" 100)" "$(escapar "$o" 30)"
    done | juntar
    printf '\n ],\n "paquetes": [\n'
    sort -u "$tmp/paquetes" | awk -F'\t' '{ gsub(/["\\]/, ""); printf "[\"%s\",\"%s\"]\n", $1, $2 }' | juntar
    printf '\n ],\n "avisos": [\n'
    while IFS= read -r linea; do
        printf '"%s"\n' "$(escapar "$linea" 200)"
    done < "$tmp/avisos" | juntar
    printf '\n ]\n}\n'
} > "$salida" || { echo "No se pudo escribir $salida: no hay inventario nuevo." >&2; exit 1; }

echo "Listo: $salida"
echo "Programas: $(sort -u "$tmp/programas" | wc -l). Paquetes: $(sort -u "$tmp/paquetes" | wc -l). Avisos: $(wc -l < "$tmp/avisos")."
echo "Subilo en Argos, en 'Cargar equipos'."
