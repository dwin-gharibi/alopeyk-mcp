locals {
  labels = {
    "app.kubernetes.io/name"    = "alopeyk-mcp"
    "app.kubernetes.io/part-of" = "alopeyk-mcp"
  }

  instance_env = merge([
    for name, cfg in var.instances : merge(
      {
        "ALOPEYK__INSTANCES__${upper(name)}__ENVIRONMENT"     = cfg.environment
        "ALOPEYK__INSTANCES__${upper(name)}__ENABLE_ORDERING" = tostring(cfg.enable_ordering)
        "ALOPEYK__INSTANCES__${upper(name)}__READ_ONLY"       = tostring(cfg.read_only)
      },
      cfg.ondemand_base_url != "" ? {
        "ALOPEYK__INSTANCES__${upper(name)}__ONDEMAND_BASE_URL" = cfg.ondemand_base_url
      } : {},
      cfg.business_base_url != "" ? {
        "ALOPEYK__INSTANCES__${upper(name)}__BUSINESS_BASE_URL" = cfg.business_base_url
      } : {},
      cfg.tracking_url != "" ? {
        "ALOPEYK__INSTANCES__${upper(name)}__TRACKING_URL" = cfg.tracking_url
      } : {},
    )
  ]...)

  config_env = merge(local.instance_env, {
    "ALOPEYK__DEFAULT_INSTANCE" = var.default_instance
    "ALOPEYK__LOG_LEVEL"        = var.log_level
  })

  secret_env = merge(
    {
      for name, cfg in var.instances :
      "ALOPEYK__INSTANCES__${upper(name)}__ACCESS_TOKEN" => cfg.access_token
      if cfg.access_token != ""
    },
    {
      for name, cfg in var.instances :
      "ALOPEYK__INSTANCES__${upper(name)}__EMAIL" => cfg.email
      if cfg.email != ""
    },
    {
      for name, cfg in var.instances :
      "ALOPEYK__INSTANCES__${upper(name)}__PASSWORD" => cfg.password
      if cfg.password != ""
    },
    {
      for name, cfg in var.instances :
      "ALOPEYK__INSTANCES__${upper(name)}__ALONOMIC_TOKEN" => cfg.alonomic_token
      if cfg.alonomic_token != ""
    },
  )
}

resource "kubernetes_namespace" "this" {
  metadata {
    name   = var.namespace
    labels = local.labels
  }
}

resource "kubernetes_config_map" "this" {
  metadata {
    name      = "alopeyk-mcp-config"
    namespace = kubernetes_namespace.this.metadata[0].name
    labels    = local.labels
  }
  data = local.config_env
}

resource "kubernetes_secret" "this" {
  metadata {
    name      = "alopeyk-mcp-secrets"
    namespace = kubernetes_namespace.this.metadata[0].name
    labels    = local.labels
  }
  type = "Opaque"
  data = local.secret_env
}

resource "kubernetes_deployment" "this" {
  metadata {
    name      = "alopeyk-mcp"
    namespace = kubernetes_namespace.this.metadata[0].name
    labels    = local.labels
  }

  spec {
    replicas = var.replicas

    selector {
      match_labels = local.labels
    }

    template {
      metadata {
        labels = local.labels
        annotations = {
          "checksum/config" = sha256(jsonencode(local.config_env))
          "checksum/secret" = sha256(jsonencode(local.secret_env))
        }
      }

      spec {
        security_context {
          run_as_non_root = true
          run_as_user     = 10001
        }

        container {
          name              = "alopeyk-mcp"
          image             = var.image
          image_pull_policy = "IfNotPresent"
          args = [
            "--transport", "streamable-http",
            "--host", "0.0.0.0",
            "--port", "8000",
          ]

          port {
            name           = "http"
            container_port = 8000
          }

          env_from {
            config_map_ref {
              name = kubernetes_config_map.this.metadata[0].name
            }
          }
          env_from {
            secret_ref {
              name = kubernetes_secret.this.metadata[0].name
            }
          }

          resources {
            requests = {
              cpu    = "50m"
              memory = "128Mi"
            }
            limits = {
              cpu    = "500m"
              memory = "256Mi"
            }
          }

          security_context {
            allow_privilege_escalation = false
            read_only_root_filesystem  = true
            capabilities {
              drop = ["ALL"]
            }
          }
        }
      }
    }
  }
}

resource "kubernetes_service" "this" {
  metadata {
    name      = "alopeyk-mcp"
    namespace = kubernetes_namespace.this.metadata[0].name
    labels    = local.labels
  }

  spec {
    selector = local.labels
    type     = "ClusterIP"

    port {
      name        = "http"
      port        = 80
      target_port = "http"
      protocol    = "TCP"
    }
  }
}
