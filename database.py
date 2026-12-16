from datetime import datetime, timezone
from decimal import Decimal
import os
import secrets
import string

import boto3
from boto3.dynamodb.conditions import Key
from boto3.dynamodb.types import TypeSerializer
from botocore.exceptions import ClientError

ROWS = list(string.ascii_uppercase)  # A (0) through Z (25) -> 26 rows
SEATS_PER_ROW = 18  # 1..18 -> 468 seats total

_SERIALIZER = TypeSerializer()


class DuplicateUserError(Exception):
    """Raised when registering an email that already exists."""


class SeatAlreadyBookedError(Exception):
    """Raised when one or more requested seats are already locked in DynamoDB."""


def get_aws_region() -> str:
    """Return configured AWS region (defaults to ap-south-1)."""
    return (
        os.environ.get("AWS_REGION")
        or os.environ.get("AWS_DEFAULT_REGION")
        or "ap-south-1"
    )


def get_dynamodb_endpoint_url() -> str | None:
    """Return optional DynamoDB Local endpoint URL for development, else None."""
    val = os.environ.get("DYNAMODB_ENDPOINT_URL", "").strip()
    return val or None


def get_table_names() -> dict[str, str]:
    """Return DynamoDB table names using optional DYNAMODB_TABLE_PREFIX."""
    prefix = os.environ.get("DYNAMODB_TABLE_PREFIX", "tick_")
    return {
        "users": f"{prefix}users",
        "movies": f"{prefix}movies",
        "theatres": f"{prefix}theatres",
        "showtimes": f"{prefix}showtimes",
        "bookings": f"{prefix}bookings",
        "booked_seats": f"{prefix}booked_seats",
    }


def _boto_kwargs() -> dict:
    """Build boto3 kwargs using default AWS credential chain (EC2 IAM role)."""
    kwargs = {"region_name": get_aws_region()}
    endpoint_url = get_dynamodb_endpoint_url()
    if endpoint_url:
        kwargs["endpoint_url"] = endpoint_url
    return kwargs


def get_dynamodb_resource():
    """Return a boto3 DynamoDB service resource using IAM role / default credentials."""
    return boto3.resource("dynamodb", **_boto_kwargs())


def get_dynamodb_client():
    """Return a boto3 DynamoDB low-level client using IAM role / default credentials."""
    return boto3.client("dynamodb", **_boto_kwargs())


def _table(logical_name: str, resource=None):
    """Return a boto3 Table object for the logical table name."""
    ddb = resource or get_dynamodb_resource()
    return ddb.Table(get_table_names()[logical_name])


def to_ddb(value):
    """Recursively convert Python floats into Decimal for DynamoDB compatibility."""
    if isinstance(value, bool):
        return value
    if isinstance(value, float):
        return Decimal(str(value))
    if isinstance(value, dict):
        return {k: to_ddb(v) for k, v in value.items() if v is not None}
    if isinstance(value, list):
        return [to_ddb(v) for v in value]
    return value


def from_ddb(value):
    """Recursively convert DynamoDB Decimal numbers back to int or float."""
    if isinstance(value, Decimal):
        return int(value) if value % 1 == 0 else float(value)
    if isinstance(value, dict):
        return {k: from_ddb(v) for k, v in value.items()}
    if isinstance(value, list):
        return [from_ddb(v) for v in value]
    return value


def _serialize_item(item: dict) -> dict:
    """Serialize a Python dict into low-level DynamoDB AttributeValue format."""
    cleaned = to_ddb(item)
    return {k: _SERIALIZER.serialize(v) for k, v in cleaned.items()}


def _scan_all(table, **kwargs) -> list[dict]:
    """Scan all pages of a DynamoDB table and return deserialized Python dicts."""
    items = []
    scan_kwargs = dict(kwargs)
    while True:
        resp = table.scan(**scan_kwargs)
        items.extend(from_ddb(item) for item in resp.get("Items", []))
        last_key = resp.get("LastEvaluatedKey")
        if not last_key:
            break
        scan_kwargs["ExclusiveStartKey"] = last_key
    return items


