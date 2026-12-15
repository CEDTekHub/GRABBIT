# Creates or removes Grabbit's desktop and Start menu icons.
param(
    [ValidateSet('create', 'remove')] [string] $Action = 'create',
    [string] $PythonW,
    [string] $AppDir
)
$ErrorActionPreference = 'Stop'
$places = @(
    [Environment]::GetFolderPath('Desktop'),
    [Environment]::GetFolderPath('Programs')   # Start menu
)
$shell = New-Object -ComObject WScript.Shell

# Listing in Settings > Apps (per user, no admin needed), so it can be uninstalled there.
$reg = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\Grabbit'
if ($Action -eq 'remove') {
    if (Test-Path $reg) { Remove-Item $reg -Recurse -Force }
} else {
    New-Item -Path $reg -Force | Out-Null
    $props = @{
        DisplayName     = 'Grabbit'
        DisplayIcon     = (Join-Path $AppDir 'grabbit.ico')
        DisplayVersion  = '1.0'
        Publisher       = 'Grabbit'
        InstallLocation = $AppDir
        UninstallString = 'cmd.exe /c "' + (Join-Path $AppDir 'Uninstall Grabbit.bat') + '"'
    }
    foreach ($k in $props.Keys) { Set-ItemProperty -Path $reg -Name $k -Value $props[$k] }
    Set-ItemProperty -Path $reg -Name NoModify -Value 1 -Type DWord
    Set-ItemProperty -Path $reg -Name NoRepair -Value 1 -Type DWord
}
foreach ($dir in $places) {
    $lnk = Join-Path $dir 'Grabbit.lnk'
    if ($Action -eq 'remove') {
        if (Test-Path -LiteralPath $lnk) { Remove-Item -LiteralPath $lnk -Force }
        continue
    }
    $s = $shell.CreateShortcut($lnk)
    $s.TargetPath = $PythonW
    $s.Arguments = '"' + (Join-Path $AppDir 'app.py') + '"'
    $s.WorkingDirectory = $AppDir
    $s.IconLocation = (Join-Path $AppDir 'grabbit.ico') + ',0'
    $s.Description = 'Grabbit video downloader'
    $s.Save()
    Write-Host "  Icon created: $lnk"
}
