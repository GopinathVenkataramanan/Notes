# Helper for build_and_review.ps1: open a .vsdx in a hidden Visio instance and export page 1 to PNG.
# Run in its own STA process so the caller can enforce a timeout.
param([Parameter(Mandatory = $true)][string]$Vsdx, [Parameter(Mandatory = $true)][string]$Png,
      [Parameter(Mandatory = $true)][string]$Log)
$v = $null
# Open a temporary copy: the user may have the real file open in Visio, which blocks a second instance.
$copy = Join-Path $env:TEMP ("arch_export_" + [guid]::NewGuid().ToString('N') + ".vsdx")
Copy-Item -LiteralPath $Vsdx -Destination $copy -Force
try {
    $v = New-Object -ComObject Visio.InvisibleApp
    $v.AlertResponse = 1
    $doc = $v.Documents.OpenEx($copy, 2 + 8)   # read-only, no workspace
    "visio opened: pages=$($doc.Pages.Count) shapes=$($doc.Pages.Item(1).Shapes.Count)" | Add-Content $Log
    $doc.Pages.Item(1).Export($Png)
    $doc.Close()
    "png source: Visio export" | Add-Content $Log
    exit 0
} catch {
    "VISIO ERROR: $($_.Exception.Message)" | Add-Content $Log
    exit 1
} finally {
    if ($v) { $v.Quit() }
    Remove-Item -LiteralPath $copy -ErrorAction SilentlyContinue
}
