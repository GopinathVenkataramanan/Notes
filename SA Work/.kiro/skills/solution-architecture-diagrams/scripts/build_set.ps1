<#
Render a whole diagram set, validate every .vsdx, and export one PNG per diagram for visual review.
Usage (from anywhere inside the workspace):
  powershell -NoProfile -ExecutionPolicy Bypass -STA -File .kiro\skills\solution-architecture-diagrams\scripts\build_set.ps1 `
      -Specs diagrams\specs\set\*.json -Out diagrams\architecture-visio -Combined "SaaS Replacement Architecture Pack"
Files are named "<diagram no> <title>.vsdx" from meta.Diagram. Log and PNGs go to %TEMP%\arch_review\set\.
Add -NoPng to skip the Visio export (fast layout iterations). Exit code 1 on any validation error or routing warning.
#>
param([Parameter(Mandatory = $true)][string]$Specs, [Parameter(Mandatory = $true)][string]$Out,
      [string]$Combined, [switch]$NoPng)
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$root = $here
while ($root -and -not (Test-Path (Join-Path $root 'tools\build_vsdx.py'))) { $root = Split-Path -Parent $root }
if (-not $root) { throw 'Cannot find tools\build_vsdx.py above the skill folder' }
Set-Location $root
$dir = Join-Path $env:TEMP 'arch_review\set'
New-Item -ItemType Directory -Force $dir, $Out | Out-Null
$log = Join-Path $dir 'review.txt'
$files = @(Get-ChildItem $Specs | Sort-Object Name | ForEach-Object FullName)
$args2 = @((Join-Path $here 'render_architecture.py')) + $files + @('--out', $Out, '--numbered')
if ($Combined) { $args2 += @('--combined', $Combined) }
python @args2 *> $log
$fail = $LASTEXITCODE -ne 0
if (Select-String -Path $log -Pattern '^WARN' -Quiet) { $fail = $true }
foreach ($v in Get-ChildItem (Join-Path $Out '*.vsdx')) {
    $o = python tools\validate_vsdx.py $v.FullName 2>&1 | Out-String
    $sum = ($o -split "`n" | Where-Object { $_ -match 'error\(s\)' }) -join ''
    "VALIDATE $($v.Name): $($sum.Trim())" | Add-Content $log
    if ($LASTEXITCODE -ne 0 -or $sum -notmatch '^0 error\(s\), 0 warning') { $fail = $true; $o | Add-Content $log }
}
if (-not $NoPng -and (Test-Path 'HKLM:\SOFTWARE\Classes\Visio.Application')) {
    foreach ($v in Get-ChildItem (Join-Path $Out '*.vsdx')) {
        if ($Combined -and $v.BaseName -eq $Combined) { continue }
        $png = Join-Path $dir (($v.BaseName -replace '[^\w\-]', '_') + '.png')
        Remove-Item $png -ErrorAction SilentlyContinue
        for ($try = 1; $try -le 2 -and -not (Test-Path $png); $try++) {
            $before = @(Get-Process VISIO -ErrorAction SilentlyContinue | ForEach-Object Id)
            $child = Start-Process powershell -PassThru -WindowStyle Hidden -ArgumentList @('-NoProfile', '-ExecutionPolicy', 'Bypass',
                '-STA', '-File', ('"' + (Join-Path $here 'export_visio_png.ps1') + '"'), '-Vsdx', ('"' + $v.FullName + '"'),
                '-Png', ('"' + $png + '"'), '-Log', ('"' + $log + '"'))
            if (-not $child.WaitForExit(90000)) {
                Stop-Process -Id $child.Id -Force -ErrorAction SilentlyContinue
                Get-Process VISIO -ErrorAction SilentlyContinue | Where-Object { $before -notcontains $_.Id -and -not $_.MainWindowTitle } |
                    ForEach-Object { Stop-Process -Id $_.Id -Force }
                "VISIO TIMEOUT $($v.Name) (try $try)" | Add-Content $log
            }
        }
        "PNG $($v.Name): $(if (Test-Path $png) { $png } else { 'NOT EXPORTED' })" | Add-Content $log
    }
}
"RESULT: $(if ($fail) { 'FAIL' } else { 'PASS' })" | Add-Content $log
Get-Content $log
exit $(if ($fail) { 1 } else { 0 })