def _query_all(table, **kwargs) -> list[dict]:
    """Query all pages from a DynamoDB table/index and return deserialized dicts."""
    items = []
    query_kwargs = dict(kwargs)
    while True:
        resp = table.query(**query_kwargs)
        items.extend(from_ddb(item) for item in resp.get("Items", []))
        last_key = resp.get("LastEvaluatedKey")
        if not last_key:
            break
        query_kwargs["ExclusiveStartKey"] = last_key
    return items


def _is_missing_table_error(err: ClientError) -> bool:
    return err.response.get("Error", {}).get("Code") == "ResourceNotFoundException"


# ---------------------------------------------------------------------------
# Catalog & Read Helpers (Movies, Theatres, Showtimes)
# ---------------------------------------------------------------------------


def list_movies(featured_only: bool = False, include_theatre_name: bool = False) -> list[dict]:
    """Return movies sorted by ID, optionally filtered or enriched with primary theatre_name."""
    ddb = get_dynamodb_resource()
    try:
        movies = _scan_all(_table("movies", ddb))
    except ClientError as err:
        if _is_missing_table_error(err):
            return []
        raise

    movies.sort(key=lambda m: int(m["id"]))
    if featured_only:
        movies = [m for m in movies if int(m.get("is_featured", 0)) == 1]

    if include_theatre_name and movies:
        showtimes = list_showtimes(ddb=ddb)
        theatres_by_id = {int(t["id"]): t for t in list_theatres(ddb=ddb)}
        primary_theatre_by_movie: dict[int, str] = {}
        for st in sorted(showtimes, key=lambda s: int(s["id"])):
            mid = int(st["movie_id"])
            if mid not in primary_theatre_by_movie:
                th = theatres_by_id.get(int(st["theatre_id"]))
                if th:
                    primary_theatre_by_movie[mid] = th["name"]
        for m in movies:
            m["theatre_name"] = primary_theatre_by_movie.get(int(m["id"]), "")

    return movies


def get_movie(movie_id: int) -> dict | None:
    """Return a single movie dict by numeric ID, or None."""
    try:
        resp = _table("movies").get_item(Key={"id": int(movie_id)})
    except ClientError as err:
        if _is_missing_table_error(err):
            return None
        raise
    item = resp.get("Item")
    return from_ddb(item) if item else None


def list_theatres(ddb=None) -> list[dict]:
    """Return all theatres sorted by ID."""
    try:
        theatres = _scan_all(_table("theatres", ddb))
    except ClientError as err:
        if _is_missing_table_error(err):
            return []
        raise
    theatres.sort(key=lambda t: int(t["id"]))
    return theatres


def get_theatre(theatre_id: int) -> dict | None:
    """Return a single theatre dict by numeric ID, or None."""
    try:
        resp = _table("theatres").get_item(Key={"id": int(theatre_id)})
    except ClientError as err:
        if _is_missing_table_error(err):
            return None
        raise
    item = resp.get("Item")
    return from_ddb(item) if item else None


def list_showtimes(movie_id: int | None = None, theatre_id: int | None = None, ddb=None) -> list[dict]:
    """Return showtimes sorted by ID, optionally filtered by movie_id or theatre_id via GSI."""
    tbl = _table("showtimes", ddb)
    try:
        if movie_id is not None:
            items = _query_all(
                tbl,
                IndexName="movie_id-index",
                KeyConditionExpression=Key("movie_id").eq(int(movie_id)),
            )
        elif theatre_id is not None:
            items = _query_all(
                tbl,
                IndexName="theatre_id-index",
                KeyConditionExpression=Key("theatre_id").eq(int(theatre_id)),
            )
        else:
            items = _scan_all(tbl)
    except ClientError as err:
        if _is_missing_table_error(err):
            return []
        raise
    items.sort(key=lambda s: int(s["id"]))
    return items


