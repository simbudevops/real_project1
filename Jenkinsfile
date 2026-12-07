pipeline {

    agent any

    options {
        timestamps()
        disableConcurrentBuilds()
    }

    environment {
        DOCKERHUB_USER = 'simbudevops'
        IMAGE_NAME     = 'raegan'
        GIT_BRANCH     = 'master'
    }

    stages {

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

        stage('Build image') {
            steps {
                sh '''
                    docker build \
                      -f Dockerfile \
                      -t ${DOCKER_USER}/${IMAGE_NAME}:${IMAGE_TAG} \
                      -t ${DOCKER_USER}/${IMAGE_NAME}:latest .
                '''
            }
        }

        stage('Push image') {
            steps {
                withCredentials([usernamePassword(
                    credentialsId: 'dockerhub-creds',
                    usernameVariable: 'DOCKER_USER',
                    passwordVariable: 'DOCKER_PASS'
                )]) {
                    sh '''
                        echo "$DH_TOKEN" | docker login -u "$DOCKER_USER" --password-stdin
                        docker push ${DOCKER_USER}/${IMAGE_NAME}:${IMAGE_TAG}
                        docker push ${DOCKER_USER}/${IMAGE_NAME}:latest
                        docker logout
                    '''
                }
            }
        }

        stage('Update GitOps') {
            steps {
                withCredentials([usernamePassword(
                    credentialsId: 'github-creds',
                    usernameVariable: 'GH_USER',
                    passwordVariable: 'GH_TOKEN'
                )]) {
                    sh '''
                        python3 - <<'PY'
import os

path = "helm/raegan/values.yaml"
tag  = os.environ["IMAGE_TAG"]
user = os.environ["DOCKER_USER"]

out = []
for line in open(path).read().splitlines():
    line = line.replace("DOCKER_USER", user)
    if line.strip().startswith("tag:"):
        indent = line[:len(line) - len(line.lstrip())]
        line = indent + 'tag: "' + tag + '"'
    out.append(line)

open(path, "w").write("\\n".join(out) + "\\n")
PY

                        git config user.name "Jenkins"
                        git config user.email "jenkins@example.com"
                        git add helm/raegan/values.yaml
                        git commit -m "chore(gitops): deploy ${IMAGE_TAG} [skip ci]" || true
                        git push https://${GH_USER}:${GH_TOKEN}@github.com/simbudevops/real_project1.git HEAD:${GIT_BRANCH}
                    '''
                }
            }
        }
    }

    post {
        success {
            echo "Pushed ${DOCKER_USER}/${IMAGE_NAME}:${IMAGE_TAG}. Argo CD will reconcile."
        }
        failure {
            echo 'Pipeline failed. Review stage logs.'
        }
        always {
            sh 'docker image prune -f || true'
        }
    }
}
