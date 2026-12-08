
pipeline {

    agent any

    options {
        timestamps()
        disableConcurrentBuilds()
        skipDefaultCheckout(true)
    }

    parameters {
        booleanParam(
            name: 'RUN_TERRAFORM',
            defaultValue: false,
            description: 'Provision or update AWS EKS and platform infrastructure'
        )

        string(
            name: 'AWS_REGION',
            defaultValue: 'ap-south-1',
            description: 'AWS region'
        )

        string(
            name: 'CLUSTER_NAME',
            defaultValue: 'raegan-eks',
            description: 'AWS EKS cluster name'
        )
    }

    environment {
        DOCKERHUB_REPO = 'simbudevops/raegan'
        IMAGE_NAME     = 'raegan'

        GITOPS_BRANCH  = 'master'
        GITHUB_REPO    = 'https://github.com/simbudevops/real_project1.git'

        APP_NAMESPACE  = 'raegan'
        HELM_RELEASE   = 'raegan'
        HELM_CHART     = './helm/raegan'

        TF_IN_AUTOMATION = 'true'

        PATH_PLUS_HELM = "${WORKSPACE}/.bin"
    }

    stages {

        // ------------------------------------------
        // 1. CHECKOUT
        // ------------------------------------------

        stage('Checkout') {
            steps {
                checkout scm

                script {
                    env.SOURCE_COMMIT = sh(
                        script: 'git rev-parse HEAD',
                        returnStdout: true
                    ).trim()

                    env.IMAGE_TAG = env.SOURCE_COMMIT.take(12)

                    echo "Source commit: ${env.SOURCE_COMMIT}"
                    echo "Image tag: ${env.IMAGE_TAG}"
                }
            }
        }

        // ------------------------------------------
        // 2. CHECK AND INSTALL REQUIRED TOOLS
        // ------------------------------------------

        stage('Check and Install Tools') {
            steps {
                sh '''
                    set -eu

                    docker --version
                    python3 --version
                    git --version
                    aws --version
                    kubectl version --client

                    mkdir -p "${WORKSPACE}/.bin"

                    export HELM_INSTALL_DIR="${WORKSPACE}/.bin"
                    export USE_SUDO=false

                    if ! command -v helm >/dev/null 2>&1; then

                        echo "Helm not found. Installing Helm..."

                        curl -fsSL \
                          https://raw.githubusercontent.com/helm/helm/main/scripts/get-helm-3 \
                          -o "${WORKSPACE}/get_helm.sh"

                        chmod 700 "${WORKSPACE}/get_helm.sh"

                        "${WORKSPACE}/get_helm.sh"

                        rm -f "${WORKSPACE}/get_helm.sh"
                    else
                        echo "Helm already installed."
                    fi

                    export PATH="${WORKSPACE}/.bin:$PATH"

                    helm version

                    helm lint ./helm/raegan
                '''

                script {
                    if (params.RUN_TERRAFORM) {
                        sh 'terraform version'
                    }
                }
            }
        }

        // ------------------------------------------
        // 3. BUILD DOCKER IMAGE
        // ------------------------------------------

        stage('Build Image') {
            steps {
                sh '''
                    set -eu

                    docker build \
                      -f Dockerfile \
                      -t ${DOCKERHUB_REPO}:${IMAGE_TAG} \
                      -t ${DOCKERHUB_REPO}:latest .
                '''
            }
        }

        // ------------------------------------------
        // 4. PUSH IMAGE TO DOCKER HUB
        // ------------------------------------------

        stage('Push Image') {
            steps {
                withCredentials([
                    usernamePassword(
                        credentialsId: 'dockerhub-creds',
                        usernameVariable: 'DH_USER',
                        passwordVariable: 'DH_PASS'
                    )
                ]) {
                    sh '''
                        set +x
                        set -eu

                        echo "$DH_PASS" | docker login \
                          --username "$DH_USER" \
                          --password-stdin

                        docker push ${DOCKERHUB_REPO}:${IMAGE_TAG}
                        docker push ${DOCKERHUB_REPO}:latest

                        docker logout
                    '''
                }
            }
        }

        // ------------------------------------------
        // 5. UPDATE HELM VALUES IN GITHUB
        // ------------------------------------------

        stage('Update Helm Values') {
            steps {
                withCredentials([
                    usernamePassword(
                        credentialsId: 'github-creds',
                        usernameVariable: 'GH_USER',
                        passwordVariable: 'GH_TOKEN'
                    )
                ]) {
                    script {
                        env.GITOPS_COMMIT = sh(
                            script: '''
                                set +x
                                set -eu

                                ASKPASS=$(mktemp)
                                trap 'rm -f "$ASKPASS"' EXIT

                                cat > "$ASKPASS" <<'EOF'
#!/bin/sh
case "$1" in
    *Username*) printf '%s\\n' "$GH_USER" ;;
    *Password*) printf '%s\\n' "$GH_TOKEN" ;;
    *) exit 1 ;;
esac
EOF

                                chmod 700 "$ASKPASS"

                                export GIT_ASKPASS="$ASKPASS"
                                export GIT_TERMINAL_PROMPT=0

                                git remote set-url origin "$GITHUB_REPO"

                                git fetch origin "$GITOPS_BRANCH"

                                git checkout -B \
                                  "$GITOPS_BRANCH" \
                                  "origin/$GITOPS_BRANCH"

                                python3 - <<'PY'
import os

path = "helm/raegan/values.yaml"

tag = os.environ["IMAGE_TAG"]
repository = os.environ["DOCKERHUB_REPO"]

with open(path, "r") as file:
    lines = file.readlines()

inside_image = False
repository_updated = False
tag_updated = False

updated = []

for line in lines:
    stripped = line.strip()
    indent = len(line) - len(line.lstrip())

    if indent == 0 and stripped and not stripped.startswith("#"):
        inside_image = (stripped == "image:")

    if inside_image and indent > 0:
        if stripped.startswith("repository:"):
            line = "  repository: " + repository + "\\n"
            repository_updated = True

        elif stripped.startswith("tag:"):
            line = '  tag: "' + tag + '"\\n'
            tag_updated = True

    updated.append(line)

if not repository_updated or not tag_updated:
    raise SystemExit(
        "ERROR: image.repository or image.tag not found"
    )

with open(path, "w") as file:
    file.writelines(updated)

print("Updated repository:", repository)
print("Updated tag:", tag)
PY

                                git config user.name "Jenkins"
                                git config user.email "jenkins@example.com"

                                git add helm/raegan/values.yaml

                                if ! git diff --cached --quiet; then
                                    git commit -m "chore(helm): deploy ${IMAGE_TAG} [skip ci]"

                                    git push origin \
                                      "HEAD:${GITOPS_BRANCH}" || {
                                        git fetch origin "$GITOPS_BRANCH"
                                        git rebase "origin/$GITOPS_BRANCH"
                                        git push origin \
                                          "HEAD:${GITOPS_BRANCH}"
                                    }
                                else
                                    echo "Helm values already updated."
                                fi

                                git rev-parse HEAD
                            ''',
                            returnStdout: true
                        ).trim()

                        echo "Git commit: ${env.GITOPS_COMMIT}"
                    }
                }
            }
        }

        // ------------------------------------------
        // 6. TERRAFORM - EKS CLUSTER
        // ------------------------------------------

        stage('Terraform - Cluster') {
            when {
                expression {
                    params.RUN_TERRAFORM
                }
            }

            steps {
                withCredentials([[
                    $class: 'AmazonWebServicesCredentialsBinding',
                    credentialsId: 'aws-creds',
                    accessKeyVariable: 'AWS_ACCESS_KEY_ID',
                    secretKeyVariable: 'AWS_SECRET_ACCESS_KEY'
                ]]) {

                    dir('terraform/cluster') {
                        sh '''
                            set -eu

                            export AWS_DEFAULT_REGION=${AWS_REGION}

                            if [ ! -f terraform.tfvars ]; then
                                cp terraform.tfvars.example terraform.tfvars
                            fi

                            terraform init -input=false
                            terraform validate

                            terraform apply \
                              -input=false \
                              -auto-approve
                        '''
                    }
                }
            }
        }

        // ------------------------------------------
        // 7. CONFIGURE KUBECTL
        // ------------------------------------------

        stage('Configure EKS') {
            steps {
                withCredentials([[
                    $class: 'AmazonWebServicesCredentialsBinding',
                    credentialsId: 'aws-creds',
                    accessKeyVariable: 'AWS_ACCESS_KEY_ID',
                    secretKeyVariable: 'AWS_SECRET_ACCESS_KEY'
                ]]) {

                    sh '''
                        set -eu

                        export AWS_DEFAULT_REGION=${AWS_REGION}

                        export KUBECONFIG="${WORKSPACE}/.kube/config"

                        mkdir -p "$(dirname "$KUBECONFIG")"

                        aws sts get-caller-identity

                        aws eks update-kubeconfig \
                          --region "${AWS_REGION}" \
                          --name "${CLUSTER_NAME}" \
                          --kubeconfig "${KUBECONFIG}"

                        kubectl get nodes
                        kubectl get namespaces

                        echo "EKS connection successful."
                    '''
                }
            }
        }

        // ------------------------------------------
        // 8. TERRAFORM - PLATFORM
        // ------------------------------------------

        stage('Terraform - Platform') {
            when {
                expression {
                    params.RUN_TERRAFORM
                }
            }

            steps {
                withCredentials([[
                    $class: 'AmazonWebServicesCredentialsBinding',
                    credentialsId: 'aws-creds',
                    accessKeyVariable: 'AWS_ACCESS_KEY_ID',
                    secretKeyVariable: 'AWS_SECRET_ACCESS_KEY'
                ]]) {

                    dir('terraform/platform') {
                        sh '''
                            set -eu

                            export AWS_DEFAULT_REGION=${AWS_REGION}

                            if [ ! -f terraform.tfvars ]; then
                                echo "terraform/platform/terraform.tfvars missing"
                                exit 1
                            fi

                            terraform init -input=false
                            terraform validate

                            terraform apply \
                              -input=false \
                              -auto-approve
                        '''
                    }
                }
            }
        }

        // ------------------------------------------
        // 9. DEPLOY APPLICATION USING HELM
        // ------------------------------------------

        stage('Deploy using Helm') {
            steps {
                withCredentials([[
                    $class: 'AmazonWebServicesCredentialsBinding',
                    credentialsId: 'aws-creds',
                    accessKeyVariable: 'AWS_ACCESS_KEY_ID',
                    secretKeyVariable: 'AWS_SECRET_ACCESS_KEY'
                ]]) {

                    sh '''
                        set -eu

                        export PATH="${WORKSPACE}/.bin:$PATH"
                        export AWS_DEFAULT_REGION="${AWS_REGION}"
                        export KUBECONFIG="${WORKSPACE}/.kube/config"

                        echo "======================================"
                        echo "HELM DEPLOYMENT STARTED"
                        echo "======================================"

                        # Verify Helm installation

                        helm version

                        # Verify EKS connection

                        kubectl get nodes

                        # Verify chart

                        helm lint "${HELM_CHART}"

                        # Check namespace

                        kubectl get namespace "${APP_NAMESPACE}" \
                          || kubectl create namespace "${APP_NAMESPACE}"

                        # Verify Docker image tag in Helm values

                        echo "Checking Helm image configuration..."

                        helm show values "${HELM_CHART}"

                        # Deploy application using Helm

                        helm upgrade --install "${HELM_RELEASE}" \
                          "${HELM_CHART}" \
                          --namespace "${APP_NAMESPACE}" \
                          --create-namespace \
                          --wait \
                          --timeout 10m \
                          --atomic

                        echo "======================================"
                        echo "HELM DEPLOYMENT COMPLETED"
                        echo "======================================"

                        # Verify Helm release

                        helm list -n "${APP_NAMESPACE}"

                        helm status "${HELM_RELEASE}" \
                          -n "${APP_NAMESPACE}"

                        # Verify Kubernetes rollout

                        kubectl rollout status \
                          deployment/raegan \
                          -n "${APP_NAMESPACE}" \
                          --timeout=300s

                        # Display application resources

                        kubectl get deployments \
                          -n "${APP_NAMESPACE}"

                        kubectl get pods \
                          -n "${APP_NAMESPACE}"

                        kubectl get services \
                          -n "${APP_NAMESPACE}"

                        echo "======================================"
                        echo "RAEGAN APPLICATION DEPLOYED USING HELM"
                        echo "======================================"
                    '''
                }
            }
        }
    }

    post {

        success {
            echo """
                ======================================
                RAEGAN HELM DEPLOYMENT SUCCESSFUL
                ======================================

                Docker Image:
                ${DOCKERHUB_REPO}:${IMAGE_TAG}

                Git Commit:
                ${GITOPS_COMMIT}

                Helm Release:
                ${HELM_RELEASE}

                Helm Chart:
                ${HELM_CHART}

                Namespace:
                ${APP_NAMESPACE}

                ======================================
            """
        }

        failure {
            echo """
                ======================================
                HELM DEPLOYMENT FAILED
                ======================================

                Check the failed Jenkins stage.
                Check Docker image availability.
                Check Helm chart templates.
                Check EKS cluster connectivity.

                ======================================
            """
        }

        always {
            sh '''
                docker logout || true
                docker image prune -f || true
            '''
        }
    }
}
