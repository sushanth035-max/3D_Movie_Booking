"""
Standalone DynamoDB provisioning and seed script for TICK.

Run this separately from app startup (e.g., once during environment setup):
  python setup_dynamodb.py              # Create tables + seed movie/theatre/showtime catalog
  python setup_dynamodb.py --seed-dev   # Also seed demo account & sample bookings (non-production only)
"""

import argparse
import os
import sys

from botocore.exceptions import ClientError
from werkzeug.security import generate_password_hash

from database import (
    get_aws_region,
    get_dynamodb_client,
    get_dynamodb_endpoint_url,
    get_dynamodb_resource,
    get_table_names,
    to_ddb,
)

MOVIES_SEED = [
    {
        "id": 1,
        "title": "Dune: Part Three",
        "tagline": "Based on Frank Herbert's Dune Messiah.",
        "genre": "Sci-Fi / Epic",
        "format": "4K 3D Laser",
        "duration_mins": 166,
        "rating": "UA",
        "score": 9.1,
        "language": "English / Telugu",
        "release_year": 2026,
        "director": "Denis Villeneuve",
        "cast_names": "Timothée Chalamet, Zendaya, Florence Pugh, Robert Pattinson, Anya Taylor-Joy",
        "poster_url": "/static/images/posters/dune.avif",
        "backdrop_url": "/static/images/posters/bg_dune.jpg",
        "accent_color": "#f59e0b",
        "description": (
            "Nearly two decades after seizing the Imperium, Emperor Paul Atreides is haunted by "
            "the devastating holy war fought in his name and estranged from Chani, who leads a "
            "desert insurgency on Arrakis. Within the royal court, a deadly conspiracy orchestrated "
            "by the Bene Gesserit, Bene Tleilax, and shapeshifter Scytale closes in—forcing Paul "
            "to confront the moral cost of absolute power."
        ),
        "is_featured": 1,
    },
    {
        "id": 2,
        "title": "Aakasamlo Oka Tara",
        "tagline": "Every star begins with a quiet dream.",
        "genre": "Drama / Inspirational",
        "format": "4K Dolby",
        "duration_mins": 142,
        "rating": "U",
        "score": 8.8,
        "language": "Telugu",
        "release_year": 2026,
        "director": "Pavan Sadineni",
        "cast_names": "Dulquer Salmaan, Satvika Veeravalli, Shruti Haasan, Ruhani Sharma",
        "poster_url": "/static/images/posters/aakasamlo_oka_tara.avif",
        "backdrop_url": "/static/images/posters/bg_aakasamlo_oka_tara.jpg",
        "accent_color": "#38bdf8",
        "description": (
            "Kalpana, a determined young girl from a remote village, harbors an extraordinary dream "
            "of becoming an astronaut against overwhelming societal odds. Backed by Krishna, a "
            "grounded middle-class mechanic who believes in her ambition, she pushes past forced "
            "circumstances and relentless doubts to reach the skies."
        ),
        "is_featured": 1,
    },
    {
        "id": 3,
        "title": "Vrushakarma",
        "tagline": "When ancient myth awakens, destiny strikes.",
        "genre": "Mythic Thriller / Adventure",
        "format": "4K Atmos",
        "duration_mins": 154,
        "rating": "UA",
        "score": 8.9,
        "language": "Telugu",
        "release_year": 2026,
        "director": "Karthik Varma Dandu",
        "cast_names": "Naga Chaitanya, Meenakshii Chaudhary, Jayaram, Sparsh Shrivastava, Kiara Khanna",
        "poster_url": "/static/images/posters/vrushakarma.avif",
        "backdrop_url": "/static/images/posters/bg_vrushakarma.jpg",
        "accent_color": "#ef4444",
        "description": (
            "Blending archaeology, mythology, and supernatural terror, the story brings together "
            "treasure hunter Arjun, obsessed archaeologist Prof. Ranganath, history student Daksha, "
            "and young Eesha. Racing against time, they must decode 5,000-year-old cave carvings "
            "tied to a forgotten royal lineage and stop an ancient destructive force from unleashing "
            "an apocalypse."
        ),
        "is_featured": 1,
    },
    {
        "id": 4,
        "title": "Avengers: Doomsday",
        "tagline": "All realities collide against Doctor Doom.",
        "genre": "Action / Sci-Fi",
        "format": "4K 3D",
        "duration_mins": 158,
        "rating": "UA",
        "score": 9.2,
        "language": "English / Telugu",
        "release_year": 2026,
        "director": "Anthony & Joe Russo",
        "cast_names": (
            "Robert Downey Jr., Chris Evans, Chris Hemsworth, Pedro Pascal, "
            "Vanessa Kirby, Patrick Stewart, Ian McKellen"
        ),
        "poster_url": "/static/images/posters/doomsday.avif",
        "backdrop_url": "/static/images/posters/bg_doomsday.jpg",
        "accent_color": "#10b981",
        "description": (
            "As the multiverse fractures and collapses, heroes across separate realities—the "
            "Avengers, Wakandans, New Avengers, Fantastic Four, and the X-Men—are forced onto a "
            "collision course. At the center of the crisis stands Victor von Doom, wielding "
            "unmatched intellect, advanced science, and dark sorcery in a cataclysmic struggle for "
            "the survival of every universe."
        ),
        "is_featured": 1,
    },
    {
        "id": 5,
        "title": "Alias Rukmini",
        "tagline": "One secret pen name, endless marital chaos.",
        "genre": "Romantic Comedy / Drama",
        "format": "2K Digital",
        "duration_mins": 136,
        "rating": "U",
        "score": 8.5,
        "language": "Telugu",
        "release_year": 2026,
        "director": "Murali Kanth Devasoth",
        "cast_names": "Nithiin, Aafiya Sayed, Sai Kumar, Harsha Vardhan",
        "poster_url": "/static/images/posters/alias_rukmini.webp",
        "backdrop_url": "/static/images/posters/bg_alias_rukmini.jpg",
        "accent_color": "#e11d48",
        "description": (
            "Krishna, a quiet court stenographer, secretly writes bold, provocative fiction under "
            "the pen name of his wife Rukmini—a strict and commanding schoolteacher. Comedy, "
            "conflict, and heartfelt drama erupt after their marriage when Rukmini discovers the "
            "books published under her name, forcing them both to confront secrets, social judgment, "
            "and identity."
        ),
        "is_featured": 1,
    },
    {
        "id": 6,
        "title": "Idupu Kayitam",
        "tagline": "Love, family tension, and a village marriage on the edge.",
        "genre": "Romantic Family / Comedy-Drama",
        "format": "2K Digital",
        "duration_mins": 132,
        "rating": "U",
        "score": 8.6,
        "language": "Telugu",
        "release_year": 2026,
        "director": "Vamsi Reddy Dondapati",
        "cast_names": "Priyadarshi Pulikonda, Naga Durga Gutha, Abhinav Gomatam, Mounika Reddy",
        "poster_url": "/static/images/posters/idupu_kayitam.webp",
        "backdrop_url": "/static/images/posters/bg_idupu_kayitam.jpg",
        "accent_color": "#0ea5e9",
        "description": (
            "Set in a Telangana village, AC service engineer Srinivas falls in love with and "
            "marries Srilatha after initially visiting for another alliance. Though their early "
            "married life blossoms, interference from extended family and financial strain over a "
            "coal-mine job deal drive them toward a traditional separation paper known as an "
            "\"Idupu Kayitham,\" testing whether love can heal the rift."
        ),
        "is_featured": 1,
    },
    {
        "id": 7,
        "title": "Aaruguru Pativrathalu",
        "tagline": "Six childhood friends, five untold realities of marriage.",
        "genre": "Family / Social Drama",
        "format": "Digital 2K",
        "duration_mins": 145,
        "rating": "UA",
        "score": 8.4,
        "language": "Telugu",
        "release_year": 2004,
        "director": "E. V. V. Satyanarayana",
        "cast_names": "Chalapati Rao, L. B. Sriram, Krishna Bhagavaan, Neetha, Shanti Rao, Vidya",
        "poster_url": "/static/images/posters/aaruguru_pativrathalu.webp",
        "backdrop_url": "/static/images/posters/bg_aaruguru_pativrathalu.jpg",
        "accent_color": "#a855f7",
        "description": (
            "Six childhood classmates from Korukonda reunite six years later when the final "
            "unmarried friend prepares for her wedding. Seeking honest advice before tying the "
            "knot, she listens as her five married friends share flashbacks revealing the hidden "
            "domestic realities, compromises, societal pressures, and quiet resilience behind "
            "closed doors."
        ),
        "is_featured": 1,
    },
    {
        "id": 8,
        "title": "Train",
        "tagline": "A runaway express, a deadly conspiracy, one former officer.",
        "genre": "Action / Crime Thriller",
        "format": "4K Atmos",
        "duration_mins": 147,
        "rating": "UA",
        "score": 8.7,
        "language": "Tamil / Telugu",
        "release_year": 2026,
        "director": "Mysskin",
        "cast_names": "Vijay Sethupathi, Shruti Haasan, Nassar, Narain, K. S. Ravikumar, Sampath Raj",
        "poster_url": "/static/images/posters/train.avif",
        "backdrop_url": "/static/images/posters/bg_train.jpg",
        "accent_color": "#ef4444",
        "description": (
            "Former CBCID officer Chandrababu boards the Blue Mountain Express carrying a sapling "
            "for his late wife's grave, only for a string of mysterious onboard murders and an "
            "armed hijack to turn the journey into a runaway survival crisis. Compelled by law "
            "enforcement officials aboard, he must outwit ruthless criminals and uncover the killer "
            "before the express reaches its destination."
        ),
        "is_featured": 1,
    },
]

