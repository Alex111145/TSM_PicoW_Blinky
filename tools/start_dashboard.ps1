param([switch]$Internet)

$running = Get-NetTCPConnection -LocalPort 8080 -State Listen -ErrorAction SilentlyContinue
if (-not $running) {
  Start-Process python -ArgumentList "`"$PSScriptRoot\..\web\server.py`"" -WorkingDirectory "$PSScriptRoot\..\web" -WindowStyle Minimized
  Start-Sleep 3
}
Start-Process "http://localhost:8080"

if ($Internet) {
  $exe = "$PSScriptRoot\cloudflared.exe"
  $log = "$PSScriptRoot\tunnel.log"
  Get-Process cloudflared -ErrorAction SilentlyContinue | Stop-Process -Force
  Remove-Item $log -ErrorAction SilentlyContinue
  Start-Process $exe -ArgumentList "tunnel --no-autoupdate --url http://localhost:8080 --logfile `"$log`"" -WindowStyle Minimized
  $url = $null
  for ($i = 0; $i -lt 40 -and -not $url; $i++) {
    Start-Sleep 1
    if (Test-Path $log) {
      $m = Select-String -Path $log -Pattern 'https://[a-z0-9-]+\.trycloudflare\.com' | Select-Object -First 1
      if ($m) { $url = $m.Matches[0].Value }
    }
  }
  if ($url) { Write-Host "From the internet:   $url" } else { Write-Host "Tunnel not started: see $log" }
}
