# Stage marketing site on EC2 (HTTP). Does not change API nginx or Gunicorn.
# Usage (from repo root):
#   .\deploy\deploy-marketing-site.ps1

$ErrorActionPreference = "Stop"

$Pem = if ($env:WRESTLING_PEM) { $env:WRESTLING_PEM } else { "C:\Users\GT49220\OneDrive\Desktop\Sushil-Projects\VisionQuestAI.pem" }
$HostName = if ($env:WRESTLING_HOST) { $env:WRESTLING_HOST } else { "16.16.113.6" }
$SshUser = if ($env:WRESTLING_SSH_USER) { $env:WRESTLING_SSH_USER } else { "ubuntu" }
$RepoRoot = Split-Path -Parent $PSScriptRoot
$SiteDir = Join-Path $RepoRoot "deploy\site"
$NginxConf = Join-Path $RepoRoot "deploy\nginx-marketing.conf"

if (-not (Test-Path $Pem)) { throw "PEM not found: $Pem" }
if (-not (Test-Path (Join-Path $SiteDir "index.html"))) { throw "Missing deploy\site\index.html" }
if (-not (Test-Path (Join-Path $SiteDir "privacy\index.html"))) { throw "Missing deploy\site\privacy\index.html" }

$Ssh = @("-i", $Pem, "-o", "StrictHostKeyChecking=accept-new", "${SshUser}@${HostName}")

Write-Host "==> Uploading site files..."
ssh @Ssh "mkdir -p /tmp/vqs-site/privacy"
scp -i $Pem -o StrictHostKeyChecking=accept-new `
  (Join-Path $SiteDir "index.html") `
  "${SshUser}@${HostName}:/tmp/vqs-site/index.html"
scp -i $Pem -o StrictHostKeyChecking=accept-new `
  (Join-Path $SiteDir "privacy\index.html") `
  "${SshUser}@${HostName}:/tmp/vqs-site/privacy/index.html"
scp -i $Pem -o StrictHostKeyChecking=accept-new `
  $NginxConf `
  "${SshUser}@${HostName}:/tmp/nginx-marketing.conf"

Write-Host "==> Installing on server (API nginx untouched)..."
ssh @Ssh @"
set -e
sudo mkdir -p /var/www/visionquestsync/privacy
sudo cp /tmp/vqs-site/index.html /var/www/visionquestsync/index.html
sudo cp /tmp/vqs-site/privacy/index.html /var/www/visionquestsync/privacy/index.html
sudo chown -R www-data:www-data /var/www/visionquestsync
sudo cp /tmp/nginx-marketing.conf /etc/nginx/sites-available/visionquestsync
sudo ln -sfn /etc/nginx/sites-available/visionquestsync /etc/nginx/sites-enabled/visionquestsync
sudo nginx -t
sudo systemctl reload nginx
echo 'API sites-enabled:'
ls -la /etc/nginx/sites-enabled/
echo 'Smoke (Host header):'
curl -sS -o /dev/null -w 'landing %{http_code}\n' -H 'Host: visionquestsync.com' http://127.0.0.1/
curl -sS -o /dev/null -w 'privacy %{http_code}\n' -H 'Host: visionquestsync.com' http://127.0.0.1/privacy/
curl -sS -o /dev/null -w 'api docs %{http_code}\n' https://api.visionquestsync.com/api/docs/
"@

Write-Host "==> Done. Public HTTPS for apex waits on client A records + certbot."
