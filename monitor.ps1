# 매일 밤 자동 감시: Claude가 게시 확인 → 인스타 조회수 읽기(Chrome) → views.md 기록 → 안전한 개선 1개 (monitor_prompt.md)
Set-Location $PSScriptRoot
New-Item -ItemType Directory -Force logs | Out-Null
$log = "logs\monitor_$(Get-Date -Format yyyyMMdd).log"
$tools = @("Read", "Edit", "Write", "Glob", "Grep",
  "Bash(git pull:*)", "Bash(git add:*)", "Bash(git commit:*)", "Bash(git push:*)", "Bash(git checkout -- :*)", "Bash(git status:*)", "Bash(git diff:*)", "Bash(git log:*)",
  "Bash(gh run list:*)", "Bash(gh run view:*)", "Bash(gh workflow run post.yml:*)",
  "Bash(.venv/Scripts/python:*)",
  "mcp__claude-in-chrome__tabs_context_mcp", "mcp__claude-in-chrome__tabs_create_mcp", "mcp__claude-in-chrome__tabs_close_mcp",
  "mcp__claude-in-chrome__navigate", "mcp__claude-in-chrome__computer", "mcp__claude-in-chrome__get_page_text", "mcp__claude-in-chrome__find")
Get-Content monitor_prompt.md -Raw -Encoding utf8 | claude -p --chrome --allowedTools $tools *>> $log
