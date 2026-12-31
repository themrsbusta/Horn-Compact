$ErrorActionPreference = 'Stop'
$root = 'G:\Horn-Compact\HC-AUDIO-LOOP-REVIEW-MAIN-195'
$source = 'G:\Horn-Compact\HC-CANVAS-168-SHARED-INPUTS-MAIN\assets'
$dest = Join-Path $root 'shared-audio'
$result = Join-Path $root 'colonel-links-result.json'
$expected = @{
    'click.wav' = 'f76b05b65436024f1c37a13983b29ba312638c5a62ea97f64cf263f40a1fdcbf'
    'tone.ogg' = '589ccc4462aff78e056b0db5152f07cb4614699493451b70df5abf9a84ff3444'
}
$record = @{ status = 'failed'; links = @(); error = $null }
try {
    foreach ($name in $expected.Keys) {
        $s = Join-Path $source $name
        if ((Get-FileHash -LiteralPath $s -Algorithm SHA256).Hash.ToLowerInvariant() -ne $expected[$name]) { throw "Source hash mismatch: $name" }
    }
    if (Test-Path -LiteralPath $dest) { throw 'Destination directory already exists; review before changing it.' }
    New-Item -ItemType Directory -Path $dest | Out-Null
    foreach ($name in $expected.Keys) {
        $s = Join-Path $source $name
        $d = Join-Path $dest $name
        New-Item -ItemType SymbolicLink -Path $d -Target $s | Out-Null
        $item = Get-Item -LiteralPath $d -Force
        $hash = (Get-FileHash -LiteralPath $d -Algorithm SHA256).Hash.ToLowerInvariant()
        if ($item.LinkType -ne 'SymbolicLink' -or $hash -ne $expected[$name]) { throw "Link verification failed: $name" }
        $record.links += @{ path = $d; target = $s; sha256 = $hash; type = $item.LinkType }
    }
    $record.status = 'completed'
} catch {
    $record.error = $_.Exception.Message
}
$record | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath $result -Encoding UTF8
if ($record.status -ne 'completed') { exit 1 }