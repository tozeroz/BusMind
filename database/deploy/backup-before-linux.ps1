$ErrorActionPreference='Stop'
if([Environment]::MachineName -ine 'iZ0dl9wqchaem0Z'){throw 'Unexpected ECS'}
. 'C:\BusMindRecovery\mysql-admin-common.ps1'
$backup='C:\BusMindRecovery\backup'
New-Item -ItemType Directory -Force -Path $backup | Out-Null
$stamp=Get-Date -Format 'yyyyMMdd-HHmmss'
$sql="$backup\busmind-before-linux-$stamp.sql"
$gz=$sql+'.gz'
$dump='C:\BusMind\mysql-8.4.13.1-winx64\bin\mysqldump.exe'
$tables=@('bus_station','bus_line','line_station','bus_vehicle','bus_eta_status','bus_load_status','passenger_flow_trend','map_road_segment','lta_bus_arrival','traffic_speed_bands','user_account','user_query_history','location_poi','passenger_flow_prediction','email_verification_code')
function Get-RecoveryCounts([string]$schema,[string]$options) {
    $pairs=@($tables | ForEach-Object { "'$_',(SELECT COUNT(*) FROM $schema.$_)" })
    $q='SELECT JSON_OBJECT('+($pairs -join ',')+') AS counts;'
    $output=Invoke-BusMindMysql -OptionsPath $options -Query $q
    $lines=@($output.Trim() -split '[\r\n]+' | Where-Object { $_.Trim() })
    return ($lines[-1] | ConvertFrom-Json)
}
$root=Write-BusMindRootOptions
try {
    $before=Get-RecoveryCounts 'busmind' $root
    if($before.bus_station -ne 5210 -or $before.passenger_flow_trend -ne 609745){throw 'Import counts not ready for backup'}
    $args=@("--defaults-extra-file=$root",'--single-transaction','--routines','--events','--triggers','--no-tablespaces','--set-gtid-purged=OFF','--column-statistics=0',"--result-file=$sql",'busmind')
    $p=Start-Process -FilePath $dump -ArgumentList $args -WindowStyle Hidden -Wait -PassThru -RedirectStandardError 'C:\BusMindRecovery\secrets\last-dump-error.txt'
    if($p.ExitCode -ne 0 -or (Get-Item $sql).Length -eq 0){throw 'Database dump failed'}
    $verify='busmind_restore_verify_'+$stamp.Replace('-','')
    $null=Invoke-BusMindMysql -OptionsPath $root -Query "CREATE DATABASE $verify CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;"
    $null=Invoke-BusMindMysql -OptionsPath $root -SqlFile $sql -Database $verify
    $after=Get-RecoveryCounts $verify $root
    foreach($name in $tables){if($before.$name -ne $after.$name){throw "Restore row count mismatch: $name"}}
    $sumQuery="SELECT JSON_OBJECT('flow_sum',(SELECT SUM(total_flow) FROM busmind.passenger_flow_trend),'restored_flow_sum',(SELECT SUM(total_flow) FROM $verify.passenger_flow_trend),'station_id_sum',(SELECT SUM(station_id) FROM busmind.bus_station),'restored_station_id_sum',(SELECT SUM(station_id) FROM $verify.bus_station)) AS aggregates;"
    $aggText=Invoke-BusMindMysql -OptionsPath $root -Query $sumQuery
    $aggLines=@($aggText.Trim() -split '[\r\n]+')
    $aggregates=$aggLines[-1] | ConvertFrom-Json
    if($aggregates.flow_sum -ne $aggregates.restored_flow_sum -or $aggregates.station_id_sum -ne $aggregates.restored_station_id_sum){throw 'Restore aggregate mismatch'}
    $input=[IO.File]::OpenRead($sql)
    $output=[IO.File]::Create($gz)
    $gzip=New-Object IO.Compression.GZipStream($output,[IO.Compression.CompressionLevel]::Optimal)
    try{$input.CopyTo($gzip)}finally{$gzip.Dispose();$output.Dispose();$input.Dispose()}
    $manifest=[ordered]@{CreatedAt=(Get-Date).ToString('o');SourceHost='47.94.184.66';SourceUUID='828f17f8-f242-11f1-85d7-00163e32bb29';BackupFile=$gz;GzipBytes=(Get-Item $gz).Length;GzipSHA256=(Get-FileHash $gz -Algorithm SHA256).Hash;SqlBytes=(Get-Item $sql).Length;SqlSHA256=(Get-FileHash $sql -Algorithm SHA256).Hash;RestoreVerified=$true;RestoreSchema=$verify;TableCounts=$before;RestoredTableCounts=$after;Aggregates=$aggregates}
    $manifest | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath "$backup\manifest-before-linux.json" -Encoding UTF8
    $manifest | ConvertTo-Json -Depth 5
}finally{Remove-BusMindRootOptions}
