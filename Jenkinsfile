// mall 双套件（UI + 接口）全量回归流水线 —— Jenkins 私有部署版
// 与 .github/workflows/regression.yml（GitHub Actions 云托管版）步骤 1:1 对应
// 触发：Poll SCM 每 5 分钟轮询 GitHub（本机无公网 IP，webhook 不可用）+ 手动构建
pipeline {
    agent any

    triggers {
        pollSCM('H/5 * * * *')
    }

    options {
        timestamps()
        disableConcurrentBuilds()
        timeout(time: 40, unit: 'MINUTES')
    }

    stages {
        stage('Checkout') {
            steps {
                checkout scm
            }
        }

        stage('Install python deps') {
            steps {
                bat 'python -m pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple'
                bat 'python -m playwright install chromium'
            }
        }

        // 构建后端镜像（Maven 编译 mall-admin，跳过官方 pom 内置的远程 docker 插件）
        stage('Build mall-admin image') {
            steps {
                bat 'cd mall && mvn -q -pl mall-admin -am package -DskipTests -Ddocker.skip=true'
                bat 'cd mall && copy /Y mall-admin\\target\\mall-admin-1.0-SNAPSHOT.jar ..\\.build\\mall-admin-image\\'
                bat 'cd .build\\mall-admin-image && docker build -t mall/mall-admin:1.0-SNAPSHOT .'
            }
        }

        // 起环境（MySQL/Redis/mall-admin）
        stage('Start test environment') {
            steps {
                bat 'docker compose up -d --wait'
            }
        }

        stage('Load database schema') {
            steps {
                bat 'timeout /t 5'
                // compose 未配置 MYSQL_DATABASE，全新容器需先建库（mall.sql 内亦无 CREATE DATABASE）
                bat 'docker exec mysql mysql -uroot -proot -e "CREATE DATABASE IF NOT EXISTS mall DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;"'
                bat 'docker exec -i mysql mysql -uroot -proot mall < mall/document/sql/mall.sql'
            }
        }

        stage('Wait for backend ready') {
            steps {
                powershell '''
                    $ok = $false
                    for ($i = 1; $i -le 80; $i++) {
                        $code = "000"
                        try {
                            $code = curl.exe -s -o "$env:TEMP\\last-resp.txt" -w "%{http_code}" -X POST http://localhost:8080/admin/login -H "Content-Type: application/json" -d "{\\"username\\":\\"admin\\",\\"password\\":\\"macro123\\"}"
                        } catch { }
                        if ($code -eq "200") { Write-Output "backend ready (attempt $i)"; $ok = $true; break }
                        Start-Sleep 7
                    }
                    New-Item -ItemType Directory -Force -Path reports\\debug | Out-Null
                    docker compose ps *> reports\\debug\\compose-ps.txt
                    docker logs mall-admin *> reports\\debug\\mall-admin.log
                    docker logs mysql --tail 50 *> reports\\debug\\mysql.log
                    if (-not $ok) { Write-Output "backend not ready in 560s"; exit 1 }
                '''
            }
        }

        // 前端 dev server（UI 用例依赖 5173）；JENKINS_NODE_COOKIE 改名骗过 Windows 进程树清理器，防止 job 结束时 dev server 被杀
        stage('Start frontend dev server') {
            steps {
                bat 'cd mall-admin-web && npm ci || npm install'
                bat 'start /b cmd /c "set JENKINS_NODE_COOKIE=dontkill && npm run dev -- --port 5173 --strictPort > vite.log 2>&1"'
                powershell '''
                    $ok = $false
                    for ($i = 1; $i -le 30; $i++) {
                        try { $code = curl.exe -s -o NUL -w "%{http_code}" http://localhost:5173/ } catch { $code = "000" }
                        if ($code -eq "200") { Write-Output "frontend ready"; $ok = $true; break }
                        Start-Sleep 2
                    }
                    if (-not $ok) { Write-Output "frontend not ready"; Get-Content mall-admin-web\\vite.log -ErrorAction SilentlyContinue | Select-Object -Last 30; exit 1 }
                '''
            }
        }

        stage('Prepare .env') {
            steps {
                bat 'copy /Y .env.example .env'
            }
        }

        stage('Run full regression (UI 35 + API 44)') {
            steps {
                // 本机与 Jenkins 节点均有系统 Chrome，沿用 pytest.ini 默认配置即可，无需 -o 覆盖
                bat 'python -m pytest testcases --tb=short'
            }
        }

        stage('Generate Allure report') {
            steps {
                bat 'allure generate allure-results -o allure-all --clean'
                publishHTML(target: [
                    reportDir: 'allure-all',
                    reportFiles: 'index.html',
                    reportName: 'Allure 全量回归报告',
                    keepAll: true,
                    alwaysLinkToLastBuild: true,
                    allowMissing: false
                ])
            }
        }
    }

    post {
        always {
            // 失败截图/视频 + 调试日志归档
            archiveArtifacts artifacts: 'reports/**, allure-all/**', allowEmptyArchive: true
        }
        cleanup {
            echo 'pipeline done'
        }
    }
}
