# Examples

Small, runnable examples for `alopeyk-mcp`. None of these require network
access — they introspect the server locally.

## `inspect_server.py`

Builds the FastMCP server and prints the service metadata (both On-Demand and
Alonomic bases), every registered tool (with a one-line summary and its
parameters), the registered prompts, and the full JSON Schema for
`alopeyk_create_order`.

```bash
python examples/inspect_server.py
```

This is handy for confirming what an MCP client will see when it lists tools and
prompts, and for double-checking that each tool exposes the optional `instance`
argument.

## Calling a tool for real

The offline/static tools (`alopeyk_docs`, `alopeyk_transport_types`,
`alopeyk_cities`, the URL helpers, `alonomic_parcel_statuses`) work with zero
configuration:

```bash
python -m alopeyk_mcp            # stdio
# then call alopeyk_transport_types from your MCP client
```

On-Demand tools need an `access_token`; Alonomic tools need email + password (or
an `alonomic_token`). To create real deliveries/parcels, also enable ordering:

```bash
export ALOPEYK_ACCESS_TOKEN=your-ondemand-jwt
export ALOPEYK_EMAIL=ops@example.com
export ALOPEYK_PASSWORD=your-password
export ALOPEYK_ENABLE_ORDERING=true     # required for create/cancel/finish + parcels
python -m alopeyk_mcp
```

Then call, e.g., `alopeyk_get_price`, `alonomic_calc_parcel`, or (when ordering
is enabled) `alopeyk_create_order` from your client. Omit `instance` to use the
default, or pass `"instance": "<name>"` to target a specific configured account
(discover names with `list_instances`).
