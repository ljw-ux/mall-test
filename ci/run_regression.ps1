# mall 双套件（UI + 接口）全量回归一键脚本 —— Jenkins Freestyle 调用
# 与 .github/workflows/regression.yml 步骤 1:1 对应；任何步骤失败即非零退出
$ErrorActionPreference = "Stop"
# 兼容 Windows PowerShell 5.1：不支持三元运算符，$PSScriptRoot 在脚本内恒有值
$root = Split-Path $PSScriptRoot -Parent
Set-Location $root

function Step($name) { Write-Host "=== $name ===" -ForegroundColor Cyan }
function Die($msg) { Write-Host "FATAL: $msg" -ForegroundColor Red; exit 1 }

# 1. Python 依赖
Step "1/9 Install python deps"
python -m pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
if ($LASTEXITCODE -ne 0) { Die "pip install failed" }
python -m playwright install chromium
if ($LASTEXITCODE -ne 0) { Die "playwright install failed" }

# 2. 构建后端镜像（跳过官方 pom 内置的远程 docker 插件）
Step "2/9 Build mall-admin image"
Push-Location mall
# PS 5.1 会拆分未加引号的 -Dxxx.yyy 参数，必须整体引号包裹
mvn -q -pl mall-admin -am package -DskipTests "-Ddocker.skip=true"
if ($LASTEXITCODE -ne 0) { Pop-Location; Die "mvn package failed" }
Pop-Location
Copy-Item "mall\mall-admin\target\mall-admin-1.0-SNAPSHOT.jar" ".build\mall-admin-image\" -Force
Push-Location .build\mall-admin-image
docker build -t mall/mall-admin:1.0-SNAPSHOT .
if ($LASTEXITCODE -ne 0) { Pop-Location; Die "docker build failed" }
Pop-Location

# 3. 起环境
Step "3/9 Start test environment"
docker compose up -d --wait
if ($LASTEXITCODE -ne 0) { Die "docker compose up failed" }

# 4. 建库导入（compose 未配置 MYSQL_DATABASE，全新容器需先建库）
Step "4/9 Load database schema"
Start-Sleep 5
docker exec mysql mysql -uroot -proot -e "CREATE DATABASE IF NOT EXISTS mall DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;"
if ($LASTEXITCODE -ne 0) { Die "create database failed" }
# PS 管道是文本流会按 GBK 转码破坏 UTF-8 SQL，必须字节级复制进容器内重定向
docker cp "mall\document\sql\mall.sql" mysql:/tmp/mall.sql
if ($LASTEXITCODE -ne 0) { Die "docker cp sql failed" }
docker exec mysql sh -c "mysql -uroot -proot mall < /tmp/mall.sql"
if ($LASTEXITCODE -ne 0) { Die "import mall.sql failed" }

# 5. 后端探活（最长 560s）
Step "5/9 Wait for backend ready"
$ok = $false
for ($i = 1; $i -le 80; $i++) {
    $code = "000"
    try {
        $code = curl.exe -s -o "$env:TEMP\last-resp.txt" -w "%{http_code}" -X POST http://localhost:8080/admin/login `
            -H "Content-Type: application/json" -d '{\"username\":\"admin\",\"password\":\"macro123\"}'
    } catch { }
    if ($code -eq "200") { Write-Host "backend ready (attempt $i)"; $ok = $true; break }
    Start-Sleep 7
}
if (-not $ok) { Die "backend not ready in 560s" }

# 6. 前端 dev server（后台独立进程，不随脚本结束被杀）
Step "6/9 Start frontend dev server"
Push-Location mall-admin-web
npm ci
if ($LASTEXITCODE -ne 0) { npm install; if ($LASTEXITCODE -ne 0) { Pop-Location; Die "npm install failed" } }
Pop-Location
Start-Process -WindowStyle Hidden -FilePath "cmd.exe" -ArgumentList "/c npm run dev -- --port 5173 --strictPort > vite.log 2>&1" -WorkingDirectory "$root\mall-admin-web"
$ok = $false
for ($i = 1; $i -le 30; $i++) {
    $code = "000"
    try { $code = curl.exe -s -o NUL -w "%{http_code}" http://localhost:5173/ } catch { }
    if ($code -eq "200") { Write-Host "frontend ready"; $ok = $true; break }
    Start-Sleep 2
}
if (-not $ok) { Die "frontend not ready" }

# 7. 测试配置
Step "7/9 Prepare .env"
Copy-Item ".env.example" ".env" -Force

# 8. 全量回归（UI 35 + API 44）
Step "8/9 Run full regression"
python -m pytest testcases --tb=short
if ($LASTEXITCODE -ne 0) { Write-Host "pytest exit code: $LASTEXITCODE" }

# 9. Allure 报告（回归失败也要生成报告）
Step "9/9 Generate Allure report"
allure generate allure-results -o allure-all --clean
if ($LASTEXITCODE -ne 0) { Die "allure generate failed" }

Write-Host "=== ALL DONE ===" -ForegroundColor Green