def count_showtimes() -> int:
    """Return total number of scheduled showtimes."""
    tbl = _table("showtimes")
    total = 0
    scan_kwargs = {"Select": "COUNT"}
    try:
        while True:
            resp = tbl.scan(**scan_kwargs)
            total += int(resp.get("Count", 0))
            last_key = resp.get("LastEvaluatedKey")
            if not last_key:
                break
            scan_kwargs["ExclusiveStartKey"] = last_key
    except ClientError as err:
        if _is_missing_table_error(err):
            return 0
        raise
    return total


def get_showtime(showtime_id: int) -> dict | None:
    """Return a raw showtime record by ID, or None."""
    try:
        resp = _table("showtimes").get_item(Key={"id": int(showtime_id)})
    except ClientError as err:
        if _is_missing_table_error(err):
            return None
        raise
    item = resp.get("Item")
    return from_ddb(item) if item else None


def get_enriched_showtime(showtime_id: int) -> dict | None:
    """Return a showtime merged with its movie and theatre details."""
    ddb = get_dynamodb_resource()
    try:
        st_resp = _table("showtimes", ddb).get_item(Key={"id": int(showtime_id)})
    except ClientError as err:
        if _is_missing_table_error(err):
            return None
        raise

    raw_st = st_resp.get("Item")
    if not raw_st:
        return None
    st = from_ddb(raw_st)

    movie_resp = _table("movies", ddb).get_item(Key={"id": int(st["movie_id"])})
    theatre_resp = _table("theatres", ddb).get_item(Key={"id": int(st["theatre_id"])})
    movie = from_ddb(movie_resp["Item"]) if movie_resp.get("Item") else {}
    theatre = from_ddb(theatre_resp["Item"]) if theatre_resp.get("Item") else {}

    return {
        **st,
        "movie_title": movie.get("title", ""),
        "tagline": movie.get("tagline", ""),
        "movie_format": movie.get("format", ""),
        "duration_mins": movie.get("duration_mins", 0),
        "rating": movie.get("rating", ""),
        "poster_url": movie.get("poster_url", ""),
        "backdrop_url": movie.get("backdrop_url", ""),
        "accent_color": movie.get("accent_color", "#a3e635"),
        "theatre_name": theatre.get("name", ""),
        "location": theatre.get("location", ""),
        "screen_name": theatre.get("screen_name", ""),
        "audio_system": theatre.get("audio_system", ""),
    }


# ---------------------------------------------------------------------------
# User Account Helpers
# ---------------------------------------------------------------------------


def get_user_by_email(email: str) -> dict | None:
    """Fetch a user record by normalized lowercase email."""
    norm_email = email.strip().lower()
    resp = _table("users").get_item(Key={"email": norm_email})
    item = resp.get("Item")
    return from_ddb(item) if item else None


def create_user(full_name: str, email: str, password_hash: str) -> dict:
    """Create a user in DynamoDB if email is not already registered."""
    norm_email = email.strip().lower()
    user_item = {
        "email": norm_email,
        "id": f"usr_{secrets.token_hex(8)}",
        "full_name": full_name.strip(),
        "password_hash": password_hash,
        "created_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S"),
    }
    try:
        _table("users").put_item(
            Item=to_ddb(user_item),
            ConditionExpression="attribute_not_exists(email)",
        )
    except ClientError as err:
        if err.response.get("Error", {}).get("Code") == "ConditionalCheckFailedException":
            raise DuplicateUserError("An account with this email already exists.") from err
        raise
    return user_item


# ---------------------------------------------------------------------------
# Seat Locking & Booking Transactions
# ---------------------------------------------------------------------------


def get_booked_seat_codes(showtime_id: int) -> set[str]:
    """Return strongly consistent set of booked seat keys for a showtime."""
    tbl = _table("booked_seats")
    items = _query_all(
        tbl,
        KeyConditionExpression=Key("showtime_id").eq(int(showtime_id)),
        ConsistentRead=True,
    )
    return {item["seat_code"] for item in items}


