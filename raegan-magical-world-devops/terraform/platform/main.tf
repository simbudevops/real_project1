resource "helm_release" "argocd" {
  name      = "argocd"
  namespace = var.argocd_namespace

  create_namespace = true

  repository = "https://argoproj.github.io/argo-helm"

  chart = "argo-cd"

  version = var.argocd_chart_version

  wait    = true
  timeout = 900
}

resource "kubernetes_manifest" "raegan_application" {
  depends_on = [
    helm_release.argocd
  ]

  manifest = {
    apiVersion = "argoproj.io/v1alpha1"

    kind = "Application"

    metadata = {
      name      = "raegan-magical-world"
      namespace = var.argocd_namespace
    }

    spec = {
      project = "default"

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
        automated = {
          prune    = true
          selfHeal = true
        }

        syncOptions = [
          "CreateNamespace=true"
        ]
      }
    }
  }
}
