$ErrorActionPreference = 'Stop'
$root = 'docs/v3/14-benchmark/repair'
$Until = (Get-Date).AddMinutes(90)
while (docker ps --filter name=QBankCTU-repair-bench --format '{{.Names}}') {
    if ((Get-Date) -gt $Until) { throw 'Replay deadline exceeded' }
    Start-Sleep -Seconds 12
}
if ((Get-Content "$root/gemma3.jsonl" -Encoding utf8).Count -ne 44) { throw 'Replay incomplete' }
function Invoke-Measurement([string]$scriptFile,[string[]]$arguments) {
    $running = docker exec QBankCTU-postgres psql -U qbankctu -d qbankctu -tAc "select count(*) from v3_jobs where status in ('RUNNING','QUEUED','RETRYING','CANCEL_REQUESTED')"
    if ($LASTEXITCODE -or $running -ne '0') { throw 'Runtime job or database unavailable' }
    $started = [datetime]::UtcNow.ToString('o')
    $scriptHash=(Get-FileHash -LiteralPath "scripts/benchmarks/$scriptFile" -Algorithm SHA256).Hash
    $launch=@('run','--rm','--name','QBankCTU-repair-bench','--network','qbankctu_qbankctu_internal',
        '-e','BACKEND_DIR=/src','-e','PYTHONPATH=/src','-e','PYTHONDONTWRITEBYTECODE=1','-e','OUT_DIR=/out/repair/new',
        '-e','SENTENCE_TRANSFORMERS_HOME=/app/.cache/huggingface/hub','-e','HF_HOME=/app/.cache/huggingface','-e','HF_HUB_OFFLINE=1','-v','qbankctu_qbankctu_hf_cache:/app/.cache/huggingface:ro',
        '-v',"$PWD/backend:/src:ro",'-v',"$PWD/scripts/benchmarks:/bench:ro",'-v',"$PWD/docs/v3/14-benchmark:/out",
        '-w','/src','qbankctu/backend:3.0.0','python','-u',"/bench/$scriptFile") + $arguments
    Write-Output "$started $scriptFile $arguments"
    docker @launch
    $code = $LASTEXITCODE
    [pscustomobject]@{started=$started;ended=[datetime]::UtcNow.ToString('o');script=$scriptFile;scriptHash=$scriptHash;arguments=$arguments;exit=$code} |
      ConvertTo-Json -Compress | Add-Content -Path "$root/sequence.jsonl" -Encoding utf8
    if ($code) { throw "Measurement failed $scriptFile" }
}
Invoke-Measurement 'repair_modes_v31.py' @()
Invoke-Measurement 'repair_cpu_v31.py' @('pairs')
Invoke-Measurement 'repair_cpu_v31.py' @('retrieval')
Invoke-Measurement 'repair_answer_v31.py' @()
Invoke-Measurement 'cohort_v31.py' @()
Invoke-Measurement 'evaluate_v31.py' @('gemma3','--input','repair/new/cohort.jsonl','--run','repair/new','--paired')
Invoke-Measurement 'repair_second_v31.py' @()
Invoke-Measurement 'evaluate_v31.py' @('gemma3','--input','repair/second/cohort.jsonl','--run','repair/second')
Invoke-Measurement 'evaluate_v31.py' @('gemma3','--input','repair/new/cohort.jsonl','--run','repair/new')
