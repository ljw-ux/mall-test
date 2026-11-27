# mall 双套件（UI + 接口）全量回归一键脚本 —— Jenkins Freestyle 调用
# 与 .github/workflows/regression.yml 步骤 1:1 对应；任何步骤失败即非零退出
$ErrorActionPreference = "Stop"
# 兼容 Windows PowerShell 5.1：不支持三元运算符，$PSScriptRoot 在脚本内恒有值
$root = Split-Path $PSScriptRoot -Parent
Set-Location $root

function Step($name) { Write-Host "=== $name ===" -ForegroundColor Cyan }
function Die($msg) { Write-Host "FATAL: $msg" -ForegroundColor Red; exit 1 }

# 高风险命令超时包装：网络下载/编译类命令卡死时强杀并失败退出，防止构建无限挂占 executor
# PS5.1 兼容：Start-Process -PassThru + Process.WaitForExit(ms) + Kill
# $exe 需带扩展名（mvn.cmd / npm.cmd）；$argList 数组每元素独立传参（-Dx.y=z 不会被拆分）
function Invoke-Step($name, $timeoutSec, $exe, $argList, $workDir, $allowFail = $false) {
    Step $name
    $stamp = [guid]::NewGuid().ToString("N")
    $outF = Join-Path $env:TEMP ("ci-" + $stamp + ".out.log")
    $errF = Join-Path $env:TEMP ("ci-" + $stamp + ".err.log")
    $dir = $root
    if ($workDir) { $dir = $workDir }
    $proc = Start-Process -FilePath $exe -ArgumentList $argList -NoNewWindow -PassThru -WorkingDirectory $dir -RedirectStandardOutput $outF -RedirectStandardError $errF
    # .NET 已知行为：不先访问 Handle 缓存句柄，进程退出后 ExitCode 会丢失（返回空）
    [void]$proc.Handle
    if (-not $proc.WaitForExit($timeoutSec * 1000)) {
        try { $proc.Kill() } catch { }
        Get-Content $errF -Tail 10 -ErrorAction SilentlyContinue | Write-Host
        Die "$name timed out after ${timeoutSec}s (killed)"
    }
    $proc.Refresh()
    Get-Content $outF -ErrorAction SilentlyContinue | Write-Host
    Get-Content $errF -Tail 5 -ErrorAction SilentlyContinue | Write-Host
    Remove-Item $outF, $errF -Force -ErrorAction SilentlyContinue
    if ($null -eq $proc.ExitCode -or $proc.ExitCode -ne 0) {
        if ($allowFail) { Write-Host "$name exit code: $($proc.ExitCode) (allowed)" }
        else { Die "$name failed (exit $($proc.ExitCode))" }
    }
}

# 1. Python 依赖
Invoke-Step "1/9 Install python deps (pip)" 600 "python" @("-m","pip","install","-r","requirements.txt","-i","https://pypi.tuna.tsinghua.edu.cn/simple")
Invoke-Step "1b/9 Install playwright chromium" 900 "python" @("-m","playwright","install","chromium")

# 2. 构建后端镜像（-Ddocker.skip=true 跳过官方 pom 内置的远程 docker 插件）
Invoke-Step "2/9 Build mall-admin (mvn)" 900 "mvn.cmd" @("-q","-pl","mall-admin","-am","package","-DskipTests","-Ddocker.skip=true") "$root\mall"
Copy-Item "mall\mall-admin\target\mall-admin-1.0-SNAPSHOT.jar" ".build\mall-admin-image\" -Force
Invoke-Step "2b/9 Build docker image" 300 "docker" @("build","-t","mall/mall-admin:1.0-SNAPSHOT",".") "$root\.build\mall-admin-image"

# 3. 起环境
Invoke-Step "3/9 Start test environment" 180 "docker" @("compose","up","-d","--wait")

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
Invoke-Step "6/9 Install frontend deps (npm)" 900 "npm.cmd" @("ci") "$root\mall-admin-web"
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

# 8. 全量回归（UI 35 + API 44；失败不中断，报告仍要生成）
Invoke-Step "8/9 Run full regression" 900 "python" @("-m","pytest","testcases","--tb=short") $root $true

# 9. Allure 报告
Invoke-Step "9/9 Generate Allure report" 120 "allure.bat" @("generate","allure-results","-o","allure-all","--clean")

Write-Host "=== ALL DONE ===" -ForegroundColor Green
