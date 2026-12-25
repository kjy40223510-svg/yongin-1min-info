# GitHub 예약 실행이 몇 시간씩 밀려서(12/23~) PC가 켜져 있으면 정시에 직접 깨움. gated=true라 이미 올린 시간대면 바로 끝남
Set-Location $PSScriptRoot
gh workflow run post.yml -f dry_run=false -f gated=true *>> logs\trigger.log
