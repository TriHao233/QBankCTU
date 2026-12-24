# Run only after restoring the normal demo services and comparing both database snapshots.
param([switch]$UiRetest)
$ErrorActionPreference = 'Stop'
$root=(Resolve-Path -LiteralPath '.').ProviderPath
if ($root -ne 'D:\NCKH' -or (git branch --show-current) -ne 'dev-v3') {throw 'Wrong workspace'}
$base='docs/v3/14-benchmark/repair/live'
$output=if ($UiRetest) {"$base/cleanup-ui.json"} else {"$base/cleanup-test.json"}
if (Test-Path -LiteralPath $output) {throw 'Already recorded'}
$receipt=if ($UiRetest) {"$base/backup-ui.json"} else {"$base/backup.json"}
$backup=Get-Content -Raw -Encoding UTF8 -LiteralPath $receipt | ConvertFrom-Json
$dump=Get-FileHash -LiteralPath '.phase0-backups/repair-ui/pre-upgrade.dump' -Algorithm SHA256
if ($backup.clone -ne 'qbankctu_v31_e2e' -or !$backup.restored -or $backup.volume -ne 'qbankctu_v31_test_artifacts' -or $backup.sha256 -ne $dump.Hash) {throw 'Unverified backup'}
$override=(Resolve-Path -LiteralPath '.phase0-backups/repair-ui/isolated.yaml').ProviderPath
if ($override -ne "$root\.phase0-backups\repair-ui\isolated.yaml") {throw 'Unexpected override'}
foreach ($target in $override,"$root\.phase0-backups","$root\.phase0-backups\repair-ui") {
    if ((Get-Item -LiteralPath $target -Force).Attributes -band [IO.FileAttributes]::ReparsePoint){throw 'Unexpected link'}
}
$overrideText=[string](Get-Content -Raw -Encoding UTF8 -LiteralPath $override)
if ($overrideText -notmatch 'name: qbankctu_v31_test_artifacts' -or $overrideText -match 'password|secret|http|env|dsn') {throw 'Unexpected override content'}
python -X utf8 scripts/benchmarks/release_v31.py health demo
if ($LASTEXITCODE) {throw 'Wrong DSN or volume'}
$env:QB_REPAIR='1'
$env:QB_TEST_SNAPSHOT=if ($UiRetest) {'db-ui-after.json'} else {'db-restart-after.json'}
@'
import os
import sys
sys.path.insert(0, 'scripts/benchmarks')
import metrics_v31 as m
from snapshot_v31 import snapshot

record = os.environ['QB_TEST_SNAPSHOT']
ui = record == 'db-ui-after.json'
v = m.persistence_check(include_ui=ui)
assert all(v[k] for k in ['preserved','restored','restart','cas','cas_restart'])
assert not ui or (v['ui_restart'] and v['ui_cas'])
assert snapshot('qbankctu_v31_e2e') == m.data(m.LIVE/record)['tables']
print(v)
'@ | python -X utf8 -
if ($LASTEXITCODE) {throw 'Verify snapshots'}
$clients=docker exec QBankCTU-postgres psql -U qbankctu -d qbankctu -tAc "select count(*) from pg_stat_activity where datname='qbankctu_v31_e2e'"
if ($LASTEXITCODE -or $clients -ne '0') {throw 'Active test DB'}
$size=docker exec QBankCTU-postgres psql -U qbankctu -d qbankctu -tAc "select pg_database_size('qbankctu_v31_e2e')"
if ($LASTEXITCODE -or !$size) {throw 'Check test DB size'}
$owner=docker volume inspect qbankctu_v31_test_artifacts --format '{{json .Labels}}' | ConvertFrom-Json
if ($LASTEXITCODE -or $owner.'qbankctu.repair' -ne 'isolated-v31') {throw 'Unverified volume'}
$refs=@(docker ps -a --filter volume=qbankctu_v31_test_artifacts --format '{{.Names}}')
if ($LASTEXITCODE -or $refs.Count) {throw 'Test volume still mounted'}
$bytes=docker run --rm --network none --user 0 --entrypoint python -v qbankctu_v31_test_artifacts:/test:ro qbankctu/backend:3.1.0 -c "from pathlib import Path;print(sum(p.stat().st_size for p in Path('/test').rglob('*') if p.is_file()))"
if ($LASTEXITCODE -or !$bytes) {throw 'Test CAS inventory failed'}
$proof=[ordered]@{
 utc=[datetime]::UtcNow.ToString('o');owner='qbankctu.repair=isolated-v31';database='qbankctu_v31_e2e';database_bytes=[long]$size
 volume='qbankctu_v31_test_artifacts';volume_file_bytes=[long]$bytes;clients=0;references=0
 reason='End of automated integration, default DSN and volume healthy, backup and restart verified'
 compose_override=$overrideText;db_removed=$false;cas_removed=$false;override_removed=$false
}
docker exec QBankCTU-postgres dropdb -U qbankctu qbankctu_v31_e2e
if ($LASTEXITCODE) {throw 'drop test DB failed'}
$count=docker exec QBankCTU-postgres psql -U qbankctu -d qbankctu -tAc "select count(*) from pg_database where datname='qbankctu_v31_e2e'"
if ($LASTEXITCODE -or $count -ne '0') {throw 'Database verification failed'}
$proof.db_removed=$true
$proof|ConvertTo-Json |Set-Content -Encoding UTF8 -LiteralPath $output
docker volume rm qbankctu_v31_test_artifacts
if ($LASTEXITCODE) {throw 'remove test volume failed'}
$names=docker volume ls --format '{{.Name}}'
if ($LASTEXITCODE -or ($names -contains 'qbankctu_v31_test_artifacts')) {throw 'CAS verification failed'}
$proof.cas_removed=$true
Remove-Item -LiteralPath $override
$proof.override_removed=!(Test-Path -LiteralPath $override)
$proof|ConvertTo-Json |Set-Content -Encoding UTF8 -LiteralPath $output
