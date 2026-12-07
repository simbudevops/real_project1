pipeline {

    agent any

    options {
        timestamps()
        disableConcurrentBuilds()
    }

    parameters {
        booleanParam(
            name: 'RUN_TERRAFORM',
            defaultValue: false,
            description: 'Create/update the AWS cluster and platform with Terraform, then register the Argo CD app'
        )
        string(
            name: 'AWS_REGION',
            defaultValue: 'ap-south-1',
            description: 'AWS region used by Terraform (must match terraform/cluster)'
        )
        string(
            name: 'CLUSTER_NAME',
            defaultValue: 'raegan-cluster',
            description: 'Cluster name used for kubeconfig (must match terraform/cluster)'
        )
    }

    environment {
        DOCKER_USER      = 'simbudevops'
        IMAGE_NAME       = 'raegan'
        GIT_BRANCH       = 'master'
        TF_IN_AUTOMATION = 'true'
    }

    stages {

        stage('Check tools') {
            steps {
                sh 'docker --version && python3 --version && git --version'
                script {
                    if (params.RUN_TERRAFORM) {
                        sh 'terraform version && aws --version && kubectl version --client'
                    }
                }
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
                        echo "$DOCKER_PASS" | docker login -u "$DOCKER_USER" --password-stdin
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
    line = line.replace("YOUR_DOCKERHUB_USERNAME", user)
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

        stage('Terraform - cluster') {
            when { expression { params.RUN_TERRAFORM } }
            steps {
                withCredentials([[
                    $class: 'AmazonWebServicesCredentialsBinding',
                    credentialsId: 'aws-creds',
                    accessKeyVariable: 'AWS_ACCESS_KEY_ID',
                    secretKeyVariable: 'AWS_SECRET_ACCESS_KEY'
                ]]) {
                    dir('terraform/cluster') {
                        sh '''
                            export AWS_DEFAULT_REGION=${AWS_REGION}
                            [ -f terraform.tfvars ] || cp terraform.tfvars.example terraform.tfvars
                            terraform init -input=false
                            terraform validate
                            terraform apply -input=false -auto-approve
                        '''
                    }
                }
            }
        }

        stage('Configure kubectl') {
            when { expression { params.RUN_TERRAFORM } }
            steps {
                withCredentials([[
                    $class: 'AmazonWebServicesCredentialsBinding',
                    credentialsId: 'aws-creds',
                    accessKeyVariable: 'AWS_ACCESS_KEY_ID',
                    secretKeyVariable: 'AWS_SECRET_ACCESS_KEY'
                ]]) {
                    sh '''
                        aws eks update-kubeconfig --region ${AWS_REGION} --name ${CLUSTER_NAME}
                        kubectl get nodes
                    '''
                }
            }
        }

        stage('Terraform - platform') {
            when { expression { params.RUN_TERRAFORM } }
            steps {
                withCredentials([[
                    $class: 'AmazonWebServicesCredentialsBinding',
                    credentialsId: 'aws-creds',
                    accessKeyVariable: 'AWS_ACCESS_KEY_ID',
                    secretKeyVariable: 'AWS_SECRET_ACCESS_KEY'
                ]]) {
                    dir('terraform/platform') {
                        sh '''
                            export AWS_DEFAULT_REGION=${AWS_REGION}
                            [ -f terraform.tfvars ] || cp terraform.tfvars.example terraform.tfvars
                            terraform init -input=false
                            terraform validate
                            terraform apply -input=false -auto-approve
                        '''
                    }
                }
            }
        }

        stage('Install Argo CD (if missing)') {
            when { expression { params.RUN_TERRAFORM } }
            steps {
                withCredentials([[
                    $class: 'AmazonWebServicesCredentialsBinding',
                    credentialsId: 'aws-creds',
                    accessKeyVariable: 'AWS_ACCESS_KEY_ID',
                    secretKeyVariable: 'AWS_SECRET_ACCESS_KEY'
                ]]) {
                    sh '''
                        if kubectl get crd applications.argoproj.io >/dev/null 2>&1; then
                            echo "Argo CD already installed, skipping install"
                        else
                            kubectl create namespace argocd --dry-run=client -o yaml | kubectl apply -f -
                            kubectl apply -n argocd --server-side --force-conflicts \
                              -f https://raw.githubusercontent.com/argoproj/argo-cd/stable/manifests/install.yaml
                        fi
                        kubectl -n argocd rollout status deployment/argocd-repo-server --timeout=300s
                        kubectl -n argocd rollout status deployment/argocd-server --timeout=300s
                    '''
                }
            }
        }

        stage('Register Argo CD app') {
            when { expression { params.RUN_TERRAFORM } }
            steps {
                withCredentials([[
                    $class: 'AmazonWebServicesCredentialsBinding',
                    credentialsId: 'aws-creds',
                    accessKeyVariable: 'AWS_ACCESS_KEY_ID',
                    secretKeyVariable: 'AWS_SECRET_ACCESS_KEY'
                ]]) {
                    sh '''
                        kubectl apply -f gitops/raegan-application.yaml
                        kubectl -n argocd get applications
                        kubectl -n argocd wait --for=jsonpath='{.status.sync.status}'=Synced \
                          application/raegan-magical-world --timeout=300s || true
                        kubectl -n raegan get pods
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
