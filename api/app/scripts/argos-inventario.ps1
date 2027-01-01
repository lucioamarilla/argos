# Argos: inventario de una PC con Windows.
#
# Qué lee: nombre del equipo, versión de Windows con su número de revisión y los programas
# que figuran en "desinstalar" del registro (64 bits, 32 bits y de los usuarios con sesión abierta).
# El identificador es un resumen (SHA-256) del identificador de la instalación.
# No lee documentos, contraseñas, historial ni claves de licencia. No usa la red. No cambia nada.
# No usa Win32_Product, porque puede disparar reparaciones.
#
# Uso:  powershell -ExecutionPolicy Bypass -File .\argos-inventario.ps1 -Grupo "Administración"
param(
    [string]$Grupo = "Sin grupo",
    [string]$Salida = ""
)
$ErrorActionPreference = "Stop"
$avisos = New-Object System.Collections.Generic.List[string]

function Cortar([object]$texto, [int]$largo) {
    $t = ([string]$texto) -replace '[\x00-\x1F\x7F]', ''
    $t = $t.Trim()
    if ($t.Length -gt $largo) { $t = $t.Substring(0, $largo) }
    return $t
}

$sistema = ""; $version = ""; $compilacion = ""
try {
    $so = Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion'
    $build = [int]$so.CurrentBuild
    if ($so.InstallationType -like 'Server*') {
        $sistema = "windows server"
        if ($so.ProductName -match 'Server (\d{4}( R2)?)') { $version = $Matches[1] }
    } else {
        $sistema = if ($build -ge 22000) { "windows 11" } else { "windows 10" }
        $version = if ($so.DisplayVersion) { $so.DisplayVersion } else { [string]$so.ReleaseId }
    }
    if ($null -ne $so.UBR) { $compilacion = "10.0.$build.$($so.UBR)" }
    else { $avisos.Add("No se pudo leer el número de revisión de Windows") }
} catch {
    $avisos.Add("No se pudo leer la versión de Windows")
}

try {
    $guid = (Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Cryptography').MachineGuid
} catch {
    $guid = $env:COMPUTERNAME
    $avisos.Add("No se pudo leer el identificador de la instalación: sale del nombre")
}
$sha = [System.Security.Cryptography.SHA256]::Create()
$bytes = $sha.ComputeHash([System.Text.Encoding]::UTF8.GetBytes([string]$guid))
$identificador = (($bytes | ForEach-Object { $_.ToString("x2") }) -join '').Substring(0, 32)

$claves = @(
    'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall',
    'HKLM:\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall'
)
# Programas instalados "solo para mí": hay uno por usuario. Se leen los perfiles que Windows ya
# tiene cargados; los demás no se abren (haría falta modificar el registro) y se avisa.
try {
    $cargados = @(Get-ChildItem 'Registry::HKEY_USERS' |
        Where-Object { $_.PSChildName -match '^S-1-(5-21|12-1)-[\d-]+$' } | ForEach-Object { $_.PSChildName })
    foreach ($sid in $cargados) {
        $claves += "Registry::HKEY_USERS\$sid\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"
    }
    $perfiles = @(Get-ChildItem 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion\ProfileList' |
        Where-Object { $_.PSChildName -match '^S-1-(5-21|12-1)-' })
    $sinLeer = @($perfiles | Where-Object { $cargados -notcontains $_.PSChildName }).Count
    if ($sinLeer -gt 0) {
        $avisos.Add("No se leyeron los programas instalados solo para $sinLeer usuario(s) sin sesión abierta")
    }
} catch {
    $avisos.Add("No se pudieron leer los programas instalados por usuario")
}
# Los ocultos ("componentes del sistema") se saltean salvo que sean de los que Argos evalúa.
$evaluados = 'Chrome|Edge|Firefox|Thunderbird|7-Zip|Acrobat|WinRAR|Notepad\+\+|PostgreSQL|Apache HTTP|nginx|^Zoom|TeamViewer|AnyDesk|LibreOffice|VLC|^Java'

$programas = @{}
foreach ($clave in $claves) {
    if (-not (Test-Path $clave)) { continue }
    try {
        foreach ($entrada in Get-ChildItem $clave) {
            try { $p = Get-ItemProperty $entrada.PSPath } catch {
                $avisos.Add("No se pudo leer una entrada de programas"); continue
            }
            # Sin nombre, componentes del sistema y parches de otro programa no son programas.
            if (-not $p.DisplayName -or $p.ParentKeyName) { continue }
            if ($p.SystemComponent -eq 1 -and $p.DisplayName -notmatch $evaluados) { continue }
            $nombre = Cortar $p.DisplayName 200
            $v = Cortar $p.DisplayVersion 100
            $programas["$nombre|$v"] = [ordered]@{ programa = $nombre; version = $v; origen = "" }
        }
    } catch {
        $avisos.Add("No se pudo leer $clave")
    }
}

$inventario = [ordered]@{
    identificador    = $identificador
    equipo           = Cortar $env:COMPUTERNAME 128
    grupo            = Cortar $Grupo 128
    sistema          = $sistema
    version_sistema  = Cortar $version 50
    fecha_inventario = (Get-Date).ToString("yyyy-MM-dd")
    compilacion      = $compilacion
    programas        = @($programas.Values | Sort-Object { $_.programa })
    avisos           = @($avisos | Select-Object -Unique)
}
if (-not $Salida) { $Salida = "argos-$($env:COMPUTERNAME).json" }
$json = $inventario | ConvertTo-Json -Depth 4
$ruta = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Salida)
[System.IO.File]::WriteAllText($ruta, $json, (New-Object System.Text.UTF8Encoding($false)))
Write-Host "Listo: $ruta"
Write-Host "Programas: $($programas.Count). Avisos: $($avisos.Count)."
Write-Host "Subilo en Argos, en 'Cargar equipos'."
