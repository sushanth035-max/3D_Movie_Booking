import sqlite3
import string
from pathlib import Path
from werkzeug.security import generate_password_hash

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "database" / "moviebooking.db"
SCHEMA_PATH = BASE_DIR / "database" / "moviebooking.sql"

ROWS = list(string.ascii_uppercase)  # A (0) through Z (25) -> 26 rows
SEATS_PER_ROW = 18  # 1..18 -> 468 seats total


def get_db_connection():
    """Return a SQLite connection configured with row factory and foreign keys."""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db():
    """Initialize database schema and seed initial data if tables are empty."""
    conn = get_db_connection()
    try:
        with open(SCHEMA_PATH, "r", encoding="utf-8") as f:
            sql_script = f.read()
        conn.executescript(sql_script)

        # Ensure backdrop_url column exists and points to distinct wide 16:9 film stills
        cols = {r["name"] for r in conn.execute("PRAGMA table_info(movies)").fetchall()}
        if "backdrop_url" not in cols:
            conn.execute("ALTER TABLE movies ADD COLUMN backdrop_url TEXT NOT NULL DEFAULT ''")

        backdrops = {
            1: "/static/images/posters/bg_dune.jpg",
            2: "/static/images/posters/bg_aakasamlo_oka_tara.jpg",
            3: "/static/images/posters/bg_vrushakarma.jpg",
            4: "/static/images/posters/bg_doomsday.jpg",
            5: "/static/images/posters/bg_alias_rukmini.jpg",
            6: "/static/images/posters/bg_idupu_kayitam.jpg",
            7: "/static/images/posters/bg_aaruguru_pativrathalu.jpg",
            8: "/static/images/posters/bg_train.jpg",
        }
        for mid, burl in backdrops.items():
            conn.execute("UPDATE movies SET backdrop_url = ? WHERE id = ?", (burl, mid))

        # Ensure a demo account exists for quick login testing
        existing_demo = conn.execute(
            "SELECT id FROM users WHERE email = ?", ("demo@cineverse.com",)
        ).fetchone()
        if not existing_demo:
            conn.execute(
                "INSERT INTO users (full_name, email, password_hash) VALUES (?, ?, ?)",
                ("Demo Viewer", "demo@cineverse.com", generate_password_hash("demo1234")),
            )
        conn.commit()
    finally:
        conn.close()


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