THEATRES_SEED = [
    {
        "id": 1,
        "name": "Raja Cinemas",
        "location": "Main Road, Cinema Center",
        "screen_name": "Screen 1 - 4K Laser 3D",
        "format": "4K 3D Laser",
        "total_rows": 26,
        "seats_per_row": 18,
        "audio_system": "Dolby Atmos",
        "description": "468-seat curved auditorium (A-Z x 18) featuring Second Class (A-F Rs.100), First Class (G-S Rs.150), and Balcony (T-Z Rs.200).",
    },
    {
        "id": 2,
        "name": "PY Cinema",
        "location": "Station Road",
        "screen_name": "Screen 1 - 4K Dolby",
        "format": "4K Dolby",
        "total_rows": 26,
        "seats_per_row": 18,
        "audio_system": "Dolby 7.1 Surround",
        "description": "468-seat curved theatre offering Second Class (Rs.100), First Class (Rs.150), and elevated Balcony seating (Rs.200).",
    },
    {
        "id": 3,
        "name": "Apasara Cinemas",
        "location": "Clock Tower Circle",
        "screen_name": "Screen 1 - 4K Atmos",
        "format": "4K Atmos",
        "total_rows": 26,
        "seats_per_row": 18,
        "audio_system": "Dolby Atmos 64-Ch",
        "description": "468-seat curved cinema hall with crisp 4K projection and stadium seating across Second Class, First Class, and Balcony.",
    },
    {
        "id": 4,
        "name": "Ravi 4K",
        "location": "MG Road Plaza",
        "screen_name": "Screen 1 - Ravi 4K 3D",
        "format": "4K 3D",
        "total_rows": 26,
        "seats_per_row": 18,
        "audio_system": "DTS:X Immersive",
        "description": "468-seat 4K laser auditorium calibrated for 3D depth with Second Class (Rs.100), First Class (Rs.150), and Balcony (Rs.200).",
    },
    {
        "id": 5,
        "name": "Sri Sai 4K",
        "location": "Temple Street",
        "screen_name": "Screen 1 - Sri Sai 4K",
        "format": "2K Digital",
        "total_rows": 26,
        "seats_per_row": 18,
        "audio_system": "Dolby Digital",
        "description": "Family-friendly 468-seat curved theatre with comfortable First Class (G-S) and spacious Balcony (T-Z) tiers.",
    },
    {
        "id": 6,
        "name": "SR Cinemas",
        "location": "Gandhi Nagar",
        "screen_name": "Screen 1 - SR Curved Hall",
        "format": "2K Digital",
        "total_rows": 26,
        "seats_per_row": 18,
        "audio_system": "Dolby 7.1",
        "description": "468-seat single-screen curved hall featuring clear sightlines from every row A through Z.",
    },
    {
        "id": 7,
        "name": "Ramesh 4K",
        "location": "Bypass Road Complex",
        "screen_name": "Screen 1 - Ramesh 4K",
        "format": "Digital 2K",
        "total_rows": 26,
        "seats_per_row": 18,
        "audio_system": "QSC Spatial Audio",
        "description": "Classic 468-seat curved auditorium offering Second Class (Rs.100), First Class (Rs.150), and Balcony (Rs.200).",
    },
    {
        "id": 8,
        "name": "Nsr Theater",
        "location": "Main Circle",
        "screen_name": "Screen 1 - 4K Atmos",
        "format": "4K Atmos",
        "total_rows": 26,
        "seats_per_row": 18,
        "audio_system": "Dolby Atmos",
        "description": "468-seat curved auditorium (A-Z x 18) featuring Second Class (Rs.100), First Class (Rs.150), and Balcony (Rs.200).",
    },
]

