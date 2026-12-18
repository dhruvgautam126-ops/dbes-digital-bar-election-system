# Starts local portable PostgreSQL 17.12 for DBES on 127.0.0.1:55432
$ErrorActionPreference = "Stop"
$Root = "D:\DBES"
$PgBin = Join-Path $Root ".runtime\pgsql\bin"
$PgData = Join-Path $Root ".runtime\pgdata"
$PgLog = Join-Path $Root ".runtime\postgres.log"
$EnvFile = Join-Path $Root ".env"

if (-not (Test-Path (Join-Path $PgBin "postgres.exe"))) {
    throw "Portable PostgreSQL binaries not found at $PgBin."
}
if (-not (Test-Path $EnvFile)) {
    & (Join-Path $Root "scripts\setup-env.ps1")
}

# Parse .env
$envVars = @{}
Get-Content $EnvFile | ForEach-Object {
    if ($_ -match '^\s*([^#=]+?)\s*=\s*(.+?)\s*$') {
        $k = $matches[1].Trim()
        $v = $matches[2].Trim().Trim('"')
        $envVars[$k] = $v
    }
}

$PgPort = $envVars["DBES_POSTGRES_PORT"]
$PgDb = $envVars["DBES_POSTGRES_DB"]
$PgUser = $envVars["DBES_POSTGRES_USER"]
$PgPass = $envVars["DBES_POSTGRES_PASSWORD"]

$initdb = Join-Path $PgBin "initdb.exe"
$pgctl = Join-Path $PgBin "pg_ctl.exe"
$pgisready = Join-Path $PgBin "pg_isready.exe"
$createdb = Join-Path $PgBin "createdb.exe"

if (-not (Test-Path (Join-Path $PgData "PG_VERSION"))) {
    New-Item -ItemType Directory -Path $PgData -Force | Out-Null
    $pwFile = Join-Path $Root ".runtime\tmp\pgpass.tmp"
    Set-Content -Path $pwFile -Value $PgPass -NoNewline -Encoding ASCII
    try {
        & $initdb -D $PgData -U $PgUser -E UTF8 --locale=C --auth=scram-sha-256 --pwfile=$pwFile
    } finally {
        Remove-Item $pwFile -Force -ErrorAction SilentlyContinue
    }
    Add-Content -Path (Join-Path $PgData "postgresql.conf") -Value "`nlisten_addresses = '127.0.0.1'`nport = $PgPort`n"
}

& $pgisready -h 127.0.0.1 -p $PgPort -U $PgUser *> $null
if ($LASTEXITCODE -ne 0) {
    & $pgctl -D $PgData -l $PgLog -o "-p $PgPort" start
    Start-Sleep -Seconds 2
}

$env:PGPASSWORD = $PgPass
try {
    $psql = Join-Path $PgBin "psql.exe"
    $exists = & $psql -h 127.0.0.1 -p $PgPort -U $PgUser -d postgres -tAc "SELECT 1 FROM pg_database WHERE datname='$PgDb'"
    if ($exists -ne "1") {
        & $createdb -h 127.0.0.1 -p $PgPort -U $PgUser -E UTF8 $PgDb
    }
    $testDb = "${PgDb}_test"
    $testExists = & $psql -h 127.0.0.1 -p $PgPort -U $PgUser -d postgres -tAc "SELECT 1 FROM pg_database WHERE datname='$testDb'"
    if ($testExists -ne "1") {
        & $createdb -h 127.0.0.1 -p $PgPort -U $PgUser -E UTF8 $testDb
    }
} finally {
    Remove-Item Env:\PGPASSWORD -ErrorAction SilentlyContinue
}

& $pgisready -h 127.0.0.1 -p $PgPort -U $PgUser
Write-Output "PostgreSQL is ready on 127.0.0.1:$PgPort (databases: $PgDb, ${PgDb}_test)"
