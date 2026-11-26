<#
Render a diagram spec, validate the .vsdx, and export a PNG for visual review.
Usage (from the workspace root):
  powershell -NoProfile -ExecutionPolicy Bypass -STA -File .kiro\skills\solution-architecture-diagrams\scripts\build_and_review.ps1 -Spec diagrams\specs\<name>.json
Writes a log and PNG to %TEMP%\arch_review\ and prints both paths. Exit code 1 when validation fails.
The PNG comes from Microsoft Visio when installed (the real renderer); otherwise from the SVG preview via Edge.
#>
param([Parameter(Mandatory = $true)][string]$Spec, [string]$Out = 'diagrams\mermaid-visio')
$ErrorActionPreference = 'Continue'
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
# Work from the workspace root (the folder holding tools\build_vsdx.py) whatever the caller's directory.
$root = $here
while ($root -and -not (Test-Path (Join-Path $root 'tools\build_vsdx.py'))) { $root = Split-Path -Parent $root }
if (-not $root) { throw 'Cannot find tools\build_vsdx.py above the skill folder' }
Set-Location $root
$dir = Join-Path $env:TEMP 'arch_review'
New-Item -ItemType Directory -Force $dir | Out-Null
$log = Join-Path $dir 'review.txt'
$specObj = Get-Content $Spec -Raw | ConvertFrom-Json
$stem = if ($specObj.file) { $specObj.file } else { "$($specObj.title) - Reference" }
$vsdx = Join-Path (Resolve-Path $Out) "$stem.vsdx"
$png = Join-Path $dir (($stem -replace '[^\w\-]', '_') + '.png')

python (Join-Path $here 'render_architecture.py') $Spec --out $Out *> $log
if ($LASTEXITCODE -ne 0) {
    "RENDER FAILED (exit $LASTEXITCODE). If the error is PermissionError, the .vsdx is open in Visio: ask the user to close it, or pass -Out to a temp folder." | Add-Content $log
    "log=$log"; Get-Content $log; exit 1
}
python tools\validate_vsdx.py $vsdx --compare reference\virtual-desktop-get-started-diagram.vsdx *>> $log
$valid = $LASTEXITCODE
"validator exit=$valid" | Add-Content $log

$exported = $false
if (Test-Path 'HKLM:\SOFTWARE\Classes\Visio.Application') {
    # Hidden Visio can block when the user has Visio windows open, so run it in a child process with a
    # timeout. On timeout, stop only windowless Visio processes that this run started.
    Remove-Item $png -ErrorAction SilentlyContinue
    $before = @(Get-Process VISIO -ErrorAction SilentlyContinue | ForEach-Object Id)
    $child = Start-Process powershell -PassThru -WindowStyle Hidden -ArgumentList @('-NoProfile', '-ExecutionPolicy', 'Bypass',
        '-STA', '-File', ('"' + (Join-Path $here 'export_visio_png.ps1') + '"'), '-Vsdx', ('"' + $vsdx + '"'),
        '-Png', ('"' + $png + '"'), '-Log', ('"' + $log + '"'))
    if (-not $child.WaitForExit(90000)) {
        "VISIO TIMEOUT after 90 s (often caused by Visio windows the user has open). Falling back to the SVG preview." | Add-Content $log
        Stop-Process -Id $child.Id -Force -ErrorAction SilentlyContinue
        Get-Process VISIO -ErrorAction SilentlyContinue |
            Where-Object { $before -notcontains $_.Id -and -not $_.MainWindowTitle } |
            ForEach-Object { Stop-Process -Id $_.Id -Force; "stopped hidden Visio pid=$($_.Id) started by this run" | Add-Content $log }
    }
    $exported = Test-Path $png
    if (-not $exported) {
        # COM start-up errors such as "RPC server is unavailable" are often transient: retry once.
        "retrying Visio export once" | Add-Content $log
        $child = Start-Process powershell -PassThru -WindowStyle Hidden -ArgumentList @('-NoProfile', '-ExecutionPolicy', 'Bypass',
            '-STA', '-File', ('"' + (Join-Path $here 'export_visio_png.ps1') + '"'), '-Vsdx', ('"' + $vsdx + '"'),
            '-Png', ('"' + $png + '"'), '-Log', ('"' + $log + '"'))
        if (-not $child.WaitForExit(90000)) { Stop-Process -Id $child.Id -Force -ErrorAction SilentlyContinue }
        $exported = Test-Path $png
    }
}
if (-not $exported) {
    $svg = Join-Path (Resolve-Path $Out) "preview\$stem.svg"
    $edge = @('C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe', 'C:\Program Files\Microsoft\Edge\Application\msedge.exe') |
        Where-Object { Test-Path $_ } | Select-Object -First 1
    if ($edge) {
        $x = [xml](Get-Content $svg -Raw)
        Start-Process -FilePath $edge -Wait -WindowStyle Hidden -ArgumentList @('--headless', '--disable-gpu', '--hide-scrollbars',
            "--user-data-dir=$dir\edge", "--window-size=$($x.svg.width),$($x.svg.height)", "--screenshot=$png", ('"file:///' + ($svg -replace '\\', '/') + '"'))
        "png source: SVG preview via Edge (Visio not available; multi-line text issues will NOT show)" | Add-Content $log
    }
}
"log=$log"
"png=$png"
Get-Content $log
exit $(if ($valid -eq 0) { 0 } else { 1 })
