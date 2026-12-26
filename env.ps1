# Keeps this project's downloads on drive D. Run once per PowerShell window:  . .\env.ps1
# The locations are listed once, in .claude\settings.json.
$settings = Get-Content "$PSScriptRoot\.claude\settings.json" -Raw | ConvertFrom-Json
foreach ($item in $settings.env.PSObject.Properties) { Set-Item "env:$($item.Name)" $item.Value }
