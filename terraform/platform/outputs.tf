output "argocd_namespace" {
  value = var.argocd_namespace
}

output "gitops_application" {
  value = "raegan-magical-world"
}

output "argocd_admin_username" {
  value = "admin"
}

output "argocd_admin_password" {
  value     = data.kubernetes_secret_v1.argocd_admin.data["password"]
  sensitive = true
}

output "argocd_url_command" {
  value = "kubectl -n ${var.argocd_namespace} get svc argocd-server -o jsonpath='{.status.loadBalancer.ingress[0].hostname}'"
}
