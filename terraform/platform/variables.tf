variable "aws_region" {
  type    = string
  default = "ap-south-1"
}

variable "cluster_name" {
  type    = string
  default = "raegan-eks"
}

variable "github_repo_url" {
  type        = string
  description = "Git repository clone URL"
}

variable "git_revision" {
  type    = string
  default = "master"
}

variable "git_path" {
  type    = string
  default = "helm/raegan"
}

variable "argocd_chart_version" {
  type    = string
  default = "7.8.23"
}

variable "argocd_namespace" {
  type    = string
  default = "argocd"
}

variable "app_namespace" {
  type    = string
  default = "raegan"
}
