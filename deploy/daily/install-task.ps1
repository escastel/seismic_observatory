# Registers (or removes) the daily refresh task in the Windows Task Scheduler (spec 019).
#
#   powershell -ExecutionPolicy Bypass -File deploy/daily/install-task.ps1
#   powershell -ExecutionPolicy Bypass -File deploy/daily/install-task.ps1 -At 07:00
#   powershell -ExecutionPolicy Bypass -File deploy/daily/install-task.ps1 -Uninstall
#
# No administrator rights and no password: the task runs only while the user is logged on.
[CmdletBinding()]
param(
    [string]$At = '06:30',
    [switch]$Uninstall
)

$ErrorActionPreference = 'Stop'
$TaskName = 'ObservatorioSismico-ActualizacionDiaria'
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path

if ($Uninstall) {
    if (Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue) {
        Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false
        Write-Host "Tarea '$TaskName' eliminada."
    } else {
        Write-Host "La tarea '$TaskName' no estaba instalada."
    }
    return
}

try {
    $time = [datetime]::ParseExact($At, 'HH:mm', [System.Globalization.CultureInfo]::InvariantCulture)
} catch {
    Write-Error "La hora '$At' no es válida. Usa el formato HH:mm, por ejemplo 06:30."
    exit 1
}

$script = Join-Path $RepoRoot 'deploy\daily\refresh.sh'
if (-not (Test-Path $script)) {
    Write-Error "No se encuentra $script. Ejecuta este instalador desde un clon completo del repositorio."
    exit 1
}

# Git for Windows bash, in the usual places and next to the git executable found in PATH.
$candidates = @(
    (Join-Path $env:ProgramFiles 'Git\bin\bash.exe'),
    (Join-Path $env:LOCALAPPDATA 'Programs\Git\bin\bash.exe')
)
$git = Get-Command git.exe -ErrorAction SilentlyContinue
if ($git) {
    $candidates += (Join-Path (Split-Path (Split-Path $git.Source)) 'bin\bash.exe')
}
$bash = $candidates | Where-Object { $_ -and (Test-Path $_) } | Select-Object -First 1
if (-not $bash) {
    Write-Error 'No se encuentra bash.exe de Git para Windows. Instala Git (https://git-scm.com) y vuelve a ejecutar este instalador.'
    exit 1
}

if (-not (Get-Command gh.exe -ErrorAction SilentlyContinue)) {
    Write-Warning 'GitHub CLI (gh) no está instalado: la tarea no podrá publicar. Instálalo con: winget install --id GitHub.cli, y ejecuta una vez: gh auth login.'
}

$action = New-ScheduledTaskAction -Execute $bash -Argument 'deploy/daily/refresh.sh' -WorkingDirectory $RepoRoot
$trigger = New-ScheduledTaskTrigger -Daily -At $time
$settings = New-ScheduledTaskSettingsSet `
    -StartWhenAvailable `
    -MultipleInstances IgnoreNew `
    -ExecutionTimeLimit (New-TimeSpan -Hours 1) `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries
$user = "$env:USERDOMAIN\$env:USERNAME"
$principal = New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Limited

Register-ScheduledTask -TaskName $TaskName -Action $action -Trigger $trigger -Settings $settings `
    -Principal $principal -Description 'Observatorio sísmico: actualiza el catálogo y publica la instantánea (spec 019).' `
    -Force | Out-Null

Write-Host "Tarea '$TaskName' registrada: todos los días a las $At, solo con la sesión de $user iniciada."
Write-Host "Registros en: $(Join-Path $RepoRoot 'data\logs\daily-refresh')"
