resource "helm_release" "argocd" {
  name             = "argocd"
  namespace        = var.argocd_namespace
  create_namespace = true

  repository = "https://argoproj.github.io/argo-helm"
  chart      = "argo-cd"
  version    = var.argocd_chart_version

  wait    = true
  timeout = 900

  values = [yamlencode({
    configs = {
      params = {
        "server.insecure" = true # serve plain HTTP on port 80 behind the LB
      }
    }
    server = {
      service = {
        type = "LoadBalancer"
      }
    }
  })]
}

# Registers the Application using the argocd-apps chart (no CRD problem at plan time)
resource "helm_release" "argocd_apps" {
  depends_on = [helm_release.argocd]

  name      = "argocd-apps"
  namespace = var.argocd_namespace

  repository = "https://argoproj.github.io/argo-helm"
  chart      = "argocd-apps"
  version    = "2.0.2"

  values = [yamlencode({
    applications = {
      "raegan-magical-world" = {
        namespace = var.argocd_namespace
        project   = "default"

        source = {
          repoURL        = var.github_repo_url
          targetRevision = var.git_revision
          path           = var.git_path
          helm = {
            valueFiles = ["values.yaml"]
          }
        }

        destination = {
          server    = "https://kubernetes.default.svc"
          namespace = var.app_namespace
        }

        syncPolicy = {
          automated   = { prune = true, selfHeal = true }
          syncOptions = ["CreateNamespace=true"]
        }
      }
    }
  })]
}

data "kubernetes_secret_v1" "argocd_admin" {
  depends_on = [helm_release.argocd]

  metadata {
    name      = "argocd-initial-admin-secret"
    namespace = var.argocd_namespace
  }
}
