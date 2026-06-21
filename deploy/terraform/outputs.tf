output "namespace" {
  description = "Namespace alopeyk-mcp is deployed into."
  value       = kubernetes_namespace.this.metadata[0].name
}

output "service_name" {
  description = "ClusterIP Service name for alopeyk-mcp."
  value       = kubernetes_service.this.metadata[0].name
}

output "instance_names" {
  description = "Names of the configured Alopeyk instances (no secrets)."
  value       = keys(var.instances)
}

output "ordering_enabled_instances" {
  description = "Names of instances with delivery/parcel ordering enabled."
  value       = [for name, cfg in var.instances : name if cfg.enable_ordering]
}

output "deployment_name" {
  description = "Deployment name."
  value       = kubernetes_deployment.this.metadata[0].name
}
