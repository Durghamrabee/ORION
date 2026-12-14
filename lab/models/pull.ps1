param(
    [Parameter(Mandatory=$true)]
    [ValidateSet('general','coding','engineering','memory','all')]
    [string]$Role
)
$ErrorActionPreference = 'Stop'
$models = [ordered]@{
    general = 'qwen3.5:4b'
    coding = 'qwen2.5-coder:7b'
    engineering = 'deepseek-r1:8b'
    memory = 'bge-m3'
}
$ollama = Get-Command ollama -ErrorAction Stop
$selected = if ($Role -eq 'all') { @($models.Values) } else { @($models[$Role]) }
Write-Host ('Models to download: ' + ($selected -join ', '))
if ((Read-Host 'Download these models now? Type YES') -cne 'YES') { exit 0 }
foreach ($model in $selected) {
    & $ollama.Source pull $model
    if ($LASTEXITCODE -ne 0) { throw "Model download failed: $model" }
}
& $ollama.Source list
