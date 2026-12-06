output "argocd_namespace" {
  value = var.argocd_namespace
}

output "gitops_application" {
  value = "raegan-magical-world"
}

output "argocd_port_forward" {
  value = "kubectl port-forward svc/argocd-server -n ${var.argocd_namespace} 8080:443"
}
