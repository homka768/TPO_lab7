pipeline {
    agent any

    environment {
        PATH = "/opt/venv/bin:${env.PATH}"
        QEMU_IMAGE = "/opt/openbmc/romulus.mtd"
        WEBUI_SRC = "/opt/webui-vue"
        OPENBMC_USER = "root"
        OPENBMC_PASSWORD = "0penBmc"
    }

    stages {
        stage('Prepare Workspace') {
            steps {
                sh '''
                    mkdir -p reports
                    rm -rf reports/*
                '''
            }
        }

        stage('Start QEMU with OpenBMC') {
            steps {
                sh '''
                    echo "Запуск QEMU с образом OpenBMC Romulus"
                    cp ${QEMU_IMAGE} /tmp/romulus_run.mtd

                    setsid qemu-system-arm -M romulus-bmc -m 512 -drive file=/tmp/romulus_run.mtd,if=mtd,format=raw -netdev user,id=net0,hostfwd=tcp::8443-:443,hostfwd=tcp::18080-:80,hostfwd=udp::16230-:623 -net nic,netdev=net0 -nographic </dev/null > reports/qemu_boot.log 2>&1 &
                        -M romulus-bmc \
                        -m 512 \
                        -drive file=/tmp/romulus_run.mtd,if=mtd,format=raw \
                        -netdev user,id=net0,hostfwd=tcp::8443-:443,hostfwd=tcp::18080-:80,hostfwd=udp::16230-:623 \
                        -net nic,netdev=net0 \
                        -nographic </dev/null > reports/qemu_boot.log 2>&1 &

                    echo $! > /tmp/qemu.pid
                    echo "QEMU PID: $(cat /tmp/qemu.pid). Ожидание загрузки OpenBMC..."

                    for i in $(seq 1 48); do
                        STATUS=$(curl -k -s -o /dev/null -w "%{http_code}" https://localhost:8443/redfish/v1/Systems/system || true)
                        if [ "$STATUS" = "200" ]; then
                            sleep 15 && echo "OpenBMC успешно загрузился"
                            exit 0
                        fi
                        echo "Попытка $i/48: OpenBMC еще загружается (HTTP $STATUS)..."
                        sleep 5
                    done

                    echo "Ошибка: OpenBMC не успел загрузиться за 240 секунд."
                    exit 1
                '''
            }
        }

        stage('Run OpenBMC API Autotests') {
            steps {
                sh '''
                    echo "Запуск автотестов Redfish API + IPMI"
                    pytest tests/test_api.py \
                        -v \
                        --junitxml=reports/api_tests_junit.xml \
                        --html=reports/api_tests_report.html \
                        --self-contained-html || true
                '''
            }
        }

        stage('Run OpenBMC Load Testing') {
            steps {
                sh '''
                    echo "Запуск нагрузочного тестирования (Locust: OpenBMCUser)"
                    locust -f tests/locustfile.py OpenBMCUser \
                        --headless \
                        -u 10 \
                        -r 2 \
                        --run-time 20s \
                        --host=https://localhost:8443 \
                        --html=reports/locust_report.html \
                        --csv=reports/locust_stats
                '''
            }
        }

        stage('Run OpenBMC WebUI Tests') {
            steps {
                sh '''
                    echo "Подготовка и запуск фронтенда webui-vue"
                    rm -rf /tmp/webui-vue
                    cp -r ${WEBUI_SRC} /tmp/webui-vue
                    cd /tmp/webui-vue

                    if [ ! -d "node_modules" ]; then
                        npm install --legacy-peer-deps
                    fi

                    NODE_TLS_REJECT_UNAUTHORIZED=0 BASE_URL=https://localhost:8443 nohup npm run dev -- --host 0.0.0.0 --port 8081 > ${WORKSPACE}/reports/webui_server.log 2>&1 &
                    echo $! > /tmp/webui.pid

                    DETECTED_URL=""
                    for i in $(seq 1 30); do
                        if curl -s -o /dev/null http://localhost:8081; then
                            DETECTED_URL="http://localhost:8081"
                            break
                        fi
                        sleep 2
                    done

                    if [ -z "$DETECTED_URL" ]; then
                        echo "Ошибка: webui-vue dev server не запустился. Лог:"
                        cat ${WORKSPACE}/reports/webui_server.log
                        exit 1
                    fi

                    echo "WebUI запущен на $DETECTED_URL. Запуск Selenium тестов..."
                    cd ${WORKSPACE}
                    WEBUI_URL=$DETECTED_URL pytest tests/test_webui.py \
                        -v \
                        --junitxml=reports/webui_tests_junit.xml \
                        --html=reports/webui_tests_report.html \
                        --self-contained-html || true
                '''
            }
        }
    }

    post {
        always {
            sh '''
                echo "Остановка WebUI и QEMU"
                if [ -f /tmp/webui.pid ]; then
                    pkill -P $(cat /tmp/webui.pid) || true
                    kill -9 $(cat /tmp/webui.pid) || true
                    rm -f /tmp/webui.pid
                fi
                rm -rf /tmp/webui-vue

                if [ -f /tmp/qemu.pid ]; then
                    kill -9 $(cat /tmp/qemu.pid) || true
                    rm -f /tmp/qemu.pid
                fi
                rm -f /tmp/romulus_run.mtd
            '''
            archiveArtifacts artifacts: 'reports/**', allowEmptyArchive: true
            junit allowEmptyResults: true, testResults: 'reports/*_junit.xml'
        }
    }
}