# PC(국내 IP)에서 용인 소스를 모아 data/source_cache.json으로 올림. 작업 스케줄러 YonginCache가 2시간마다 실행
Set-Location $PSScriptRoot
& .venv\Scripts\python.exe -X utf8 main.py cache *>> logs\pc_cache.log
if ($LASTEXITCODE -ne 0) { exit 1 }
git add data/source_cache.json
git commit -q -m "pc cache" -- data/source_cache.json *>> logs\pc_cache.log
git push -q *>> logs\pc_cache.log
if ($LASTEXITCODE -ne 0) { git pull -q --rebase --autostash *>> logs\pc_cache.log; git push -q *>> logs\pc_cache.log }
