<#
.SYNOPSIS
  Quality gates e atalhos do projeto (PowerShell).
.EXAMPLE
  ./scripts/check.ps1            # lint + mypy + testes
  ./scripts/check.ps1 up         # sobe os 3 agentes (OpenAI real)
  ./scripts/check.ps1 up-fake    # sobe com LLM simulado
  ./scripts/check.ps1 e2e        # testes ponta a ponta (ambiente no ar)
  ./scripts/check.ps1 down
#>
param([ValidateSet("check", "up", "up-fake", "down", "e2e", "e2e-front", "eval")] [string]$Acao = "check")

$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")

function Invoke-Passo([string]$Nome, [scriptblock]$Bloco) {
    Write-Host "==> $Nome" -ForegroundColor Cyan
    & $Bloco
    if ($LASTEXITCODE -ne 0) { throw "Falhou: $Nome" }
}

switch ($Acao) {
    "check" {
        Invoke-Passo "ruff check" { uv run ruff check . }
        Invoke-Passo "ruff format --check" { uv run ruff format --check . }
        Invoke-Passo "mypy" { uv run mypy }
        Invoke-Passo "pytest" { uv run pytest }
        Push-Location frontend
        try {
            Invoke-Passo "npm ci frontend" { npm ci }
            Invoke-Passo "frontend lint" { npm run lint }
            Invoke-Passo "frontend format" { npm run format:check }
            Invoke-Passo "frontend typecheck" { npm run typecheck }
            Invoke-Passo "frontend tests" { npm test }
        } finally { Pop-Location }
        Write-Host "Quality gates OK" -ForegroundColor Green
    }
    "up" { Invoke-Passo "docker compose up" { docker compose up --build -d } }
    "up-fake" {
        $env:LLM_MODE = "fake"
        Invoke-Passo "docker compose up (LLM simulado)" { docker compose up --build -d }
    }
    "down" { Invoke-Passo "docker compose down" { docker compose down } }
    "e2e" { Invoke-Passo "pytest e2e" { uv run pytest tests_e2e -m e2e } }
    "e2e-front" { Push-Location frontend; try { Invoke-Passo "frontend e2e" { npm run test:e2e } } finally { Pop-Location } }
    "eval" { Invoke-Passo "avaliação live" { uv run pytest tests_e2e/eval -m live -s } }
}
