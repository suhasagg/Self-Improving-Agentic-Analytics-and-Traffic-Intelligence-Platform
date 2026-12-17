terraform {
 required_version = ">= 1.5"
 required_providers {
  kubernetes = {
   source = "hashicorp/kubernetes"
   version = "~> 2.36"
  }
  helm = {
   source = "hashicorp/helm"
   version = "~> 2.17"
  }
 }
}
variable "namespace" { type = string }
variable "image_repository" { type = string }
variable "image_tag" { type = string }
variable "access_secret" { type = string }
variable "data_claim" { type = string }
provider "kubernetes" { config_path = pathexpand("~/.kube/config") }
provider "helm" {
 kubernetes { config_path = pathexpand("~/.kube/config") }
}
resource "helm_release" "analytics" {
 name = "agent-analytics"
 namespace = var.namespace
 chart = "${path.module}/../helm/agent-analytics"
 create_namespace = false
 values = [yamlencode({
   image = { repository = var.image_repository, tag = var.image_tag }
   existingAccessSecret = var.access_secret
   existingDataClaim = var.data_claim
 })]
}
