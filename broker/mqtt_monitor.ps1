param([string]$BrokerHost = "localhost", [string]$Topic = "#")
$c = Get-Content "$PSScriptRoot\broker_credentials.env" | ConvertFrom-StringData
& "C:\Program Files\mosquitto\mosquitto_sub.exe" -h $BrokerHost -u $c.MQTT_USER -P $c.MQTT_PASS -t $Topic -v
