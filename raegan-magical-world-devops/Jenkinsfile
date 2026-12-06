pipeline {

    agent any

    options {
        timestamps()
        disableConcurrentBuilds()
    }

    environment {

        DOCKERHUB_USER = 'YOUR_DOCKERHUB_USERNAME'

        GIT_BRANCH = 'main'
    }

    stages {

        stage('Checkout') {
            steps {
                checkout scm
            }
        }

        stage('Check tools') {
            steps {
                sh 'docker --version && python3 --version && git --version'
            }
        }

        stage('Set image tag') {
            steps {
                script {
                    env.IMAGE_TAG = sh(
                        script: 'git rev-parse --short=12 HEAD',
                        returnStdout: true
                    ).trim()
                }
            }
        }

        stage('Build images') {
            steps {
                sh '''
                    docker build \
                      -f Dockerfile.backend \
                      -t ${DOCKERHUB_USER}/raegan-backend:${IMAGE_TAG} .

                    docker build \
                      -f Dockerfile.frontend \
                      --build-arg VITE_API_URL=/api \
                      -t ${DOCKERHUB_USER}/raegan-frontend:${IMAGE_TAG} .
                '''
            }
        }

        stage('Push images') {
            steps {

                withCredentials([
                    usernamePassword(
                        credentialsId: 'dockerhub-creds',
                        usernameVariable: 'DH_USER',
                        passwordVariable: 'DH_TOKEN'
                    )
                ]) {

                    sh '''
                        echo "$DH_TOKEN" |
                        docker login -u "$DH_USER" --password-stdin

                        docker push ${DOCKERHUB_USER}/raegan-backend:${IMAGE_TAG}

                        docker push ${DOCKERHUB_USER}/raegan-frontend:${IMAGE_TAG}

                        docker logout
                    '''
                }
            }
        }

        stage('Update GitOps') {
            steps {

                sh '''
                    python3 - <<'PY'
import os
import re

path = "helm/raegan/values.yaml"

content = open(path).read()

content = content.replace(
    "YOUR_DOCKERHUB_USERNAME",
    os.environ["DOCKERHUB_USER"]
)

tag = os.environ["IMAGE_TAG"]

content = re.sub(
    r'(frontend:\\s*\\n\\s*repository:.*?\\n\\s*tag:)\\s*["\\']?[^"\\']+["\\']?',
    rf'\\1 "{tag}"',
    content,
    count=1
)

content = re.sub(
    r'(backend:\\s*\\n\\s*repository:.*?\\n\\s*tag:)\\s*["\\']?[^"\\']+["\\']?',
    rf'\\1 "{tag}"',
    content,
    count=1
)

open(path, "w").write(content)
PY

                    git config user.name "Jenkins"

                    git config user.email "jenkins@example.com"

                    git add helm/raegan/values.yaml

                    git commit -m "chore(gitops): deploy ${IMAGE_TAG}" || true

                    git push origin HEAD:${GIT_BRANCH}
                '''
            }
        }
    }

    post {

        success {
            echo 'Images pushed; Argo CD will reconcile GitOps changes.'
        }

        failure {
            echo 'Pipeline failed. Review stage logs.'
        }

        always {
            sh 'docker image prune -f || true'
        }
    }
}
