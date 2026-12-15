param(
    [Parameter(Mandatory)][ValidateSet("backup","restore")] [string]$Action,
    [Parameter(Mandatory)][string]$Path
)
$ErrorActionPreference = "Stop"
$target = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Path)
function Invoke-VaultCompose {
    docker compose @args
    if ($LASTEXITCODE -ne 0) { throw "Docker Compose failed ($LASTEXITCODE)" }
}
Push-Location $PSScriptRoot
$temp = "/tmp/vault-$([guid]::NewGuid().ToString('N')).dump"
try {
    if ($Action -eq "backup") {
        if (Test-Path -LiteralPath $target) { throw "Use a new backup filename." }
        $config = Invoke-VaultCompose config --format json | ConvertFrom-Json
        $db = ([uri]$config.services.app.environment.DATABASE_URL).AbsolutePath.TrimStart('/')
        if ($db -notmatch '^[a-zA-Z0-9_]+$') { throw "Unexpected database name" }
        Invoke-VaultCompose exec -T db pg_dump -U postgres -Fc -f $temp $db
        Invoke-VaultCompose exec -T db pg_restore -l $temp | Out-Null
        Invoke-VaultCompose cp "db:$temp" $target
        Write-Host "Saved $db to $target"
    } else {
        if (-not (Test-Path -LiteralPath $target -PathType Leaf)) { throw "Backup missing" }
        $db = "restored_$([guid]::NewGuid().ToString('N'))"
        Invoke-VaultCompose cp $target "db:$temp"
        Invoke-VaultCompose exec -T db pg_restore -l $temp | Out-Null
        Invoke-VaultCompose exec -T db createdb -U postgres $db
        Invoke-VaultCompose exec -T db pg_restore -U postgres --single-transaction --no-owner -d $db $temp
        Invoke-VaultCompose exec -T db psql -U postgres -d $db -c "SELECT count(*) AS papers FROM papers"
        Write-Host "Original database unchanged. To switch, set this line in .env and run docker compose up -d"
        Write-Host "VAULT_DB=$db"
    }
} finally {
    docker compose exec -T db rm -f $temp
    Pop-Location
}
