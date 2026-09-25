[CmdletBinding(PositionalBinding = $false)]
param(
  [Parameter(ValueFromRemainingArguments = $true)][string[]]$Commands = @(),
  [string]$Port = "",
  [string]$Ssid = "",
  [string]$Password = "",
  [string]$Broker = "",
  [string]$MqttUser = "",
  [string]$MqttPass = ""
)

if (-not $Port) {
  $dev = Get-PnpDevice -PresentOnly -Class Ports | Where-Object { $_.InstanceId -match 'VID_CAFE' } | Select-Object -First 1
  if (-not $dev) { Write-Error "Porta USB-CDC del Pico non trovata"; exit 1 }
  $Port = [regex]::Match($dev.FriendlyName, 'COM\d+').Value
}

$cmds = @()
if ($Ssid)   { $cmds += "wifi set ssid `"$Ssid`"" }
if ($Password) { $cmds += "wifi set pwd `"$Password`"" }
if ($Ssid -or $Password) { $cmds += "wifi disable"; $cmds += "wifi enable" }
if ($Broker) { $cmds += "mqttclient set broker `"$Broker`"" }
if ($MqttUser) { $cmds += "mqttclient set user `"$MqttUser`"" }
if ($MqttPass) { $cmds += "mqttclient set pass `"$MqttPass`"" }
if ($Broker -or $MqttUser -or $MqttPass) { $cmds += "mqttclient connect" }
$cmds += $Commands
if ($cmds.Count -eq 0) { $cmds = @("SHT31 status", "wifi status", "mqttclient status") }

$sp = New-Object System.IO.Ports.SerialPort $Port, 115200
$sp.DtrEnable = $true
$sp.Open()
try {
  $sp.ReadExisting() | Out-Null
  $sp.WriteLine("McuLog quiet on")
  Start-Sleep -Milliseconds 500
  $sp.ReadExisting() | Out-Null
  foreach ($c in $cmds) {
    $sp.WriteLine($c)
    Start-Sleep -Milliseconds 1500
    Write-Host -NoNewline $sp.ReadExisting()
  }
} finally {
  $sp.Close()
}