SHOW_SLOTS = ["09:00 AM", "12:00 PM", "03:00 PM", "06:00 PM", "09:00 PM", "11:30 PM"]


def build_showtimes_seed() -> list[dict]:
    """Generate the 48 showtime items (8 films x 1 dedicated theatre x 6 shows)."""
    rows = []
    st_id = 1
    for film_idx in range(1, 9):
        for slot in SHOW_SLOTS:
            rows.append(
                {
                    "id": st_id,
                    "movie_id": film_idx,
                    "theatre_id": film_idx,
                    "show_date": "2026-12-14",
                    "show_time": slot,
                    "base_price": 100.0,
                }
            )
            st_id += 1
    return rows


def table_definitions(names: dict[str, str]) -> list[dict]:
    """Return CreateTable parameter definitions for all 6 DynamoDB tables."""
    return [
        {
            "TableName": names["users"],
            "AttributeDefinitions": [{"AttributeName": "email", "AttributeType": "S"}],
            "KeySchema": [{"AttributeName": "email", "KeyType": "HASH"}],
            "BillingMode": "PAY_PER_REQUEST",
        },
        {
            "TableName": names["movies"],
            "AttributeDefinitions": [{"AttributeName": "id", "AttributeType": "N"}],
            "KeySchema": [{"AttributeName": "id", "KeyType": "HASH"}],
            "BillingMode": "PAY_PER_REQUEST",
        },
        {
            "TableName": names["theatres"],
            "AttributeDefinitions": [{"AttributeName": "id", "AttributeType": "N"}],
            "KeySchema": [{"AttributeName": "id", "KeyType": "HASH"}],
            "BillingMode": "PAY_PER_REQUEST",
        },
        {
            "TableName": names["showtimes"],
            "AttributeDefinitions": [
                {"AttributeName": "id", "AttributeType": "N"},
                {"AttributeName": "movie_id", "AttributeType": "N"},
                {"AttributeName": "theatre_id", "AttributeType": "N"},
            ],
            "KeySchema": [{"AttributeName": "id", "KeyType": "HASH"}],
            "GlobalSecondaryIndexes": [
                {
                    "IndexName": "movie_id-index",
                    "KeySchema": [
                        {"AttributeName": "movie_id", "KeyType": "HASH"},
                        {"AttributeName": "id", "KeyType": "RANGE"},
                    ],
                    "Projection": {"ProjectionType": "ALL"},
                },
                {
                    "IndexName": "theatre_id-index",
                    "KeySchema": [
                        {"AttributeName": "theatre_id", "KeyType": "HASH"},
                        {"AttributeName": "id", "KeyType": "RANGE"},
                    ],
                    "Projection": {"ProjectionType": "ALL"},
                },
            ],
            "BillingMode": "PAY_PER_REQUEST",
        },
        {
            "TableName": names["bookings"],
            "AttributeDefinitions": [
                {"AttributeName": "booking_code", "AttributeType": "S"},
                {"AttributeName": "user_id", "AttributeType": "S"},
                {"AttributeName": "created_at", "AttributeType": "S"},
            ],
            "KeySchema": [{"AttributeName": "booking_code", "KeyType": "HASH"}],
            "GlobalSecondaryIndexes": [
                {
                    "IndexName": "user_id-created_at-index",
                    "KeySchema": [
                        {"AttributeName": "user_id", "KeyType": "HASH"},
                        {"AttributeName": "created_at", "KeyType": "RANGE"},
                    ],
                    "Projection": {"ProjectionType": "ALL"},
                }
            ],
            "BillingMode": "PAY_PER_REQUEST",
        },
        {
            "TableName": names["booked_seats"],
            "AttributeDefinitions": [
                {"AttributeName": "showtime_id", "AttributeType": "N"},
                {"AttributeName": "seat_code", "AttributeType": "S"},
            ],
            "KeySchema": [
                {"AttributeName": "showtime_id", "KeyType": "HASH"},
                {"AttributeName": "seat_code", "KeyType": "RANGE"},
            ],
            "BillingMode": "PAY_PER_REQUEST",
        },
    ]


