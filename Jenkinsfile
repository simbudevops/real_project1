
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

        ARGO_APP       = 'raegan-magical-world'
        ARGO_NAMESPACE = 'argocd'
        APP_NAMESPACE  = 'raegan'

        TF_IN_AUTOMATION = 'true'
    }

    stages {

        // ------------------------------------------
        // 1. CHECKOUT SOURCE CODE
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
                    echo "Docker image tag: ${env.IMAGE_TAG}"
                }
            }
        }

        // ------------------------------------------
        // 2. CHECK REQUIRED TOOLS
        // ------------------------------------------

        stage('Check tools') {
            steps {
                sh '''
                    set -eu

                    docker --version
                    python3 --version
                    git --version
                    aws --version
                    kubectl version --client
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

        stage('Build image') {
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

        stage('Push image') {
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

        stage('Update GitOps') {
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
        "ERROR: Could not find image.repository or image.tag in values.yaml"
    )

with open(path, "w") as file:
    file.writelines(updated)

print("Updated Docker repository:", repository)
print("Updated image tag:", tag)
PY

                                git config user.name "Jenkins"
                                git config user.email "jenkins@example.com"

                                git add helm/raegan/values.yaml

                                if ! git diff --cached --quiet; then
                                    git commit -m "chore(gitops): deploy ${IMAGE_TAG} [skip ci]"

                                    git push origin \
                                      "HEAD:${GITOPS_BRANCH}" || {
                                        git fetch origin "$GITOPS_BRANCH"
                                        git rebase "origin/$GITOPS_BRANCH"
                                        git push origin \
                                          "HEAD:${GITOPS_BRANCH}"
                                    }
                                else
                                    echo "GitOps values already contain this image tag."
                                fi

                                git rev-parse HEAD
                            ''',
                            returnStdout: true
                        ).trim()

                        echo "GitOps commit: ${env.GITOPS_COMMIT}"
                    }
                }
            }
        }

        // ------------------------------------------
        // 6. TERRAFORM - EKS CLUSTER
        // Only when RUN_TERRAFORM=true
        // ------------------------------------------

        stage('Terraform - cluster') {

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
        // ALWAYS EXECUTES
        // ------------------------------------------

        stage('Configure kubectl') {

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
                          --region ${AWS_REGION} \
                          --name ${CLUSTER_NAME}

                        echo "Checking EKS cluster..."

                        kubectl get nodes

                        echo "Checking namespaces..."

                        kubectl get namespaces

                        echo "Checking Argo CD..."

                        kubectl get pods -n argocd
                    '''
                }
            }
        }

        // ------------------------------------------
        // 8. TERRAFORM - PLATFORM
        // Only when RUN_TERRAFORM=true
        // ------------------------------------------

        stage('Terraform - platform') {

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
        // 9. ARGO CD DEPLOYMENT VERIFICATION
        // ALWAYS EXECUTES
        // ------------------------------------------

        stage('Argo CD deployment') {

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

                        echo "Checking Argo CD application..."

                        kubectl get application \
                          ${ARGO_APP} \
                          -n ${ARGO_NAMESPACE}

                        echo "Requesting Argo CD refresh..."

                        kubectl annotate application \
                          ${ARGO_APP} \
                          -n ${ARGO_NAMESPACE} \
                          argocd.argoproj.io/refresh=hard \
                          --overwrite

                        echo "Waiting for GitOps commit to synchronize..."

                        EXPECTED_REVISION="${GITOPS_COMMIT}"

                        SYNCED=false

                        for i in $(seq 1 60); do

                            CURRENT_REVISION=$(kubectl get application \
                              ${ARGO_APP} \
                              -n ${ARGO_NAMESPACE} \
                              -o jsonpath='{.status.sync.revision}' 2>/dev/null || true)

                            SYNC_STATUS=$(kubectl get application \
                              ${ARGO_APP} \
                              -n ${ARGO_NAMESPACE} \
                              -o jsonpath='{.status.sync.status}' 2>/dev/null || true)

                            HEALTH_STATUS=$(kubectl get application \
                              ${ARGO_APP} \
                              -n ${ARGO_NAMESPACE} \
                              -o jsonpath='{.status.health.status}' 2>/dev/null || true)

                            echo "Revision: ${CURRENT_REVISION}"
                            echo "Sync: ${SYNC_STATUS}"
                            echo "Health: ${HEALTH_STATUS}"

                            if [ "$CURRENT_REVISION" = "$EXPECTED_REVISION" ] \
                               && [ "$SYNC_STATUS" = "Synced" ] \
                               && [ "$HEALTH_STATUS" = "Healthy" ]; then

                                SYNCED=true
                                break
                            fi

                            sleep 5
                        done

                        if [ "$SYNCED" != "true" ]; then

                            echo "ERROR: Argo CD deployment verification failed."

                            kubectl describe application \
                              ${ARGO_APP} \
                              -n ${ARGO_NAMESPACE}

                            exit 1
                        fi

                        echo "Argo CD synchronization successful!"

                        echo "Waiting for Kubernetes Deployment..."

                        kubectl rollout status deployment/raegan \
                          -n ${APP_NAMESPACE} \
                          --timeout=300s

                        echo "Deployment details..."

                        kubectl get deployments -n ${APP_NAMESPACE}

                        kubectl get pods -n ${APP_NAMESPACE}

                        kubectl get services -n ${APP_NAMESPACE}

                        kubectl get events \
                          -n ${APP_NAMESPACE} \
                          --sort-by=.lastTimestamp

                        echo "Raegan application deployed successfully!"
                    '''
                }
            }
        }
    }

    post {

        success {
            echo """
                ======================================
                RA EGAN DEPLOYMENT SUCCESSFUL
                ======================================

                Docker Image:
                ${DOCKERHUB_REPO}:${IMAGE_TAG}

                GitOps Commit:
                ${GITOPS_COMMIT}

                Argo CD Application:
                ${ARGO_APP}

                Kubernetes Namespace:
                ${APP_NAMESPACE}

                ======================================
            """
        }

        failure {
            echo '''
                ======================================
                PIPELINE FAILED
                ======================================

                Check the failed Jenkins stage.
                Check Argo CD application conditions.
                Check Kubernetes events.

                ======================================
            '''
        }

        always {
            sh '''
                docker logout || true
                docker image prune -f || true
            '''
        }
    }
}
