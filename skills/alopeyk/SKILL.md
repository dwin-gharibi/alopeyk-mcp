---
name: alopeyk
description: >-
  Use the alopeyk-mcp tools to work with Alopeyk (الوپیک), an Iranian on-demand
  delivery & logistics company. It wraps TWO services: On-Demand (consumer
  courier — geocode addresses, quote/track/create deliveries; tools alopeyk_*)
  and Alonomic (الونومیک, business parcels — pickup days, parcels, saved
  addresses; tools alonomic_*). Trigger when the user asks to look up an address,
  quote or track an Alopeyk delivery, send/manage an Alonomic parcel, or check
  their Alopeyk account.
---

# Alopeyk MCP skill

`alopeyk-mcp` wraps Alopeyk's two APIs as MCP tools. Pick the right tool and stay
safe with order/parcel creation.

- **On-Demand (`alopeyk_*`, `/api/v2/`):** consumer courier API. JWT Bearer
  (`access_token`). Address lookup, pricing, orders, config/profile, coupons,
  loyalty, and local URL helpers.
- **Alonomic (`alonomic_*`, `/business-service/api/v1/`):** business parcel API.
  Email/password login (cached token, re-login on 401) or a pre-issued
  `alonomic_token`. Parcels, pickup days, saved addresses, box sizes.
- Every call to both services sends `X-Requested-With: XMLHttpRequest`
  automatically.
- **Ordering (gated):** creating/updating/cancelling/finishing real
  deliveries/parcels and buying loyalty products need effective
  `ordering_allowed` (`enable_ordering=true` and `read_only=false`), or the tool
  returns `{"error": "ordering_disabled", ...}` and does nothing.

Every tool accepts an optional `instance` to choose which configured account /
environment to use (e.g. `biz`, `sandbox`, `readonly`). Call `list_instances` to
see what's configured (names, environment, base URLs,
`has_ondemand_credentials`, `has_alonomic_credentials`, `alonomic_auth_method`,
`enable_ordering`, `read_only`, `ordering_allowed`) — it never reveals credential
values.

## When to use which tool

| Goal | Tool(s) |
| --- | --- |
| Find/confirm an address | `alopeyk_location_suggestion(input, latlng?)`, `alopeyk_get_address(lat, lng)` |
| Quote a delivery | `alopeyk_get_price(transport_type, addresses, has_return?, cashed?, optimize?)` |
| Quote many at once | `alopeyk_get_batch_price(orders)` (≤15) |
| Pick a vehicle / city | `alopeyk_transport_types()`, `alopeyk_cities()` |
| Create a delivery | `alopeyk_create_order(...)` (gated by `enable_ordering`) |
| Track an order | `alopeyk_get_order(order_id)`, `alopeyk_tracking_url(order_token)` |
| Cancel / finish an order | `alopeyk_cancel_order(order_id, comment)`, `alopeyk_finish_order(order_id, comment?, rate?)` (gated) |
| Account / config | `alopeyk_get_profile()`, `alopeyk_get_config()` |
| Coupons / loyalty | `alopeyk_validate_coupon(code)`, `alopeyk_loyalty_products(product_id?, buy?)` (buy gated) |
| Invoice / payment links | `alopeyk_print_invoice_url(order_id, order_token)`, `alopeyk_payment_route(user_id, amount, gateway)` |
| Alonomic account / login | `alonomic_login()`, `alonomic_get_me()` |
| Pickup days | `alonomic_get_days()`, `alonomic_get_days_index()` |
| Estimate a parcel | `alonomic_calc_parcel(drop, parcel, pickup?)`, `alonomic_get_parcel_sizes()` |
| Create / view / change a parcel | `alonomic_create_parcel(...)`, `alonomic_get_parcel(parcel_id)`, `alonomic_update_parcel(...)`, `alonomic_cancel_parcel(parcel_id)` (create/update/cancel gated) |
| Saved addresses | `alonomic_get_saved_addresses()`, `alonomic_add_saved_address(...)`, `alonomic_delete_saved_address(address_id)` |
| Parcel status meaning | `alonomic_parcel_statuses()` |
| Discovery / health / docs | `list_instances`, `healthcheck`, `alopeyk_docs(topic?)` |

## Example sequences

### Quote a delivery (read-only)

1. `alopeyk_location_suggestion(input="...")` and/or `alopeyk_get_address(lat,
   lng)` to confirm origin and destination coordinates.
2. Build `addresses=[{type:"origin",lat,lng},{type:"destination",lat,lng}]`.
3. `alopeyk_get_price(transport_type="motorbike", addresses=...)` → report
   price, distance, duration. (The `quote_delivery` prompt automates this.)

### Create a delivery (real, money — be careful)

1. `list_instances` — confirm the target has `has_ondemand_credentials=true`
   **and** `ordering_allowed=true` (i.e. `enable_ordering=true` and
   `read_only=false`). If ordering is disabled, STOP and tell the user to set
   `enable_ordering=true` (and `read_only=false`); do not retry.
2. Confirm both addresses and quote with `alopeyk_get_price`.
3. Echo the exact delivery (origin, destination, transport_type, has_return,
   cashed, price) back to the user and get an explicit confirmation.
4. Only then call `alopeyk_create_order(...)`, then confirm with
   `alopeyk_get_order(order_id)` and share `alopeyk_tracking_url(token)`.

(The `create_delivery_safely` prompt encodes this checklist.)

### Send an Alonomic parcel (real, money — be careful)

1. `list_instances` — confirm `has_alonomic_credentials=true` **and**
   `ordering_allowed=true`. If not, STOP.
2. `alonomic_login` (or rely on the implicit login), then
   `alonomic_get_days_index` to choose a pickup `date` + `date_type`
   (`same`/`next`).
3. `alonomic_get_parcel_sizes` to choose a box `size`, then
   `alonomic_calc_parcel(drop, parcel, pickup?)` to estimate (does NOT book).
4. Echo the full parcel (drop address, parcel size/value/weight, pickup date)
   and the estimate; get explicit confirmation.
5. Only then `alonomic_create_parcel(drop, parcel, pickup, ...)`, then
   `alonomic_get_parcel(parcel_id)`; use `alonomic_parcel_statuses` to explain
   the status. (The `alonomic_send_parcel` prompt encodes this.)

## Rules

- Never reveal or guess credentials (`access_token`, `email`, `password`,
  `alonomic_token`). `list_instances` only exposes booleans and the auth method.
- Treat `alopeyk_create_order`, `alopeyk_cancel_order`, `alopeyk_finish_order`,
  `alopeyk_loyalty_products(buy=true)`, `alonomic_create_parcel`,
  `alonomic_update_parcel`, and `alonomic_cancel_parcel` as REAL, billable
  actions. Always confirm parameters first; they are gated by `enable_ordering`.
- Pricing/estimate tools (`alopeyk_get_price`, `alopeyk_get_batch_price`,
  `alonomic_calc_parcel`) never book anything — use them freely to inform the
  user.
- Addresses use coordinates: build `{type, lat, lng}` stops for On-Demand;
  Alonomic uses `{province, city, ...}` address blocks.
- Prices are in the account's currency (Toman/Rial) — keep units clear.
- If an On-Demand tool returns an auth error, the instance has no `access_token`;
  if an Alonomic tool does, it has no email/password or `alonomic_token`.
- This is an unofficial integration with Alopeyk / Alonomic.
