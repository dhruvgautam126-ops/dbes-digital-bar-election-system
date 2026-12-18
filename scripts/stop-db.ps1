# Stops local portable PostgreSQL cleanly
$ErrorActionPreference = "Stop"
$PgBin = "D:\DBES\.runtime\pgsql\bin"
$PgData = "D:\DBES\.runtime\pgdata"
if (Test-Path (Join-Path $PgData "postmaster.pid")) {
    & (Join-Path $PgBin "pg_ctl.exe") -D $PgData stop -m fast
} else {
    Write-Output "PostgreSQL is not running."
}
