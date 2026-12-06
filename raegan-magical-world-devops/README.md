# Raegan Magical World DevOps

## Architecture

React Frontend
    |
    v
Docker Image
    |
    v
Docker Hub
    |
    v
AWS EKS
    |
    v
Kubernetes LoadBalancer

FastAPI Backend
    |
    v
Docker Image
    |
    v
Docker Hub
    |
    v
Kubernetes ClusterIP

Terraform creates AWS infrastructure and installs Argo CD.
GitHub Actions or Jenkins builds and pushes images.
Argo CD watches Git and deploys the Helm chart.

## Prerequisites

- AWS CLI
- Terraform
- kubectl
- Helm
- Docker
- Git
- Python 3
- Docker Hub account

## Step 1: Build Docker images

docker login

docker build -f Dockerfile.backend \
  -t YOUR_DOCKERHUB_USERNAME/raegan-backend:latest .

docker build -f Dockerfile.frontend \
  --build-arg VITE_API_URL=/api \
  -t YOUR_DOCKERHUB_USERNAME/raegan-frontend:latest .

## Step 2: Push images

docker push YOUR_DOCKERHUB_USERNAME/raegan-backend:latest

docker push YOUR_DOCKERHUB_USERNAME/raegan-frontend:latest

## Step 3: Create AWS EKS

cd terraform/cluster

cp terraform.tfvars.example terraform.tfvars

terraform init

terraform fmt -recursive

terraform validate

terraform plan

terraform apply

## Step 4: Configure kubectl

aws eks update-kubeconfig \
  --region ap-south-1 \
  --name raegan-eks

kubectl get nodes

## Step 5: Install Argo CD and register GitOps application

cd ../platform

cp terraform.tfvars.example terraform.tfvars

# Edit terraform.tfvars and set your Git repository URL.

terraform init

terraform fmt -recursive

terraform validate

terraform plan

terraform apply

## Step 6: Verify Argo CD

kubectl get pods -n argocd

kubectl get applications -n argocd

## Step 7: Verify application

kubectl get pods -n raegan

kubectl get svc -n raegan

kubectl get svc raegan-frontend -n raegan -w

Open the external address assigned to raegan-frontend.

## Step 8: Argo CD UI

kubectl port-forward svc/argocd-server -n argocd 8080:443

Get initial password:

kubectl get secret argocd-initial-admin-secret \
  -n argocd \
  -o jsonpath="{.data.password}" | base64 -d

Open:

https://localhost:8080

Change the initial password and keep access restricted.

## Step 9: Destroy infrastructure

Destroy the platform stack first:

cd terraform/platform

terraform destroy

Then destroy EKS:

cd ../cluster

terraform destroy
