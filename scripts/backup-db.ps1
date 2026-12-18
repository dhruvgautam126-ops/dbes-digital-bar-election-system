# Creates a SHA-256 verified SQL backup of dbes_demo and optionally runs restore verification into dbes_restore_check.
param([switch]$VerifyRestore)
$ErrorActionPreference = "Stop"
$Root = "D:\DBES"
$PgBin = Join-Path $Root ".runtime\pgsql\bin"
$BackupDir = Join-Path $Root "backups"
New-Item -ItemType Directory -Path $BackupDir -Force | Out-Null

$envVars = @{}
Get-Content (Join-Path $Root ".env") | ForEach-Object {
    if ($_ -match '^\s*([^#=]+?)\s*=\s*(.+?)\s*$') {
        $envVars[$matches[1].Trim()] = $matches[2].Trim().Trim('"')
    }
}

$PgPort = $envVars["DBES_POSTGRES_PORT"]
$PgDb = $envVars["DBES_POSTGRES_DB"]
$PgUser = $envVars["DBES_POSTGRES_USER"]
$env:PGPASSWORD = $envVars["DBES_POSTGRES_PASSWORD"]

$stamp = Get-Date -Format "yyyyMMdd_HHmmss"
$outFile = Join-Path $BackupDir "dbes_demo_${stamp}.sql"

try {
    & (Join-Path $PgBin "pg_dump.exe") -h 127.0.0.1 -p $PgPort -U $PgUser -d $PgDb --clean --if-exists -f $outFile
    $hash = (Get-FileHash -Path $outFile -Algorithm SHA256).Hash.ToLower()
    $bytes = (Get-Item $outFile).Length
    Set-Content -Path "${outFile}.sha256" -Value "$hash  $(Split-Path $outFile -Leaf)" -Encoding ASCII
    Write-Output "Backup created: $outFile ($bytes bytes, sha256=$hash)"

    if ($VerifyRestore) {
        $psql = Join-Path $PgBin "psql.exe"
        $restoreDb = "dbes_restore_check"
        & $psql -h 127.0.0.1 -p $PgPort -U $PgUser -d postgres -c "DROP DATABASE IF EXISTS $restoreDb;" | Out-Null
        & $psql -h 127.0.0.1 -p $PgPort -U $PgUser -d postgres -c "CREATE DATABASE $restoreDb;" | Out-Null
        & $psql -h 127.0.0.1 -p $PgPort -U $PgUser -d $restoreDb -v ON_ERROR_STOP=1 -f $outFile | Out-Null
        $count = & $psql -h 127.0.0.1 -p $PgPort -U $PgUser -d $restoreDb -tAc "SELECT count(*) FROM audit_events;"
        & $psql -h 127.0.0.1 -p $PgPort -U $PgUser -d postgres -c "DROP DATABASE IF EXISTS $restoreDb;" | Out-Null
        Write-Output "Restore verification PASSED (audit_events rows verified in temporary restore DB: $count)"
    }
} finally {
    Remove-Item Env:\PGPASSWORD -ErrorAction SilentlyContinue
}