def ensure_tables(client=None) -> list[str]:
    """Create any missing DynamoDB tables and wait until all are ACTIVE."""
    client = client or get_dynamodb_client()
    names = get_table_names()
    created = []
    for spec in table_definitions(names):
        tname = spec["TableName"]
        try:
            client.describe_table(TableName=tname)
            print(f"[OK] Table exists: {tname}")
        except ClientError as err:
            if err.response.get("Error", {}).get("Code") != "ResourceNotFoundException":
                raise
            client.create_table(**spec)
            created.append(tname)
            print(f"[CREATE] Creating table: {tname}")

    waiter = client.get_waiter("table_exists")
    for spec in table_definitions(names):
        waiter.wait(TableName=spec["TableName"])
    return created


def seed_catalog(resource=None) -> None:
    """Idempotently seed movies, theatres, and showtimes."""
    ddb = resource or get_dynamodb_resource()
    names = get_table_names()

    movies_tbl = ddb.Table(names["movies"])
    for m in MOVIES_SEED:
        movies_tbl.put_item(Item=to_ddb(m))

    theatres_tbl = ddb.Table(names["theatres"])
    for t in THEATRES_SEED:
        theatres_tbl.put_item(Item=to_ddb(t))

    showtimes_tbl = ddb.Table(names["showtimes"])
    for s in build_showtimes_seed():
        showtimes_tbl.put_item(Item=to_ddb(s))

    print(
        f"[SEED] Catalog seeded: {len(MOVIES_SEED)} movies, "
        f"{len(THEATRES_SEED)} theatres, {len(build_showtimes_seed())} showtimes."
    )


