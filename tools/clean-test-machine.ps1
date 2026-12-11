# Return a Windows machine to the state of one that never had PIPanel, to test a fresh install.
#
#   powershell -ExecutionPolicy Bypass -File tools\clean-test-machine.ps1 -DryRun   # only shows what it would remove
#   powershell -ExecutionPolicy Bypass -File tools\clean-test-machine.ps1           # shows it and asks first
#   powershell -ExecutionPolicy Bypass -File tools\clean-test-machine.ps1 -Yes      # no question
#
# Unlike the uninstaller this removes EVERYTHING PIPanel installed: the app, its data (PHP, Nginx, the databases AND
# THEIR CONTENT, certificates, settings), the DNS rule for *.test, the PATH entry, the PowerShell profile blocks and
# the mkcert certificate authority (other tools that use mkcert lose it too). Your project folders and the downloaded
# installer are not touched, and neither are Laragon, XAMPP or Docker.
#
# Run it from a normal PowerShell window (not "as administrator"); it asks for administrator rights once.
param([switch]$DryRun, [switch]$Yes)
$ErrorActionPreference = "Stop"

$data = if ($env:PIPANEL_HOME) { $env:PIPANEL_HOME } else { Join-Path $env:LOCALAPPDATA "PIPanel" }
$caroot = Join-Path $env:LOCALAPPDATA "mkcert"
$uninstallKey = "HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\{6F8A3C1E-5B2D-4E7A-9C41-2D8E7B5A9F10}_is1"
$app = (Get-ItemProperty $uninstallKey -ErrorAction SilentlyContinue).InstallLocation
$uninstaller = if ($app) { Join-Path $app "unins000.exe" } else { $null }
$runKey = "HKCU:\Software\Microsoft\Windows\CurrentVersion\Run"
$profiles = "WindowsPowerShell", "PowerShell" | ForEach-Object {
    Join-Path ([Environment]::GetFolderPath("MyDocuments")) "$_\Microsoft.PowerShell_profile.ps1" }
$block = "(?s)\r?\n?# >>> pipanel >>>.*?# <<< pipanel <<<\r?\n?"

# only PIPanel's own processes: another Nginx or MariaDB (Laragon) keeps running
function Get-Ours {
    $folders = @($data, $app) | Where-Object { $_ } | ForEach-Object { $_.TrimEnd("\") + "\" }
    Get-CimInstance Win32_Process | Where-Object {
        $exe = $_.ExecutablePath
        ($exe -and ($folders | Where-Object { $exe.StartsWith($_, "OrdinalIgnoreCase") })) -or
        ($_.Name -like "python*" -and $_.CommandLine -match "-m pipanel _")
    }
}

$databases = "mariadb", "mysql" | ForEach-Object {
    Get-ChildItem (Join-Path $data "data\$_") -Directory -ErrorAction SilentlyContinue |
        Where-Object { $_.Name -notin "mysql", "performance_schema", "sys", "test", "#innodb_redo", "#innodb_temp" } |
        ForEach-Object { $_.Name }
}

Write-Output "Will remove:"
Write-Output "  application : $(if ($app) { $app } else { '(not installed)' })"
Write-Output "  data        : $(if (Test-Path $data) { $data } else { '(none)' })"
Write-Output "  databases   : $(if ($databases) { ($databases -join ', ') + '   <-- their content is lost' } else { '(none of yours)' })"
Write-Output "  processes   : $((Get-Ours | ForEach-Object Name | Sort-Object -Unique) -join ', ')"
Write-Output "  also        : DNS rule for *.test, login items, PATH entry, PowerShell profile blocks, mkcert CA"
if ($DryRun) { Write-Output "Dry run: nothing changed."; exit 0 }
if (-not $Yes -and (Read-Host "Continue? [y/N]") -ne "y") { Write-Output "Nothing changed."; exit 0 }

Write-Output "==> Processes"
# the agent first, or it starts the services again
Get-Ours | Sort-Object { $_.CommandLine -notmatch "_agent" } |
    ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
Start-Sleep -Seconds 2

Write-Output "==> Uninstall, DNS rule, certificate authority (administrator)"
$thumbprint = ""
$pem = Join-Path $caroot "rootCA.pem"
if (Test-Path $pem) {
    $thumbprint = (New-Object System.Security.Cryptography.X509Certificates.X509Certificate2 $pem).Thumbprint
}
$admin = @"
`$ErrorActionPreference = 'Continue'
if ('$uninstaller' -and (Test-Path -LiteralPath '$uninstaller')) {
    Start-Process -FilePath '$uninstaller' -ArgumentList '/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART' -Wait
}
Get-DnsClientNrptRule | Where-Object { `$_.Comment -eq 'PIPanel' } |
    ForEach-Object { Remove-DnsClientNrptRule -Name `$_.Name -Force }
Clear-DnsClientCache
if ('$thumbprint') { Remove-Item -LiteralPath 'Cert:\LocalMachine\Root\$thumbprint' -ErrorAction SilentlyContinue }
"@
# -EncodedCommand: no quoting to get wrong on the way to the elevated window
$encoded = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($admin))
Start-Process powershell -Verb RunAs -Wait -ArgumentList "-NoProfile", "-ExecutionPolicy", "Bypass", "-EncodedCommand", $encoded

Write-Output "==> Login items, PATH, PowerShell profiles"
"PIPanel", "PIPanel services" | ForEach-Object { Remove-ItemProperty $runKey -Name $_ -ErrorAction SilentlyContinue }
$bin = Join-Path $data "data\bin"
$key = Get-Item "HKCU:\Environment"
$path = $key.GetValue("Path", "", "DoNotExpandEnvironmentNames")
$kept = ($path -split ";" | Where-Object { $_ -and $_.TrimEnd("\") -ne $bin }) -join ";"
if ($kept -ne $path) { Set-ItemProperty "HKCU:\Environment" -Name Path -Value $kept -Type $key.GetValueKind("Path") }
foreach ($f in $profiles) {
    if (-not (Test-Path -LiteralPath $f)) { continue }
    $text = Get-Content -LiteralPath $f -Raw
    if ($text -notmatch "# >>> pipanel >>>") { continue }
    $rest = [regex]::Replace($text, $block, "`r`n").Trim()
    if ($rest) { Set-Content -LiteralPath $f -Value $rest } else { Remove-Item -LiteralPath $f }
}

Write-Output "==> Data"
foreach ($d in $data, $caroot) {
    if (Test-Path -LiteralPath $d) { Remove-Item -LiteralPath $d -Recurse -Force }
}
Remove-Item (Join-Path $env:TEMP "pipanel-helper-*.log") -ErrorAction SilentlyContinue

$left = @($data, $app) | Where-Object { $_ -and (Test-Path -LiteralPath $_) }
if ($left) { Write-Output "Still there (close the programs using it and run this again): $($left -join ', ')"; exit 1 }
Write-Output "Done. Open a new terminal (or sign out and in) before the next install."
