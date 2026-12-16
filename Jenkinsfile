pipeline {
    agent any

    environment {
        PYTHONUNBUFFERED = '1'
        DOCKER_IMAGE_NAME = 'library-management-platform'
        IMAGE_TAG = "v1.${BUILD_NUMBER}"
    }

    stages {
        stage('SCM Checkout') {
            steps {
                echo 'Checking out source code from Git repository...'
                checkout scm
            }
        }

        stage('Environment Setup & Dependencies') {
            steps {
                echo 'Setting up Python virtual environment and installing packages...'
                sh '''
                    set -e
                    rm -rf venv
                    PYTHON_BIN=$(command -v python3.11 || command -v python3)
                    echo "Using Python interpreter: $($PYTHON_BIN --version)"
                    "$PYTHON_BIN" -m venv venv
                    . venv/bin/activate
                    pip install --upgrade pip
                    pip install -r requirements.txt
                '''
            }
        }

        stage('Code Linting & Syntax Gate') {
            steps {
                echo 'Executing static syntax and style checks via Flake8...'
                sh '''
                    set -e
                    . venv/bin/activate
                    flake8 app/ database/ tests/ run.py --count --select=E9,F63,F7,F82 --show-source --statistics
                    flake8 app/ database/ tests/ run.py --count --max-line-length=100 --statistics
                '''
            }
        }

        stage('Automated Unit & Integration Tests') {
            steps {
                echo 'Running Pytest test suites and exporting JUnit XML reports...'
                sh '''
                    set -e
                    . venv/bin/activate
                    mkdir -p reports
                    pytest -v --cov=app --cov=database --cov-report=term-missing --cov-report=xml:reports/coverage.xml --junitxml=reports/test-results.xml tests/
                '''
            }
        }

        stage('Build Docker Artifact') {
            steps {
                echo "Packaging container image: ${DOCKER_IMAGE_NAME}:${IMAGE_TAG}..."
                sh '''
                    set -e
                    if command -v minikube >/dev/null 2>&1 && minikube status >/dev/null 2>&1; then
                        eval $(minikube docker-env)
                    fi
                    docker build -t ${DOCKER_IMAGE_NAME}:${IMAGE_TAG} .
                    docker tag ${DOCKER_IMAGE_NAME}:${IMAGE_TAG} ${DOCKER_IMAGE_NAME}:latest
                '''
            }
        }

        stage('Kubernetes Minikube Deployment') {
            steps {
                echo 'Applying Kubernetes manifests to cluster...'
                sh '''
                    set -e
                    kubectl apply -f k8s/deployment.yaml
                    kubectl apply -f k8s/service.yaml
                    kubectl set image deployment/library-deployment library-app=${DOCKER_IMAGE_NAME}:${IMAGE_TAG}
                    kubectl rollout status deployment/library-deployment --timeout=120s
                '''
            }
        }
    }

    post {
        always {
            echo 'Archiving test execution reports...'
            junit allowEmptyResults: true, testResults: 'reports/test-results.xml'
            cleanWs deleteDirs: true, notFailBuild: true
        }
        success {
            echo "CI/CD Pipeline executed successfully for build #${BUILD_NUMBER}!"
        }
        failure {
            echo "Build #${BUILD_NUMBER} FAILED! Inspect console log output for root cause."
        }
    }
}
