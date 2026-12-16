import os
from pathlib import Path
import re
import secrets
from datetime import datetime
from flask import (
    Flask,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    send_from_directory,
    session,
    url_for,
)
from werkzeug.middleware.proxy_fix import ProxyFix
from werkzeug.security import check_password_hash, generate_password_hash

from database import (
    DuplicateUserError,
    SeatAlreadyBookedError,
    build_seat_layout,
    build_seat_lookup,
    count_showtimes,
    create_booking_with_seats,
    create_user,
    get_booked_seat_codes,
    get_booking_details,
    get_enriched_showtime,
    get_showtime,
    get_user_by_email,
    list_movies,
    list_showtimes,
    list_theatres,
    list_user_bookings,
)
from notifications import send_booking_confirmation_email

BASE_DIR = Path(__file__).resolve().parent


def _resolve_secret_key() -> str:
    """Return FLASK_SECRET_KEY; require it in production and use an ephemeral key in dev."""
    secret = os.environ.get("FLASK_SECRET_KEY", "").strip()
    if secret:
        return secret
    env_mode = (
        os.environ.get("APP_ENV")
        or os.environ.get("FLASK_ENV")
        or os.environ.get("ENV")
        or ""
    ).strip().lower()
    if env_mode in {"prod", "production"}:
        raise RuntimeError("FLASK_SECRET_KEY environment variable must be set in production.")
    return secrets.token_hex(32)


app = Flask(__name__)
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_prefix=1)
app.secret_key = _resolve_secret_key()

CONVENIENCE_FEE_PER_SEAT = 0.00
MAX_SEATS_PER_BOOKING = 8


def get_current_user():
    """Return current logged-in user dict from session, or None."""
    if not session.get("user_id"):
        return None
    return {
        "id": session["user_id"],
        "full_name": session.get("user_name", "Guest"),
        "email": session.get("user_email", ""),
    }


@app.context_processor
def inject_globals():
    """Expose current user and current year to all Jinja templates."""
    return {
        "current_user": get_current_user(),
        "current_year": datetime.now().year,
    }


@app.route("/models/<path:filename>")
def serve_model(filename):
    """Serve 3D GLB/glTF models from the models/ directory."""
    models_dir = BASE_DIR / "models"
    mimetype = "model/gltf-binary" if filename.lower().endswith(".glb") else None
    return send_from_directory(models_dir, filename, mimetype=mimetype)


@app.route("/health")
def health():
    """Lightweight health check endpoint for EC2 load balancer / Nginx."""
    return jsonify({"status": "ok", "service": "tick-booking"}), 200


@app.route("/")
def index():
    """Landing page showcasing featured movies, 3D theatre preview, and show counts."""
    all_movies = list_movies(include_theatre_name=True)
    featured_movies = [m for m in all_movies if int(m.get("is_featured", 0)) == 1]
    theatres = list_theatres()
    total_shows = count_showtimes()

    movies_by_id = {int(m["id"]): m for m in all_movies}
    theatres_by_id = {int(t["id"]): t for t in theatres}
    raw_showtimes = list_showtimes()[:8]
    showtimes = []
    for st in raw_showtimes:
        mv = movies_by_id.get(int(st["movie_id"]), {})
        th = theatres_by_id.get(int(st["theatre_id"]), {})
        showtimes.append(
            {
                **st,
                "movie_title": mv.get("title", ""),
                "movie_format": mv.get("format", ""),
                "poster_url": mv.get("poster_url", ""),
                "backdrop_url": mv.get("backdrop_url", ""),
                "theatre_name": th.get("name", ""),
                "screen_name": th.get("screen_name", ""),
            }
        )

    return render_template(
        "index.html",
        featured_movies=featured_movies,
        all_movies=all_movies,
        theatres=theatres,
        showtimes=showtimes,
        total_shows=total_shows,
    )


@app.route("/login", methods=["GET", "POST"])
def login():
    """Sign in existing user."""
    if session.get("user_id"):
        return redirect(url_for("index"))

    next_url = request.args.get("next") or request.form.get("next") or ""

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if not email or not password:
            flash("Please enter both email and password.", "error")
            return render_template("login.html", next_url=next_url, email=email)

        user = get_user_by_email(email)
        if not user or not check_password_hash(user["password_hash"], password):
            flash("Invalid email or password. Please try again.", "error")
            return render_template("login.html", next_url=next_url, email=email)

        session["user_id"] = user["id"]
        session["user_name"] = user["full_name"]
        session["user_email"] = user["email"]
        flash(f"Welcome back, {user['full_name']}!", "success")

        if next_url and next_url.startswith("/"):
            return redirect(next_url)
        return redirect(url_for("movies"))

    return render_template("login.html", next_url=next_url)