def create_booking_with_seats(
    *,
    user_id: str | None,
    customer_name: str,
    customer_email: str,
    showtime_id: int,
    seat_codes: list[str],
    subtotal: float,
    convenience_fee: float,
    total_amount: float,
    payment_method: str,
) -> dict:
    """
    Atomically write a booking record and lock all requested seats in a single
    DynamoDB TransactWriteItems call to prevent double-booking.
    """
    client = get_dynamodb_client()
    names = get_table_names()
    created_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")

    # Retry only if the randomly generated booking_code collides
    for _ in range(3):
        booking_code = f"TICK-{secrets.randbelow(900000) + 100000}"
        booking_item = {
            "booking_code": booking_code,
            "customer_name": customer_name,
            "customer_email": customer_email,
            "showtime_id": int(showtime_id),
            "seats_csv": ",".join(seat_codes),
            "seat_count": len(seat_codes),
            "subtotal": round(subtotal, 2),
            "convenience_fee": round(convenience_fee, 2),
            "total_amount": round(total_amount, 2),
            "payment_method": payment_method,
            "payment_status": "CONFIRMED",
            "created_at": created_at,
        }
        if user_id is not None:
            booking_item["user_id"] = str(user_id)

        transact_items = [
            {
                "Put": {
                    "TableName": names["bookings"],
                    "Item": _serialize_item(booking_item),
                    "ConditionExpression": "attribute_not_exists(booking_code)",
                }
            }
        ]
        for code in seat_codes:
            seat_item = {
                "showtime_id": int(showtime_id),
                "seat_code": code,
                "booking_code": booking_code,
            }
            transact_items.append(
                {
                    "Put": {
                        "TableName": names["booked_seats"],
                        "Item": _serialize_item(seat_item),
                        "ConditionExpression": "attribute_not_exists(seat_code)",
                    }
                }
            )

        try:
            client.transact_write_items(TransactItems=transact_items)
            return booking_item
        except ClientError as err:
            if err.response.get("Error", {}).get("Code") != "TransactionCanceledException":
                raise
            reasons = err.response.get("CancellationReasons", [])
            # Index 0 is bookings; indices 1..N are booked_seats
            seat_conflicts = [
                r for r in reasons[1:] if r.get("Code") == "ConditionalCheckFailed"
            ]
            if seat_conflicts:
                raise SeatAlreadyBookedError(
                    "One or more selected seats were just booked by another viewer."
                ) from err
            if reasons and reasons[0].get("Code") == "ConditionalCheckFailed":
                continue
            raise

    raise RuntimeError("Could not generate a unique booking code.")


def get_booking_details(booking_code: str) -> dict | None:
    """Return a confirmed booking enriched with showtime, movie, and theatre fields."""
    resp = _table("bookings").get_item(Key={"booking_code": booking_code})
    raw = resp.get("Item")
    if not raw:
        return None
    booking = from_ddb(raw)
    st = get_enriched_showtime(int(booking["showtime_id"])) or {}
    return {
        **booking,
        "show_date": st.get("show_date", ""),
        "show_time": st.get("show_time", ""),
        "base_price": st.get("base_price", 100.0),
        "movie_title": st.get("movie_title", ""),
        "movie_format": st.get("movie_format", ""),
        "duration_mins": st.get("duration_mins", 0),
        "rating": st.get("rating", ""),
        "poster_url": st.get("poster_url", ""),
        "accent_color": st.get("accent_color", "#a3e635"),
        "theatre_name": st.get("theatre_name", ""),
        "screen_name": st.get("screen_name", ""),
        "location": st.get("location", ""),
        "audio_system": st.get("audio_system", ""),
    }