def is_production_env() -> bool:
    """Return True if any standard environment flag indicates production."""
    for key in ("APP_ENV", "FLASK_ENV", "ENV"):
        if os.environ.get(key, "").strip().lower() in {"prod", "production"}:
            return True
    return False


def seed_dev_only_data(resource=None) -> None:
    """Seed demo account and sample bookings ONLY outside production."""
    if is_production_env():
        raise RuntimeError("Refusing to seed demo account in production environment.")

    demo_password = os.environ.get("TICK_DEMO_PASSWORD", "").strip()
    if not demo_password:
        raise RuntimeError("Set TICK_DEMO_PASSWORD before running --seed-dev.")

    ddb = resource or get_dynamodb_resource()
    names = get_table_names()

    users_tbl = ddb.Table(names["users"])
    try:
        users_tbl.put_item(
            Item=to_ddb(
                {
                    "email": "demo@cineverse.com",
                    "id": "usr_demo_dev",
                    "full_name": "Demo Viewer",
                    "password_hash": generate_password_hash(demo_password),
                    "created_at": "2026-12-14 00:00:00",
                }
            ),
            ConditionExpression="attribute_not_exists(email)",
        )
        print("[SEED-DEV] Seeded development demo user: demo@cineverse.com")
    except ClientError as err:
        if err.response.get("Error", {}).get("Code") != "ConditionalCheckFailedException":
            raise

    bookings_tbl = ddb.Table(names["bookings"])
    booked_seats_tbl = ddb.Table(names["booked_seats"])

    sample_bookings = [
        {
            "booking_code": "TICK-804219",
            "customer_name": "Karthik Rao",
            "customer_email": "karthik@example.com",
            "showtime_id": 1,
            "seats_csv": "M(12,8),M(12,9),M(12,10),N(13,9)",
            "seat_count": 4,
            "subtotal": 600.0,
            "convenience_fee": 0.0,
            "total_amount": 600.0,
            "payment_method": "UPI",
            "payment_status": "CONFIRMED",
            "created_at": "2026-12-14 08:00:00",
        },
        {
            "booking_code": "TICK-519304",
            "customer_name": "Divya Sharma",
            "customer_email": "divya@example.com",
            "showtime_id": 1,
            "seats_csv": "T(19,8),T(19,9),U(20,9),U(20,10)",
            "seat_count": 4,
            "subtotal": 800.0,
            "convenience_fee": 0.0,
            "total_amount": 800.0,
            "payment_method": "Card",
            "payment_status": "CONFIRMED",
            "created_at": "2026-12-14 08:05:00",
        },
    ]
    for b in sample_bookings:
        try:
            bookings_tbl.put_item(
                Item=to_ddb(b),
                ConditionExpression="attribute_not_exists(booking_code)",
            )
        except ClientError as err:
            if err.response.get("Error", {}).get("Code") != "ConditionalCheckFailedException":
                raise

    sample_seats = [
        (1, "M(12,8)", "TICK-804219"),
        (1, "M(12,9)", "TICK-804219"),
        (1, "M(12,10)", "TICK-804219"),
        (1, "N(13,9)", "TICK-804219"),
        (1, "T(19,8)", "TICK-519304"),
        (1, "T(19,9)", "TICK-519304"),
        (1, "U(20,9)", "TICK-519304"),
        (1, "U(20,10)", "TICK-519304"),
    ]
    for st_id, seat_code, b_code in sample_seats:
        try:
            booked_seats_tbl.put_item(
                Item=to_ddb(
                    {
                        "showtime_id": st_id,
                        "seat_code": seat_code,
                        "booking_code": b_code,
                    }
                ),
                ConditionExpression="attribute_not_exists(seat_code)",
            )
        except ClientError as err:
            if err.response.get("Error", {}).get("Code") != "ConditionalCheckFailedException":
                raise
    print("[SEED-DEV] Seeded 2 sample dev bookings and 8 booked seats.")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Create and seed TICK DynamoDB tables.")
    parser.add_argument(
        "--seed-dev",
        action="store_true",
        help="Also seed the demo account and sample bookings (blocked in production).",
    )
    args = parser.parse_args(argv)

    print(
        f"Target region={get_aws_region()}, "
        f"endpoint={get_dynamodb_endpoint_url() or 'AWS default'}, "
        f"prefix={os.environ.get('DYNAMODB_TABLE_PREFIX', 'tick_')}"
    )
    ensure_tables()
    seed_catalog()
    if args.seed_dev:
        seed_dev_only_data()
    return 0


if __name__ == "__main__":
    sys.exit(main())