@app.route("/register", methods=["GET", "POST"])
def register():
    """Create a new user account."""
    if session.get("user_id"):
        return redirect(url_for("index"))

    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        if not full_name or not email or not password:
            flash("All fields are required.", "error")
            return render_template(
                "register.html", full_name=full_name, email=email
            )

        if len(password) < 6:
            flash("Password must be at least 6 characters long.", "error")
            return render_template(
                "register.html", full_name=full_name, email=email
            )

        if password != confirm_password:
            flash("Passwords do not match.", "error")
            return render_template(
                "register.html", full_name=full_name, email=email
            )

        try:
            user = create_user(full_name, email, generate_password_hash(password))
        except DuplicateUserError:
            flash("An account with this email already exists.", "error")
            return render_template(
                "register.html", full_name=full_name, email=email
            )

        session["user_id"] = user["id"]
        session["user_name"] = user["full_name"]
        session["user_email"] = user["email"]
        flash("Account created! You are now signed in.", "success")
        return redirect(url_for("movies"))

    return render_template("register.html")


@app.route("/logout")
def logout():
    """Log out the current user."""
    session.pop("user_id", None)
    session.pop("user_name", None)
    session.pop("user_email", None)
    flash("You have been signed out.", "info")
    return redirect(url_for("index"))


@app.route("/movies")
@app.route("/movie/<int:movie_id>")
def movies(movie_id=None):
    """Display movie catalog, or a focused single-movie view with overview and timings."""
    selected_movie_id = movie_id or request.args.get("movie_id", type=int)
    selected_genre = request.args.get("genre", "").strip()
    selected_format = request.args.get("format", "").strip()
    search_query = request.args.get("q", "").strip().lower()

    all_movies = list_movies()
    theatres_by_id = {int(t["id"]): t for t in list_theatres()}
    showtimes_rows = list_showtimes(movie_id=selected_movie_id)

    showtimes_by_movie = {}
    for st in showtimes_rows:
        th = theatres_by_id.get(int(st["theatre_id"]), {})
        enriched_st = {
            **st,
            "theatre_name": th.get("name", ""),
            "screen_name": th.get("screen_name", ""),
            "location": th.get("location", ""),
        }
        showtimes_by_movie.setdefault(int(st["movie_id"]), []).append(enriched_st)

    genres = sorted({m["genre"].split("/")[0].strip() for m in all_movies})
    formats = sorted({m["format"] for m in all_movies})

    filtered_movies = []
    for m in all_movies:
        if selected_movie_id is not None:
            if int(m["id"]) != selected_movie_id:
                continue
        else:
            if selected_genre and selected_genre.lower() not in m["genre"].lower():
                continue
            if selected_format and selected_format.lower() != m["format"].lower():
                continue
            if search_query and (
                search_query not in m["title"].lower()
                and search_query not in m["genre"].lower()
                and search_query not in m["tagline"].lower()
            ):
                continue
        movie_dict = dict(m)
        movie_dict["showtimes"] = showtimes_by_movie.get(int(m["id"]), [])
        filtered_movies.append(movie_dict)

    is_single_movie = selected_movie_id is not None and len(filtered_movies) == 1

    return render_template(
        "movies.html",
        movies=filtered_movies,
        genres=genres,
        formats=formats,
        selected_genre=selected_genre,
        selected_format=selected_format,
        search_query=search_query,
        is_single_movie=is_single_movie,
    )


