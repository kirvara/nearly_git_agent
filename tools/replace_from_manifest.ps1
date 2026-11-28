[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$Manifest,
    [switch]$DryRun
)
$ErrorActionPreference = 'Stop'

if (-not (Test-Path $Manifest)) { throw "Манифест не найден: $Manifest" }
$edits = Get-Content $Manifest -Raw | ConvertFrom-Json

$utf8Bom   = New-Object System.Text.UTF8Encoding($true)
$utf8NoBom = New-Object System.Text.UTF8Encoding($false)

$total = 0; $failed = 0
foreach ($e in $edits) {
    $path = (Resolve-Path $e.file).Path
    $bytes  = [System.IO.File]::ReadAllBytes($path)
    $hasBom = ($bytes.Length -ge 3 -and $bytes[0] -eq 0xEF -and $bytes[1] -eq 0xBB -and $bytes[2] -eq 0xBF)
    $enc    = if ($hasBom) { $utf8Bom } else { $utf8NoBom }
    $text   = [System.IO.File]::ReadAllText($path, $enc)

    $count = ([regex]::Matches($text, [regex]::Escape($e.old))).Count
    $expected = if ($e.PSObject.Properties['expected']) { [int]$e.expected } else { 1 }

    $status = if ($count -eq 0) { 'ПРОПУСК (не найдено)' }
              elseif ($count -ne $expected) { "ОШИБКА (найдено $count, ожидалось $expected)" }
              else { "OK ($count зам.)" }

    if ($count -ne $expected) { $failed++ }

    Write-Host ("{0}: {1}" -f $status, $e.file)
    if (-not $DryRun -and $count -gt 0) {
        $text = $text.Replace($e.old, $e.new)
        [System.IO.File]::WriteAllText($path, $text, $enc)
    }
    $total += $count
}
if ($failed -gt 0) { throw "Расхождений с ожиданиями: $failed — файлы не тронуты, сверить манифест" }
Write-Host "Всего замен: $total"