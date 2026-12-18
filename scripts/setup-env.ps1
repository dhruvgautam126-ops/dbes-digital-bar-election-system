# Initializes local D:\DBES\.env with generated random secrets (never committed to Git).
$ErrorActionPreference = "Stop"
$Root = "D:\DBES"
$EnvFile = Join-Path $Root ".env"

function New-RandomHex([int]$Bytes = 32) {
    $buf = New-Object byte[] $Bytes
    [System.Security.Cryptography.RandomNumberGenerator]::Fill($buf)
    return ($buf | ForEach-Object { $_.ToString("x2") }) -join ""
}

if (Test-Path $EnvFile) {
    Write-Output ".env already exists at $EnvFile (leaving existing local secrets untouched)."
    exit 0
}

$dbPassword = New-RandomHex 16
$jwtSecret = New-RandomHex 32

$content = @"
DBES_APP_NAME="Digital Bar Election System (DBES)"
DBES_ENVIRONMENT="development_demo"
DBES_DEMO_BANNER_ENABLED=true
DBES_ALLOW_LIVE_VOTING=false

DBES_API_HOST=127.0.0.1
DBES_API_PORT=8000
DBES_CORS_ORIGINS=http://127.0.0.1:3001,http://localhost:3001,http://127.0.0.1:3002,http://localhost:3002,http://127.0.0.1:3003,http://localhost:3003,http://127.0.0.1:3004,http://localhost:3004

DBES_DATABASE_URL=postgresql+psycopg://dbes_app:${dbPassword}@127.0.0.1:55432/dbes_demo
DBES_POSTGRES_HOST=127.0.0.1
DBES_POSTGRES_PORT=55432
DBES_POSTGRES_DB=dbes_demo
DBES_POSTGRES_USER=dbes_app
DBES_POSTGRES_PASSWORD=${dbPassword}

DBES_JWT_SECRET_KEY=${jwtSecret}
DBES_JWT_ALGORITHM=HS256
DBES_ACCESS_TOKEN_EXPIRE_MINUTES=30
DBES_REFRESH_TOKEN_EXPIRE_HOURS=12
DBES_MFA_ISSUER="DBES-Local-Demo"
DBES_LOGIN_MAX_ATTEMPTS=5
DBES_LOGIN_LOCKOUT_MINUTES=15
DBES_RATE_LIMIT_PER_MINUTE=240

DBES_DEMO_STORAGE_DIR=D:\DBES\backend\demo_storage
DBES_MAX_UPLOAD_SIZE_MB=5

NEXT_PUBLIC_DBES_API_URL=http://127.0.0.1:8000/api/v1
NEXT_PUBLIC_DBES_DEMO_MODE=true
"@

Set-Content -Path $EnvFile -Value $content -Encoding UTF8
Write-Output "Created local D:\DBES\.env with freshly generated random local secrets."