@app.route("/theatre")
@app.route("/theatre/<int:theatre_id>")
def theatre(theatre_id=None):
    """Interactive 3D auditorium explorer with seat-POV preview and showtime links."""
    theatres = list_theatres()
    if not theatres:
        flash("No theatres configured.", "error")
        return redirect(url_for("index"))

    active_theatre = None
    if theatre_id is not None:
        active_theatre = next(
            (t for t in theatres if int(t["id"]) == theatre_id), None
        )
    if active_theatre is None:
        active_theatre = theatres[0]

    movies_by_id = {int(m["id"]): m for m in list_movies()}
    raw_showtimes = list_showtimes(theatre_id=int(active_theatre["id"]))
    showtimes = []
    for st in raw_showtimes:
        mv = movies_by_id.get(int(st["movie_id"]), {})
        showtimes.append(
            {
                **st,
                "movie_title": mv.get("title", ""),
                "movie_format": mv.get("format", ""),
                "duration_mins": mv.get("duration_mins", 0),
                "poster_url": mv.get("poster_url", ""),
                "accent_color": mv.get("accent_color", "#a3e635"),
                "rating": mv.get("rating", ""),
            }
        )
    showtimes.sort(key=lambda s: (s.get("show_date", ""), s.get("show_time", "")))

    return render_template(
        "theatre.html",
        theatres=theatres,
        active_theatre=active_theatre,
        showtimes=showtimes,
    )


@app.route("/seats/<int:showtime_id>")
def seats(showtime_id):
    """Synchronized 2D + 3D seat selection page for a specific showtime (468 curved seats)."""
    showtime = get_enriched_showtime(showtime_id)
    if not showtime:
        flash("Selected showtime was not found.", "error")
        return redirect(url_for("movies"))

    booked_codes = get_booked_seat_codes(showtime_id)
    seat_layout = build_seat_layout(showtime["base_price"], booked_codes)

    return render_template(
        "seats.html",
        showtime=showtime,
        seat_layout=seat_layout,
        booked_codes=sorted(booked_codes),
        convenience_fee_per_seat=CONVENIENCE_FEE_PER_SEAT,
        max_seats=MAX_SEATS_PER_BOOKING,
    )


@app.route("/api/seats/<int:showtime_id>")
def api_seats(showtime_id):
    """JSON endpoint returning live booked seats for a showtime."""
    showtime = get_showtime(showtime_id)
    if not showtime:
        return jsonify({"error": "Showtime not found"}), 404

    booked = sorted(get_booked_seat_codes(showtime_id))
    return jsonify(
        {
            "showtime_id": showtime_id,
            "total_seats": 468,
            "booked_count": len(booked),
            "available_count": 468 - len(booked),
            "booked_seats": booked,
        }
    )


