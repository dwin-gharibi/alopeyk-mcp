variable "kubeconfig_path" {
  description = "Path to the kubeconfig file."
  type        = string
  default     = "~/.kube/config"
}

variable "kube_context" {
  description = "kubeconfig context to use (empty = current-context)."
  type        = string
  default     = ""
}

variable "namespace" {
  description = "Namespace to deploy alopeyk-mcp into."
  type        = string
  default     = "alopeyk-mcp"
}

variable "image" {
  description = "Container image for alopeyk-mcp."
  type        = string
  default     = "ghcr.io/alopeyk-mcp/alopeyk-mcp:latest"
}

variable "replicas" {
  description = "Number of replicas."
  type        = number
  default     = 2
}

variable "default_instance" {
  description = "Name of the instance used when a tool omits 'instance'."
  type        = string
  default     = "default"
}

variable "log_level" {
  description = "Log level for the server."
  type        = string
  default     = "INFO"
}

variable "instances" {
  description = "Map of named Alopeyk instances to their config."
  type = map(object({
    environment       = optional(string, "production")
    ondemand_base_url = optional(string, "")
    business_base_url = optional(string, "")
    tracking_url      = optional(string, "")
    access_token      = optional(string, "")
    email             = optional(string, "")
    password          = optional(string, "")
    alonomic_token    = optional(string, "")
    enable_ordering   = optional(bool, false)
    read_only         = optional(bool, false)
  }))
  sensitive = true

  default = {
    default = {
      environment     = "production"
      enable_ordering = false
      read_only       = false
    }
  }
}
