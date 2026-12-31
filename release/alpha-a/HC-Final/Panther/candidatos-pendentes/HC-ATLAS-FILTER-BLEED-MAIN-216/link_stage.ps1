param([Parameter(Mandatory=$true)][string]$Stage)
$ErrorActionPreference='Stop'
$source='G:/Horn-Compact/HC-ATLAS-FILTER-BLEED-MAIN-216/render.gd'
$target=Join-Path $Stage 'project/render.gd'
if (Get-Item -LiteralPath $target -Force -ErrorAction SilentlyContinue) { throw 'Destino ocupado' }
if (-not (Test-Path -LiteralPath (Join-Path $Stage 'stage.json'))) { throw 'Estágio inválido' }
New-Item -ItemType SymbolicLink -Path $target -Target $source | Out-Null
