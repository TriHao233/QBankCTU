<#
.SYNOPSIS
QBankCTU V1 target / compatible runtime Docker Compose operations script (build, start, stop, status, health, backup, restore).
#>
param(
    [ValidateSet("config", "build", "up", "down", "status", "health", "backup")]
    [string]$Action = "status",
    [string]$Project = "qbankctu"
)

$ErrorActionPreference = "Stop"
Set-Location (Resolve-Path "$PSScriptRoot\..")

switch ($Action) {
    "config" {
        docker compose -p $Project -f compose.yaml config --quiet
        docker compose -p $Project -f compose.yaml config --services
    }
    "build" {
        docker compose -p $Project -f compose.yaml build --pull
    }
    "up" {
        docker compose -p $Project -f compose.yaml up -d
        docker compose -p $Project -f compose.yaml ps -a
    }
    "down" {
        # Safe stop — NEVER passes -v to protect persistent volumes!
        docker compose -p $Project -f compose.yaml down
    }
    "status" {
        docker compose -p $Project -f compose.yaml ps -a
        docker stats --no-stream --format "table {{.Name}}\t{{.CPUPerc}}\t{{.MemUsage}}\t{{.MemPerc}}"
    }
    "health" {
        Write-Host "Gateway Live: " -NoNewline
        Invoke-RestMethod -Uri "http://127.0.0.1:8080/health/live" | ConvertTo-Json -Compress
        Write-Host "Gateway Ready: " -NoNewline
        Invoke-RestMethod -Uri "http://127.0.0.1:8080/health/ready" | ConvertTo-Json -Compress
        Write-Host "OIDC Discovery: " -NoNewline
        (Invoke-RestMethod -Uri "http://127.0.0.1:8085/.well-known/openid-configuration").issuer
    }
    "backup" {
        $stamp = Get-Date -Format "yyyyMMdd-HHmmss"
        $dir = Join-Path (Get-Location) "backups\qbankctu-$stamp"
        New-Item -ItemType Directory -Force -Path $dir | Out-Null
        docker compose -p $Project -f compose.yaml exec -T postgres sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc -f /tmp/qbankctu.dump'
        if ($LASTEXITCODE -ne 0) { throw "pg_dump failed" }
        docker compose -p $Project -f compose.yaml cp postgres:/tmp/qbankctu.dump "$dir\qbankctu.dump"
        if ($LASTEXITCODE -ne 0) { throw "Backup copy failed" }
        Write-Host "Backed up PostgreSQL to $dir\qbankctu.dump"
    }
}
