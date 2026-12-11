# Apply visionquestsync.com nginx → Django/Gunicorn proxy.
# Landing/privacy are Django templates (templates/marketing/). No static site.
# Does not replace API nginx. Usage (from repo root):
#   .\deploy\deploy-marketing-site.ps1

$ErrorActionPreference = "Stop"

$Pem = if ($env:WRESTLING_PEM) { $env:WRESTLING_PEM } else { "C:\Users\GT49220\OneDrive\Desktop\Sushil-Projects\VisionQuestAI.pem" }
$HostName = if ($env:WRESTLING_HOST) { $env:WRESTLING_HOST } else { "16.16.113.6" }
$SshUser = if ($env:WRESTLING_SSH_USER) { $env:WRESTLING_SSH_USER } else { "ubuntu" }
$RepoRoot = Split-Path -Parent $PSScriptRoot
$NginxConf = Join-Path $RepoRoot "deploy\nginx-marketing.conf"

if (-not (Test-Path $Pem)) { throw "PEM not found: $Pem" }
if (-not (Test-Path $NginxConf)) { throw "Missing deploy\nginx-marketing.conf" }

Write-Host "==> Uploading marketing nginx (Django proxy)..."
scp -i $Pem -o StrictHostKeyChecking=accept-new $NginxConf "${SshUser}@${HostName}:/tmp/nginx-marketing.conf"

ssh -i $Pem -o StrictHostKeyChecking=accept-new "${SshUser}@${HostName}" @'
set -e
sudo cp /etc/nginx/sites-available/visionquestsync /etc/nginx/sites-available/visionquestsync.bak
sudo cp /tmp/nginx-marketing.conf /etc/nginx/sites-available/visionquestsync
sudo nginx -t
sudo systemctl reload nginx
echo OK
'@

Write-Host "==> Done. Landing/privacy are Django templates after app deploy."
