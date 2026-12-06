# .env -> GitHub Secrets (run by the user)
Set-Location $PSScriptRoot
$names='IG_USER_ID','IG_ACCESS_TOKEN','CLOUDINARY_CLOUD_NAME','CLOUDINARY_API_KEY','CLOUDINARY_API_SECRET','DATA_GO_KR_SERVICE_KEY','THREADS_ACCESS_TOKEN'
foreach($l in Get-Content .env -Encoding UTF8){ if($l -match '^([A-Z_]+)=(.+)$' -and $names -contains $matches[1]){ gh secret set $matches[1] --body $matches[2].Trim() } }
if(-not ((gh secret list) -match "CLAUDE_CODE_OAUTH_TOKEN")){ Write-Host "claude setup-token value:"; gh secret set CLAUDE_CODE_OAUTH_TOKEN }
gh secret list
