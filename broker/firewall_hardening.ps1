param([string]$Interface = "Ethernet 2", [string]$Log = "$env:TEMP\firewall_hardening.log")

Start-Transcript -Path $Log -Force | Out-Null
try {
  Set-NetConnectionProfile -InterfaceAlias $Interface -NetworkCategory Private -ErrorAction Stop
  Set-NetFirewallRule -DisplayName "Mosquitto MQTT 1883" -Profile Private -RemoteAddress LocalSubnet -ErrorAction Stop
  Get-NetConnectionProfile -InterfaceAlias $Interface | Format-List Name, NetworkCategory
  $r = Get-NetFirewallRule -DisplayName "Mosquitto MQTT 1883"
  "Profilo regola: $($r.Profile)"
  "Remote: " + (($r | Get-NetFirewallAddressFilter).RemoteAddress -join ',')
  "OK"
} catch {
  "ERRORE: $_"
} finally {
  Stop-Transcript | Out-Null
}
