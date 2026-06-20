from __future__ import annotations

from mcp.server.fastmcp import FastMCP

_QUOTE_DELIVERY_DESC = (
    "Geocode origin/destination then quote an On-Demand delivery with "
    "alopeyk_get_price."
)
_CREATE_DELIVERY_SAFELY_DESC = (
    "A careful checklist for creating an On-Demand order: confirm addresses, "
    "type, and price, and that enable_ordering is on, before booking a REAL "
    "delivery."
)
_TRACK_ORDER_DESC = (
    "Fetch an On-Demand order's status and build its public tracking URL."
)
_ALONOMIC_SEND_PARCEL_DESC = (
    "Send an Alonomic business parcel safely: login, check pickup days, "
    "estimate, then create the parcel after confirmation."
)
_ADDRESS_BOOK_DESC = (
    "Review Alonomic saved pickup addresses and the available parcel box sizes."
)


def register(mcp: FastMCP) -> None:
    """Register the Alopeyk prompts on ``mcp``."""

    @mcp.prompt(description=_QUOTE_DELIVERY_DESC)
    def quote_delivery(
        origin: str = "",
        destination: str = "",
        transport_type: str = "",
        instance: str = "",
    ) -> str:
        """Geocode the stops and quote an On-Demand delivery price."""
        instance_hint = (
            f" Use instance='{instance}' on every tool call."
            if instance
            else " Omit 'instance' to use the default."
        )
        chosen_type = transport_type or "(pick a sensible default, e.g. motorbike)"
        stops = (
            f"Origin: {origin or '(ask the user)'}; "
            f"destination: {destination or '(ask the user)'}; "
            f"transport_type: {chosen_type}."
        )
        return (
            "You are helping the user quote an Alopeyk (الوپیک) On-Demand "
            "delivery. This is read-only — quoting never books anything."
            f"{instance_hint}\n\n"
            f"{stops}\n\n"
            "Steps:\n"
            "1. Resolve each stop to coordinates: if you only have text, call "
            "alopeyk_location_suggestion(input=...) and/or "
            "alopeyk_get_address(lat, lng) to confirm. Build an addresses list "
            "of {type, lat, lng} with one type='origin' and one or more "
            "type='destination'.\n"
            "2. If unsure which vehicle fits, call alopeyk_transport_types and "
            "pick one (motorbike for small items, cargo for large).\n"
            "3. Call alopeyk_get_price(transport_type, addresses, has_return?, "
            "cashed?) and report price, distance, duration, and the user's "
            "credit. Prices are in the account's currency (Toman/Rial).\n\n"
            "Do NOT call alopeyk_create_order from this prompt — quoting only."
        )

    @mcp.prompt(description=_CREATE_DELIVERY_SAFELY_DESC)
    def create_delivery_safely(
        origin: str = "",
        destination: str = "",
        transport_type: str = "",
        instance: str = "",
    ) -> str:
        """Careful checklist that confirms params and ordering-enabled first."""
        params = (
            f"Proposed delivery — origin={origin or '?'}, "
            f"destination={destination or '?'}, "
            f"transport_type={transport_type or '?'}, "
            f"instance={instance or '(default)'}."
        )
        return (
            "You are about to help create a REAL Alopeyk On-Demand delivery via "
            "alopeyk-mcp. A courier is dispatched and the account is charged — "
            "proceed carefully and only after explicit user confirmation.\n\n"
            f"{params}\n\n"
            "Safety checklist (do these in order):\n"
            "1. Confirm the instance: call list_instances and verify the target "
            "has has_ondemand_credentials=true AND ordering_allowed=true. If "
            "ordering_allowed is false (because enable_ordering is off OR "
            "read_only is on), STOP — explain that creating/cancelling/finishing "
            "deliveries is disabled and the operator must set enable_ordering="
            "true and read_only=false (the tools otherwise return an "
            "'ordering_disabled' refusal).\n"
            "2. Resolve and confirm BOTH addresses (alopeyk_location_suggestion "
            "/ alopeyk_get_address); build the addresses list of {type, lat, "
            "lng}.\n"
            "3. Quote first: call alopeyk_get_price(transport_type, addresses) "
            "and show the price, distance, and duration.\n"
            "4. Echo the exact delivery (origin, destination, transport_type, "
            "has_return, cashed, price) back to the user and ask for an explicit "
            "'yes'.\n"
            "5. Only then call alopeyk_create_order(...), and confirm the result "
            "with alopeyk_get_order(order_id) plus alopeyk_tracking_url(token).\n"
            "\nNever create a delivery the user did not clearly approve, and "
            "never reveal the access token."
        )

    @mcp.prompt(description=_TRACK_ORDER_DESC)
    def track_order(order_id: str = "", instance: str = "") -> str:
        """Fetch an order's status and build its tracking URL."""
        instance_hint = (
            f" Use instance='{instance}' on every tool call."
            if instance
            else " Omit 'instance' to use the default."
        )
        target = (
            f"order_id={order_id}." if order_id else "the order_id from the user."
        )
        return (
            "You are helping the user track an Alopeyk On-Demand order using "
            f"alopeyk-mcp. Work with {target}{instance_hint}\n\n"
            "Steps:\n"
            "1. Call alopeyk_get_order(order_id) and report the status, the "
            "courier info, the next address, and the ETA (eta_minimal).\n"
            "2. If the order has a tracking token, call "
            "alopeyk_tracking_url(order_token=...) and give the user the public "
            "tracking link.\n\n"
            "This is read-only — do not cancel or finish the order unless the "
            "user explicitly asks (those are gated by enable_ordering)."
        )

    @mcp.prompt(description=_ALONOMIC_SEND_PARCEL_DESC)
    def alonomic_send_parcel(
        province: str = "",
        city: str = "",
        instance: str = "",
    ) -> str:
        """Login -> days/index -> calc -> create an Alonomic parcel safely."""
        where = (
            f"Destination province/city: {province or '?'} / {city or '?'}."
        )
        instance_hint = (
            f" Use instance='{instance}' on every tool call."
            if instance
            else " Omit 'instance' to use the default."
        )
        return (
            "You are helping the user send a REAL Alonomic (الونومیک) business "
            "parcel via alopeyk-mcp. Creating a parcel is billable — proceed "
            f"carefully and confirm before booking.{instance_hint}\n\n"
            f"{where}\n\n"
            "Steps:\n"
            "1. Confirm the instance: call list_instances and verify "
            "has_alonomic_credentials=true AND ordering_allowed=true. If "
            "ordering_allowed is false, STOP and tell the operator to set "
            "enable_ordering=true and read_only=false (the create/update/cancel "
            "parcel tools otherwise return an 'ordering_disabled' refusal).\n"
            "2. Call alonomic_login (or rely on the implicit login), then "
            "alonomic_get_days_index to pick a pickup date and date_type "
            "('same' or 'next').\n"
            "3. Call alonomic_get_parcel_sizes to choose a box size, and "
            "alonomic_calc_parcel(drop, parcel, pickup?) to estimate the price "
            "and dimensions (this does NOT book anything).\n"
            "4. Echo the full parcel (drop address, parcel size/value/weight, "
            "pickup date) and the estimated price back to the user; get an "
            "explicit 'yes'.\n"
            "5. Only then call alonomic_create_parcel(drop, parcel, pickup, ...) "
            "and confirm with alonomic_get_parcel(parcel_id). Use "
            "alonomic_parcel_statuses to explain the status code.\n\n"
            "Never create a parcel the user did not approve; never reveal the "
            "email/password or token."
        )

    @mcp.prompt(description=_ADDRESS_BOOK_DESC)
    def address_book(instance: str = "") -> str:
        """Review Alonomic saved addresses and parcel box sizes."""
        instance_hint = (
            f" Use instance='{instance}' on every tool call."
            if instance
            else " Omit 'instance' to use the default."
        )
        return (
            "You are helping the user manage their Alonomic (الونومیک) pickup "
            f"address book and review box sizes via alopeyk-mcp.{instance_hint}\n\n"
            "Steps:\n"
            "1. Call alonomic_get_saved_addresses to list the saved pickup "
            "addresses (title, address, contact).\n"
            "2. Call alonomic_get_parcel_sizes to show the available box sizes "
            "and their dimensions, so the user can pick one when sending.\n"
            "3. To add an address, confirm the details first, then call "
            "alonomic_add_saved_address(title, lat, lng, address, ...). To remove "
            "one, confirm which, then alonomic_delete_saved_address(address_id).\n"
            "\nAdding/deleting addresses is address-book management (not a "
            "delivery) and is not gated by enable_ordering, but still confirm "
            "deletions with the user first."
        )
