
pipeline {
    agent any

    options {
        timestamps()
        disableConcurrentBuilds()
    }

    environment {
        AWS_REGION       = 'ap-south-1'
        EKS_CLUSTER      = 'raegan-eks'
        DOCKERHUB_USER   = 'simbudevops'
        FRONTEND_IMAGE   = 'raegan-frontend'
        BACKEND_IMAGE    = 'raegan-backend'

        APP_NAMESPACE    = 'raegan'
        ARGO_NAMESPACE   = 'argocd'

        IMAGE_TAG        = "${BUILD_NUMBER}"
        CHART_DIR        = 'helm/raegan'
        GITOPS_FILE      = 'gitops/raegan-application.yaml'
    }

    stages {

        stage('Checkout Source') {
            steps {
                checkout scm
                sh 'git status'
            }
        }

        stage('Validate Tools') {
            steps {
                sh '''
                    docker --version
                    terraform --version
                    kubectl version --client
                    helm version
                    aws --version
                '''
            }
        }

        stage('Build Docker Images') {
            steps {
                sh '''
                    docker build \
                      -f Dockerfile.backend \
                      -t ${DOCKERHUB_USER}/${BACKEND_IMAGE}:${IMAGE_TAG} .

                    docker build \
                      -f Dockerfile.frontend \
                      --build-arg VITE_API_URL=/api \
                      -t ${DOCKERHUB_USER}/${FRONTEND_IMAGE}:${IMAGE_TAG} .
                '''
            }
        }

        stage('Push Images to Docker Hub') {
            steps {
                withCredentials([
                    usernamePassword(
                        credentialsId: 'dockerhub-creds',
                        usernameVariable: 'DOCKER_USER',
                        passwordVariable: 'DOCKER_PASS'
                    )
                ]) {
                    sh '''
                        echo "$DOCKER_PASS" | docker login \
                          -u "$DOCKER_USER" --password-stdin

                        docker push ${DOCKER_USER}/${BACKEND_IMAGE}:${IMAGE_TAG}
                        docker push ${DOCKER_USER}/${FRONTEND_IMAGE}:${IMAGE_TAG}

                        docker logout
                    '''
                }
            }
        }

        stage('Create EKS Cluster - Terraform') {
            steps {
                dir('terraform') {
                    sh '''
                        terraform init
                        terraform validate
                        terraform plan -out=tfplan
                        terraform apply -auto-approve tfplan
                    '''
                }
            }
        }

        stage('Configure Kubernetes') {
            steps {
                sh '''
                    aws eks update-kubeconfig \
                      --region ${AWS_REGION} \
                      --name ${EKS_CLUSTER}

                    kubectl get nodes
                '''
            }
        }

        stage('Install Argo CD') {
            steps {
                sh '''
                    kubectl create namespace ${ARGO_NAMESPACE} \
                      --dry-run=client -o yaml | kubectl apply -f -

                    kubectl apply -n ${ARGO_NAMESPACE} \
                      -f https://raw.githubusercontent.com/argoproj/argo-cd/stable/manifests/install.yaml

                    kubectl rollout status deployment/argocd-server \
                      -n ${ARGO_NAMESPACE} --timeout=300s
                '''
            }
        }

        stage('Update Helm Image Tags') {
            steps {
                sh '''
                    python3 - <<'PY'
import os
import re

path = "helm/raegan/values.yaml"
tag = os.environ["IMAGE_TAG"]
user = os.environ["DOCKERHUB_USER"]

with open(path) as f:
    content = f.read()

content = content.replace(
    "YOUR_DOCKERHUB_USERNAME",
    user
)

# Update frontend and backend tags independently.
content = re.sub(
    r'(frontend:\\s*\\n\\s*repository:.*?\\n\\s*tag:)\\s*["\\']?[^\\s"\\']+["\\']?',
    rf'\\1 "{tag}"',
    content,
    count=1
)

content = re.sub(
    r'(backend:\\s*\\n\\s*repository:.*?\\n\\s*tag:)\\s*["\\']?[^\\s"\\']+["\\']?',
    rf'\\1 "{tag}"',
    content,
    count=1
)

with open(path, "w") as f:
    f.write(content)
PY

                    helm lint ${CHART_DIR}
                    helm template raegan ${CHART_DIR} \
                      --namespace ${APP_NAMESPACE}
                '''
            }
        }

        stage('Configure GitOps Application') {
            steps {
                sh '''
                    kubectl apply -f ${GITOPS_FILE}

                    kubectl get applications \
                      -n ${ARGO_NAMESPACE}
                '''
            }
        }

        stage('Commit GitOps Changes') {
            steps {
                sh '''
                    git config user.name "Jenkins"
                    git config user.email "jenkins@example.com"

                    git add ${CHART_DIR}/values.yaml

                    git commit -m "Deploy Raegan application ${IMAGE_TAG}" || true

                    git push origin HEAD:main
                '''
            }
        }

        stage('Verify Deployment') {
            steps {
                sh '''
                    echo "Waiting for GitOps deployment..."

                    kubectl get applications -n ${ARGO_NAMESPACE}

                    kubectl get pods -n ${APP_NAMESPACE} || true

                    kubectl get services -n ${APP_NAMESPACE} || true
                '''
            }
        }
    }

    post {
        success {
            echo 'Raegan Magical World pipeline completed successfully.'
            echo 'Check the Kubernetes LoadBalancer service for the external IP.'
        }

        failure {
            echo 'Pipeline failed. Check Jenkins stage logs.'
        }

        always {
            sh 'docker image prune -f || true'
        }
    }
}