@app.route("/payment", methods=["GET", "POST"])
def payment():
    """Review selected seats and complete ticket payment."""
    if request.method == "POST":
        action = request.form.get("action", "review")

        if action == "confirm_payment":
            pending = session.get("pending_booking")
            if not pending:
                flash("Your seat selection session expired. Please pick seats again.", "error")
                return redirect(url_for("movies"))

            customer_name = request.form.get("customer_name", "").strip()
            customer_email = request.form.get("customer_email", "").strip().lower()
            payment_method = request.form.get("payment_method", "Card").strip() or "Card"
            payment_pin = request.form.get("payment_pin", "").strip()

            if not customer_name or not customer_email:
                flash("Please provide your name and email for ticket delivery.", "error")
                return redirect(url_for("payment"))

            if len(payment_pin) != 4 or not payment_pin.isdigit():
                flash("Please enter a valid 4-digit security PIN to confirm payment.", "error")
                return redirect(url_for("payment"))

            showtime_id = int(pending["showtime_id"])
            seat_codes = pending["seats"]

            showtime = get_enriched_showtime(showtime_id)
            if not showtime:
                flash("Showtime no longer exists.", "error")
                return redirect(url_for("movies"))

            seat_lookup = build_seat_lookup(showtime["base_price"])
            subtotal = round(sum(seat_lookup[c]["price"] for c in seat_codes), 2)
            convenience_fee = round(len(seat_codes) * CONVENIENCE_FEE_PER_SEAT, 2)
            total_amount = round(subtotal + convenience_fee, 2)

            try:
                booking = create_booking_with_seats(
                    user_id=session.get("user_id"),
                    customer_name=customer_name,
                    customer_email=customer_email,
                    showtime_id=showtime_id,
                    seat_codes=seat_codes,
                    subtotal=subtotal,
                    convenience_fee=convenience_fee,
                    total_amount=total_amount,
                    payment_method=payment_method,
                )
            except SeatAlreadyBookedError:
                flash(
                    "One or more of your selected seats were just booked by another viewer. Please choose different seats.",
                    "error",
                )
                session.pop("pending_booking", None)
                return redirect(url_for("seats", showtime_id=showtime_id))

            notify_result = send_booking_confirmation_email(booking, showtime=showtime)
            booking_code = booking["booking_code"]
            session.pop("pending_booking", None)
            session["last_booking_code"] = booking_code
            if notify_result.get("sent"):
                sub = notify_result.get("subscriber_email")
                if sub:
                    flash(
                        f"Booking confirmed! Your booked ticket is ready. SNS alert sent to confirmed topic subscriber ({sub}).",
                        "success",
                    )
                else:
                    flash(
                        "Booking confirmed! Your booked ticket is ready. SNS alert published to confirmed topic subscribers.",
                        "success",
                    )
            else:
                flash("Booking confirmed! Your booked ticket is ready.", "success")
            return redirect(url_for("ticket", booking_code=booking_code))

        # Step 1: Receiving selected seats from seats.html
        showtime_id_raw = request.form.get("showtime_id", "")
        seats_raw = request.form.get("selected_seats", "").strip()
        if not showtime_id_raw.isdigit() or not seats_raw:
            flash("Please select at least one seat before proceeding to payment.", "error")
            return redirect(url_for("movies"))

        showtime_id = int(showtime_id_raw)
        requested_seats = []
        seen = set()
        for match in re.finditer(r"[A-Z]\(\d+,\d+\)", seats_raw):
            code = match.group(0)
            if code not in seen:
                seen.add(code)
                requested_seats.append(code)

        if not requested_seats:
            flash("No valid seats selected.", "error")
            return redirect(url_for("seats", showtime_id=showtime_id))

        if len(requested_seats) > MAX_SEATS_PER_BOOKING:
            flash(f"You can book up to {MAX_SEATS_PER_BOOKING} seats per transaction.", "error")
            return redirect(url_for("seats", showtime_id=showtime_id))

        showtime = get_showtime(showtime_id)
        if not showtime:
            flash("Showtime not found.", "error")
            return redirect(url_for("movies"))

        seat_lookup = build_seat_lookup(showtime["base_price"])
        invalid = [c for c in requested_seats if c not in seat_lookup]
        if invalid:
            flash("Invalid seat key detected.", "error")
            return redirect(url_for("seats", showtime_id=showtime_id))

        booked_codes = get_booked_seat_codes(showtime_id)
        taken = [c for c in requested_seats if c in booked_codes]
        if taken:
            taken_list = ", ".join(taken)
            flash(f"Sorry, seat(s) {taken_list} are already booked.", "error")
            return redirect(url_for("seats", showtime_id=showtime_id))

        session["pending_booking"] = {
            "showtime_id": showtime_id,
            "seats": requested_seats,
        }
        return redirect(url_for("payment"))

    # GET /payment
    pending = session.get("pending_booking")
    if not pending:
        flash("Select a showtime and seats first to proceed to payment.", "info")
        return redirect(url_for("movies"))

    showtime = get_enriched_showtime(int(pending["showtime_id"]))
    if not showtime:
        session.pop("pending_booking", None)
        flash("Showtime not found.", "error")
        return redirect(url_for("movies"))

    seat_lookup = build_seat_lookup(showtime["base_price"])
    seat_details = [seat_lookup[c] for c in pending["seats"] if c in seat_lookup]
    subtotal = round(sum(s["price"] for s in seat_details), 2)
    convenience_fee = round(len(seat_details) * CONVENIENCE_FEE_PER_SEAT, 2)
    total_amount = round(subtotal + convenience_fee, 2)

    return render_template(
        "payment.html",
        showtime=showtime,
        seat_details=seat_details,
        subtotal=subtotal,
        convenience_fee=convenience_fee,
        total_amount=total_amount,
    )


@app.route("/ticket")
@app.route("/ticket/<booking_code>")
def ticket(booking_code=None):
    """Display confirmed e-ticket with QR code and user's recent bookings."""
    code = booking_code or session.get("last_booking_code")
    booking = get_booking_details(code) if code else None

    user_bookings = []
    if session.get("user_id"):
        user_bookings = list_user_bookings(session["user_id"])

    parsed_seats = []
    if booking:
        parsed_seats = re.findall(r"[A-Z]\(\d+,\d+\)", booking["seats_csv"])

    return render_template(
        "ticket.html",
        booking=booking,
        parsed_seats=parsed_seats,
        user_bookings=user_bookings,
    )


if __name__ == "__main__":
    app.run(debug=True, host="127.0.0.1", port=5000)
