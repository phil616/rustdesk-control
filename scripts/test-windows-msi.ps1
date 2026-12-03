[CmdletBinding()]
param(
    [string]$Installer = "$PSScriptRoot/../dist/windows-x64/rustdesk-managed-windows-amd64.msi",
    [string]$Bundle = "$PSScriptRoot/../rustdesk-managed-client/flutter/build/windows/x64/runner/Release"
)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
$Installer = (Resolve-Path $Installer).Path
$Bundle = (Resolve-Path $Bundle).Path
$logDirectory = Split-Path $Installer -Parent
function Assert-PortableBlocked([string[]]$ClientArguments) {
    $messageFile = Join-Path $logDirectory 'portable-block.txt'
    Remove-Item $messageFile -ErrorAction SilentlyContinue
    $previousDialog = $env:NO_DIALOG
    $previousOutput = $env:WRITE_TO_FILE
    try {
        $env:NO_DIALOG = 'Y'
        $env:WRITE_TO_FILE = $messageFile
        $start = @{ FilePath = (Join-Path $Bundle 'rustdesk.exe'); PassThru = $true }
        if ($ClientArguments.Count) { $start.ArgumentList = $ClientArguments }
        $process = Start-Process @start
        if (!$process.WaitForExit(15000)) {
            $process.Kill()
            throw "Portable process did not exit: $ClientArguments"
        }
        if (!(Test-Path $messageFile) -or (Get-Content $messageFile -Raw) -notmatch 'managed MSI package') {
            throw "Missing installation-required message: $ClientArguments"
        }
    } finally {
        $env:NO_DIALOG = $previousDialog
        $env:WRITE_TO_FILE = $previousOutput
    }
}
function Invoke-Msi([string]$Operation, [string]$LogName) {
    $log = Join-Path $logDirectory $LogName
    $process = Start-Process msiexec.exe -ArgumentList "$Operation `"$Installer`" /qn /norestart /l*v `"$log`"" -Wait -PassThru
    if ($process.ExitCode -notin @(0, 3010)) { throw "MSI $Operation failed ($($process.ExitCode)); see $log" }
}
# Run only on a disposable Windows runner with no existing RustDesk installation.
if ((Get-Service RustDesk -ErrorAction SilentlyContinue) -or
    (Test-Path 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\RustDesk')) {
    throw 'Use a clean Windows test machine'
}
Assert-PortableBlocked -ClientArguments @()
Assert-PortableBlocked -ClientArguments @('--noinstall')
Assert-PortableBlocked -ClientArguments @('--quick_support')
Assert-PortableBlocked -ClientArguments @('--connect', '123456789')
Assert-PortableBlocked -ClientArguments @('--service')
try {
    Invoke-Msi '/i' 'msi-install.log'
    $service = Get-Service RustDesk
    $service.WaitForStatus('Running', [TimeSpan]::FromSeconds(30))
    if ($service.StartType -ne 'Automatic') { throw 'RustDesk must start automatically at boot' }
    $location = (Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\RustDesk').InstallLocation
    $expectedVersion = (Get-Content "$PSScriptRoot/../managed-client/core/VERSION" -Raw).Trim() + '.0'
    $installedVersion = (Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\RustDesk').DisplayVersion
    if ($installedVersion -ne $expectedVersion) { throw "Expected managed MSI version $expectedVersion, got $installedVersion" }
    foreach ($file in @('rustdesk.exe', 'librustdesk.dll', 'corresponding-source.tar.gz', 'SOURCE-CODE.md', 'LICENSE', 'THIRD-PARTY-NOTICES.txt')) {
        if (!(Test-Path (Join-Path $location $file))) { throw "Missing installed payload: $file" }
    }
    $startup = [Environment]::GetFolderPath('CommonStartup')
    if (!(Test-Path (Join-Path $startup 'RustDesk Tray.lnk'))) { throw 'Missing automatic tray startup shortcut' }
    # An installed copy must not permit a second, portable bundle to run.
    Assert-PortableBlocked -ClientArguments @('--noinstall')
} finally {
    Invoke-Msi '/x' 'msi-uninstall.log'
}
if (Get-Service RustDesk -ErrorAction SilentlyContinue) { throw 'Uninstall left the RustDesk service behind' }
Write-Host 'MSI installation, automatic service/tray startup configuration, portable blocking and uninstall checks passed.'
