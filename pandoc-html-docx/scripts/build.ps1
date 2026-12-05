# Markdown → DOCX (Windows helper). 额外参数原样传给 build.py / pandoc。
# 若 $Source 以 .j2 结尾，改走 render_and_build.py（Jinja2 渲染后再构建）。
param(
  [Parameter(Mandatory = $true)][string]$Source,
  [string]$Output = "",
  [string[]]$Data = @(),
  [string]$Finalize = "",
  [string]$FinalizeContext = "",
  [switch]$NoHtml,
  [switch]$NoToc,
  [switch]$NoCoverCenter,
  [switch]$Force,
  [Parameter(ValueFromRemainingArguments = $true)][string[]]$Rest
)
$ErrorActionPreference = "Stop"
$env:PYTHONIOENCODING = "utf-8"
$skillRoot = Split-Path -Parent $PSScriptRoot
$venvCandidates = @(
  (Join-Path $skillRoot ".venv\Scripts\python.exe"),
  (Join-Path $skillRoot ".venv\bin\python")
)
$python = $null
foreach ($c in $venvCandidates) {
  if (Test-Path $c) { $python = $c; break }
}
if (-not $python) {
  $python = if (Get-Command py -ErrorAction SilentlyContinue) { "py" } else { "python" }
}
$isJinja = $Source -like "*.j2"
$scriptName = if ($isJinja) { "render_and_build.py" } else { "build.py" }
$py = Join-Path $PSScriptRoot $scriptName
$argv = @($Source)
if ($Output) { $argv += @("-o", $Output) }
if ($isJinja -and $Data) {
  foreach ($d in $Data) { $argv += @("-d", $d) }
}
if ($Finalize) { $argv += @("--finalize", $Finalize) }
if ($FinalizeContext) { $argv += @("--finalize-context", $FinalizeContext) }
if ($NoHtml) { $argv += "--no-html" }
if ($NoToc) { $argv += "--no-toc" }
if ($NoCoverCenter) { $argv += "--no-cover-center" }
if ($Force) { $argv += "--force" }
if ($Rest) { $argv += $Rest }
& $python $py @argv
exit $LASTEXITCODE
