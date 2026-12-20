<#
.SYNOPSIS
QBankCTU V3 Final Docker Compose operations script (build, start, stop, status, health, backup, restore).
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
        $dir = "d:\NCKH\.phase0-backups\qbankctu-$stamp"
        New-Item -ItemType Directory -Force -Path $dir | Out-Null
        docker exec QBankCTU-postgres pg_dump -U qbankctu -d qbankctu -Fc -f /tmp/qbankctu.dump
        docker cp QBankCTU-postgres:/tmp/qbankctu.dump "$dir\qbankctu.dump"
        Write-Host "Backed up PostgreSQL to $dir\qbankctu.dump"
    }
}