def list_user_bookings(user_id: str) -> list[dict]:
    """Return booking history for a signed-in user sorted newest first."""
    ddb = get_dynamodb_resource()
    bookings = _query_all(
        _table("bookings", ddb),
        IndexName="user_id-created_at-index",
        KeyConditionExpression=Key("user_id").eq(str(user_id)),
        ScanIndexForward=False,
    )
    if not bookings:
        return []

    showtimes = {int(s["id"]): s for s in list_showtimes(ddb=ddb)}
    movies = {int(m["id"]): m for m in list_movies()}
    theatres = {int(t["id"]): t for t in list_theatres(ddb=ddb)}

    enriched = []
    for b in bookings:
        st = showtimes.get(int(b["showtime_id"]), {})
        mv = movies.get(int(st.get("movie_id", 0)), {})
        th = theatres.get(int(st.get("theatre_id", 0)), {})
        enriched.append(
            {
                **b,
                "show_date": st.get("show_date", ""),
                "show_time": st.get("show_time", ""),
                "movie_title": mv.get("title", ""),
                "movie_format": mv.get("format", ""),
                "theatre_name": th.get("name", ""),
            }
        )
    return enriched


# ---------------------------------------------------------------------------
# Curved 468-Seat Layout Helpers (Preserved Identically)
# ---------------------------------------------------------------------------


def seat_tier_and_price(row_index: int):
    """
    Determine seat class and fixed INR ticket price for 26-row curved auditorium:
    - Rows A-E (0..4, Second Class A-B front + lower): Rs. 100
    - Rows F-S (5..18, First Class F-S): Rs. 150
    - Rows T-Z (19..25, Balcony T-Z): Rs. 200
    """
    if row_index <= 4:
        return "Second Class", 100.0
    if row_index <= 18:
        return "First Class", 150.0
    return "Balcony", 200.0


def make_seat_key(row_label: str, row_index: int, seat_num: int) -> str:
    """Return canonical PDF seat key: Row(rowIndex,seatNumber), e.g., A(0,1)."""
    return f"{row_label}({row_index},{seat_num})"


def make_mesh_name(row_label: str, seat_num: int) -> str:
    """Return Blender/GLB mesh name: Seat_A01 .. Seat_Z18."""
    return f"Seat_{row_label}{seat_num:02d}"


def make_node_name(row_label: str, seat_num: int) -> str:
    """Return Blender/GLB POV empty node name: Node_A01 .. Node_Z18."""
    return f"Node_{row_label}{seat_num:02d}"


def build_seat_layout(base_price: float, booked_codes: set[str]):
    """
    Generate the exact 26-row (A-Z) x 18-seat (1-18) curved auditorium layout (468 seats).
    Blocks: Left (1-3), Middle (4-15), Right (16-18), with aisle gaps after seat 3 and 15.
    """
    layout = []
    for r_idx, row_label in enumerate(ROWS):
        tier, price = seat_tier_and_price(r_idx)
        seats = []
        for col in range(1, SEATS_PER_ROW + 1):
            key = make_seat_key(row_label, r_idx, col)
            mesh_name = make_mesh_name(row_label, col)
            node_name = make_node_name(row_label, col)
            block = "L" if col <= 3 else ("M" if col <= 15 else "R")
            seats.append(
                {
                    "code": key,
                    "short_code": f"{row_label}{col:02d}",
                    "mesh_name": mesh_name,
                    "node_name": node_name,
                    "row": row_label,
                    "row_index": r_idx,
                    "col": col,
                    "block": block,
                    "tier": tier,
                    "price": price,
                    "is_booked": key in booked_codes,
                }
            )
        layout.append(
            {
                "row": row_label,
                "row_index": r_idx,
                "tier": tier,
                "price": price,
                "seats": seats,
            }
        )
    return layout


def build_seat_lookup(base_price: float) -> dict[str, dict]:
    """Return dict mapping seat key 'A(0,1)' -> seat metadata for fast price lookup."""
    lookup = {}
    for r_idx, row_label in enumerate(ROWS):
        tier, price = seat_tier_and_price(r_idx)
        for col in range(1, SEATS_PER_ROW + 1):
            key = make_seat_key(row_label, r_idx, col)
            lookup[key] = {
                "code": key,
                "short_code": f"{row_label}{col:02d}",
                "mesh_name": make_mesh_name(row_label, col),
                "node_name": make_node_name(row_label, col),
                "row": row_label,
                "row_index": r_idx,
                "col": col,
                "tier": tier,
                "price": price,
            }
    return lookup
