# Deploying alopeyk-mcp

`alopeyk-mcp` is a small, stateless Python process. It reads all configuration
from the environment, so it deploys cleanly as a container and scales
horizontally. For network access, run it with an HTTP transport:

```bash
python -m alopeyk_mcp --transport streamable-http --host 0.0.0.0 --port 8000
```

This directory contains four ways to deploy it.

## 1. Docker / Compose

From the repo root:

```bash
docker build -t alopeyk-mcp:latest .
docker compose up            # one process, two instances (see ../docker-compose.yml)
```

## 2. Kubernetes (raw manifests)

[`kubernetes/`](./kubernetes) holds plain manifests plus a Kustomization:

```bash
# Put the real credentials in a Secret first (do NOT commit real values):
cp kubernetes/secret.example.yaml kubernetes/secret.yaml
$EDITOR kubernetes/secret.yaml

kubectl apply -k kubernetes/
```

Included: `namespace`, `configmap`, `secret.example`, `deployment`, `service`,
`ingress`, `hpa`, and `kustomization`. The ConfigMap carries the `environment`,
optional base/tracking URLs, the safety flags (`enable_ordering`, `read_only`),
and the default instance; the Secret carries the credentials (`access_token` for
On-Demand, `email` + `password` or `alonomic_token` for Alonomic).

## 3. Helm

[`helm/alopeyk-mcp/`](./helm/alopeyk-mcp) is a self-contained chart:

```bash
helm install alopeyk-mcp ./helm/alopeyk-mcp \
  --set-string secrets.ALOPEYK__INSTANCES__DEFAULT__ACCESS_TOKEN=your-ondemand-jwt \
  --set-string env.ALOPEYK__INSTANCES__DEFAULT__ENABLE_ORDERING=false \
  --set-string env.ALOPEYK__INSTANCES__DEFAULT__READ_ONLY=false
# Add Alonomic credentials too:
#   --set-string secrets.ALOPEYK__INSTANCES__DEFAULT__EMAIL=ops@example.com \
#   --set-string secrets.ALOPEYK__INSTANCES__DEFAULT__PASSWORD=your-password
```

Toggle autoscaling and ingress via `values.yaml`.

## 4. Terraform

[`terraform/`](./terraform) templates the Kubernetes Deployment + ConfigMap +
Secret with a typed `instances` map so each named Alopeyk account gets its own
environment, (sensitive) credentials, and safety flags. Credential and flag
fields are `optional()`, so set only what you need:

```hcl
module "alopeyk_mcp" {
  source = "./terraform"
  instances = {
    biz = {
      environment     = "production"
      access_token    = var.biz_ondemand_jwt  # sensitive
      email           = var.biz_email
      password        = var.biz_password       # sensitive
      enable_ordering = true
    }
    sandbox = {
      environment     = "sandbox"
      access_token    = var.sandbox_jwt        # sensitive
      enable_ordering = true
    }
    # strictly read-only viewer:
    readonly = {
      environment  = "production"
      access_token = var.viewer_jwt            # sensitive
      read_only    = true
    }
  }
  default_instance = "biz"
}
```

```bash
cd terraform
terraform init
terraform apply
```

## Configuration

Every deployment configures the server through the same environment variables as
the CLI (see the top-level [README](../README.md)):

- Shorthand: `ALOPEYK_ENVIRONMENT`, `ALOPEYK_ACCESS_TOKEN`, `ALOPEYK_EMAIL` +
  `ALOPEYK_PASSWORD` (or `ALOPEYK_ALONOMIC_TOKEN`), `ALOPEYK_ENABLE_ORDERING`,
  `ALOPEYK_READ_ONLY`.
- Nested / multi-instance: `ALOPEYK__INSTANCES__<NAME>__ENVIRONMENT`,
  `__ACCESS_TOKEN`, `__EMAIL` + `__PASSWORD` (or `__ALONOMIC_TOKEN`),
  `__ENABLE_ORDERING`, `__READ_ONLY`, `ALOPEYK__DEFAULT_INSTANCE`.

Keep credentials (access_token / email / password / alonomic_token) in Secrets
(Kubernetes/Helm) or a secret manager (Terraform) — never in ConfigMaps or
version control. The `list_instances` tool never returns credential values.

## Ordering safety

One gate (default `false`), carried in the ConfigMap:

- `enable_ordering` gates creating/updating/cancelling/finishing real deliveries
  and parcels (and buying loyalty products).

A master `read_only` flag forces it off. Leave the gate off for read-only/viewer
accounts and turn it on only for accounts you intend to act with. When the gate
is off, the relevant tools return a structured `ordering_disabled` refusal and
never touch the API.

## Scaling notes

- The process is stateless; run multiple replicas freely.
- One process can front many Alopeyk accounts/environments — add more
  `ALOPEYK__INSTANCES__<NAME>__*` variables, no code change.
- The HPA manifests scale on CPU so bursty load spreads across replicas. Back
  off on HTTP 429 if Alopeyk rate-limits you.
