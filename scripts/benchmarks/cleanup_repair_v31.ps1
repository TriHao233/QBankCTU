# Only project-owned comparison artifacts. Run from the same root after verifying experiment outputs.
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path -LiteralPath '.').ProviderPath
$reference = 'c79d946702f215bc59c95b69a2ff0ae76d33d8bf'
$work = '7153343f42e5a8147981af5bd5ccaa932648996d'
if ($root -ne 'D:\NCKH' -or (git rev-parse HEAD) -ne $work -or (git branch --show-current) -ne 'dev-v3' -or (git rev-parse HEAD~1) -ne $reference) { throw 'Check root and reference' }
$base = 'docs/v3/14-benchmark/repair'
if (Test-Path "$base/cleanup.json") {throw 'Existing evidence, inspect before proceeding'}
if (docker ps -a --filter name=QBankCTU-repair-bench --format '{{.Names}}') {throw 'Measurement still active'}
if ((@(docker ps -a --filter volume=qbankctu_qbankctu_ollama_models --format '{{.Names}}') -join ',') -ne 'QBankCTU-ollama') {throw 'Verify model volume owner'}
foreach ($row in @(@('gemma3',44),@('llama',14),@('modes',8),@('new/cohort',56),@('second/cohort',7),@('answer-probe',70))) {
    if ((Get-Content -LiteralPath "$base/$($row[0]).jsonl").Count -ne $row[1]) {throw "Incomplete $row"}
}
foreach ($run in 'new','second') {
    $valid=@(Get-Content -Encoding UTF8 -LiteralPath "$base/$run/cohort.jsonl" | ForEach-Object { ConvertFrom-Json -InputObject $_ } | Where-Object { $_.status -eq 'GENERATED_DRAFT' })
    if ($valid.Count -ne (Get-Content -LiteralPath "$base/$run/gemma3.jsonl").Count) {throw 'Missing assessment'}
}
$sha = (git rev-parse ($reference + ':frontend'))
if ($sha -ne '02cbe9dc40ee06c9f0de9dbf155e545902bcc156') {throw 'Reference tree has changed'}
python -X utf8 scripts/benchmarks/report_ui_v31.py
if($LASTEXITCODE){throw 'Reference or visual evidence missing'}
$local=@()
foreach ($item in 'frontend','reader','sheet.html','sheet.png','replay') {
    $name=".phase0-backups/repair-ui/$item"
    if (!(Test-Path -LiteralPath $name)){ continue }
    $path=(Resolve-Path -LiteralPath $name).ProviderPath
    if ($path -ne "$root\.phase0-backups\repair-ui\$item"){throw 'Unexpected path'}
    foreach ($target in $path,"$root\.phase0-backups","$root\.phase0-backups\repair-ui") {
        if ((Get-Item -LiteralPath $target -Force).Attributes -band [IO.FileAttributes]::ReparsePoint){throw 'Unexpected link'}
    }
    if ((Test-Path -LiteralPath $path -PathType Container) -and (Get-ChildItem -LiteralPath $path -Force -Recurse -Attributes ReparsePoint)){throw 'Refuse nested links'}
    $size=(Get-ChildItem -LiteralPath $path -File -Force -Recurse|Measure-Object -Sum Length).Sum
    $local += [pscustomobject]@{path=$name;bytes=$size;owner='repair-ui';action='remove';reason='recoverable via Git, patch, package manager or screenshot evidence';remaining=$true}
}
git apply --check scripts/benchmarks/replay_v31.patch
if ($LASTEXITCODE){throw 'Replay patch is not valid'}
function Get-QBankModels {
    $raw=docker exec QBankCTU-backend python -c "import httpx,json; print(json.dumps(httpx.get('http://ollama:11434/api/tags').json()['models']))"
    if($LASTEXITCODE){throw 'Ollama unavailable'}
    return ($raw | ConvertFrom-Json)
}
$before=@(Get-QBankModels)
$tag='llama3.2:3b-instruct-q4_K_M'
$candidate=@($before|Where-Object {$_.name -eq $tag})
if ($candidate.Count -ne 1 -or $candidate[0].digest -ne 'a80c4f17acd55265feec403c7aef86be0c25983ab279d83f3bcd3abbcb5b8b72'){throw 'Comparator identity changed'}
if ((Get-Content -LiteralPath "$base/llama.jsonl" -First 1|ConvertFrom-Json).digest -ne $candidate[0].digest){throw 'Not measured here'}
if (docker exec QBankCTU-ollama ollama ps | Select-String 'llama3|gemma3|qwen3'){throw 'Model in use'}
if ((docker exec QBankCTU-postgres psql -U qbankctu -d qbankctu -tAc "select count(*) from v3_jobs where status in ('RUNNING','QUEUED','RETRYING','CANCEL_REQUESTED')") -ne '0'){throw 'Jobs active'}
rg --fixed-strings 'llama3.2' backend/v3_platform backend/modules auth_service frontend/src compose.yaml
if($LASTEXITCODE -ne 1){throw 'Verify comparator references'}
docker exec QBankCTU-ollama ollama rm $tag
if ($LASTEXITCODE){throw 'Removal failed'}
$after=@(Get-QBankModels)
if ($after.Count -ne 2 -or ($after.name -contains $tag) -or (Compare-Object ($before | Where-Object {$_.name -ne $tag}).digest $after.digest)){throw 'Verify retained models'}
$proof=[pscustomobject]@{utc=[datetime]::UtcNow.ToString('o');owner='QBankCTU-ollama';before=$before;after=$after;removed=$tag;reason='EXP-11 comparator, no runtime reference, no running jobs or loaded models';temporary=$local;tree=$sha;reference=$reference;dev_v3=$work}
$proof | ConvertTo-Json -Depth 8 | Set-Content -Encoding UTF8 -LiteralPath "$base/cleanup.json"
foreach ($record in $local) {
    $absolute=(Resolve-Path -LiteralPath $record.path).ProviderPath
    if ($absolute -ne (Join-Path $root ($record.path.Replace('/','\')))){throw 'Target outside verified workspace'}
    Remove-Item -LiteralPath $absolute -Recurse -Force
    $record.remaining=Test-Path -LiteralPath $absolute
    $proof | ConvertTo-Json -Depth 8 | Set-Content -Encoding UTF8 -LiteralPath "$base/cleanup.json"
}
