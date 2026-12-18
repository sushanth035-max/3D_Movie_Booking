TICK — 3D Movie Ticket Booking Demo

TICK is a movie booking **project demo** built with Flask. It includes a movie catalog, showtimes, user accounts, an interactive theatre seat map, a simulated checkout, and digital ticket pages.

The deployed demo is hosted on AWS EC2:

**Website:** http://54.252.211.34

This project is for demonstration and learning. The checkout does not process real card, UPI, or wallet payments.

## Project overview

| Area | What it does |
|---|---|
| Movie catalog | Shows featured films, descriptions, formats, ratings, posters, and showtimes |
| Theatre pages | Displays cinema and screen information |
| User accounts | Supports registration, sign-in, and sign-out |
| Seat selection | Displays a 468-seat theatre layout with 2D and interactive 3D views |
| Checkout demo | Collects ticket-holder details and shows a simulated payment step |
| Tickets | Displays a booking confirmation and ticket details |
| Notifications | The AWS deployment is configured to publish booking alerts through Amazon SNS |
| Hosting | The deployed website runs on an AWS EC2 server behind Nginx and Gunicorn |

## Technology

| Technology | Role in the project |
|---|---|
| Python | Main programming language |
| Flask | Web framework for pages and server-side routes |
| Jinja | Renders HTML templates with data from Flask |
| HTML and CSS | Page structure and visual styling |
| JavaScript | Interactive page behavior and seat selection |
| Three.js | Displays the interactive 3D theatre |
| SQLite | Database used by the source snapshot in this project folder |
| Amazon DynamoDB | Database used by the deployed AWS version |
| Amazon SNS | Notification service used by the deployed AWS version |
| Amazon EC2 | Cloud server hosting the deployed version |
| Nginx | Public web server that receives browser requests |
| Gunicorn | Runs the Python Flask application behind Nginx |
| IAM | Controls which AWS services the EC2 app can access |

## Main website pages

| Page or route | Purpose |
|---|---|
| `/` | Home page with featured movies and showtimes |
| `/movies` | Movie catalog |
| `/movie/<movie_id>` | Details and showtimes for one movie |
| `/theatre` | Theatre listings |
| `/theatre/<theatre_id>` | Details for one theatre |
| `/seats/<showtime_id>` | Seat map for a showtime |
| `/api/seats/<showtime_id>` | Seat availability data used by the app |
| `/register` | Create a demo account |
| `/login` | Sign in |
| `/logout` | Sign out |
| `/payment` | Demo checkout flow |
| `/ticket` | View the current or recent ticket |
| `/ticket/<booking_code>` | View a ticket by its booking code |

## Database tables

The deployed AWS app uses these DynamoDB table names. Each table stores related records as DynamoDB items.

| DynamoDB table | Key shown in AWS | Purpose |
|---|---|---|
| `tick_users` | `email` (String) | User account and sign-in information |
| `tick_movies` | `id` (Number) | Movie catalog records |
| `tick_theatres` | `id` (Number) | Theatre and screen records |
| `tick_showtimes` | `id` (Number) | Movie, theatre, date, time, and price for each show |
| `tick_bookings` | `booking_code` (String) | Booking, ticket-holder, seat, amount, and payment-demo details |
| `tick_booked_seats` | `showtime_id` (Number) + `seat_code` (String) | Tracks which seats are reserved for each showtime |

The `tick_showtimes` table has three indexes, according to the AWS table list. An index is an additional way to look up records without changing the table’s primary key.

### Main record information

| Record type | Information stored |
|---|---|
| User | Email, name, password hash, account creation time |
| Movie | Title, description, genre, language, format, duration, rating, director, cast, poster, and featured status |
| Theatre | Name, location, screen name, screen format, seat count, audio system, and description |
| Showtime | Movie ID, theatre ID, date, time, and base ticket price |
| Booking | Booking code, user, ticket-holder name and email, showtime, selected seats, seat count, subtotal, fee, total, payment method, and status |
| Booked seat | Showtime ID, seat code, and associated booking |

### SQLite tables in the source snapshot

The source snapshot’s `database/moviebooking.sql` defines these SQLite tables:

| SQLite table | Purpose |
|---|---|
| `users` | Account names, emails, password hashes, and creation times |
| `movies` | Movie catalog |
| `theatres` | Cinema and screen details |
| `showtimes` | Scheduled movie screenings and prices |
| `bookings` | Booking and demo checkout records |
| `booked_seats` | Prevents the same seat being booked twice for a showtime |

**Source/deployment note:** the source snapshot currently uses SQLite, while the deployed AWS app was configured to use DynamoDB. Keep the application code and database setup instructions aligned before making future changes or redeploying.

## Seat layout and pricing

The theatre layout contains 26 rows, labeled A through Z, with 18 seats per row: **468 seats per theatre screen**. Seats are arranged in left, middle, and right blocks with aisle gaps.

The current source helper describes these price tiers:

| Rows | Tier | Demo price |
|---|---|---:|
| A–E | Second Class | ₹100 |
| F–S | First Class | ₹150 |
| T–Z | Balcony | ₹200 |

**Check before presenting the pricing as final:** the source comments and the live page’s displayed seat-tier labels have not been fully reconciled. Update them so the seat map, server-side price calculation, and README all agree.

The demo limits each booking to eight seats. The convenience fee is currently ₹0 per seat in the source snapshot.

## Booking flow

1. The visitor chooses a movie and showtime.
2. The seat page displays the theatre layout and available seats.
3. The visitor selects seats and continues to checkout.
4. The checkout collects ticket-holder details and displays demo payment options.
5. The app creates a booking record and marks the selected seats as booked.
6. The ticket page displays the booking confirmation.

The checkout is **simulated**. It does not connect to a real payment processor or transfer money.

## Notifications

The AWS deployment has an Amazon SNS topic named `tick-booking-notifications`. The topic had one confirmed **email** subscription when checked. The booking code is configured to publish a notification after a booking is confirmed.

SMS delivery has **not** been verified. An SNS topic existing does not by itself mean SMS subscribers are configured or receiving messages.

## AWS deployment

| Component | Purpose |
|---|---|
| EC2 instance | Runs the deployed Flask application |
| Gunicorn | Runs Flask as the application server |
| Nginx | Serves as the public-facing web server and forwards requests to Gunicorn |
| DynamoDB | Stores the deployed app’s catalog, user, showtime, booking, and seat data |
| SNS | Publishes booking notifications to topic subscribers |
| IAM role | Gives the EC2 application permission to use the required AWS services |
| AWS Region | `ap-southeast-2` (Asia Pacific, Sydney) |

The website should remain available when a personal computer is off, provided the EC2 instance is running and its network and AWS configuration remain in place.

The current public address uses plain HTTP and an EC2 public IP. A custom domain and HTTPS certificate have not been configured.

## Run the SQLite source snapshot locally

Requirements: Python 3 and pip.

From the project folder:

```bash
python -m venv .venv
```

Activate the environment:

```bash
# Windows PowerShell
.venv\Scripts\Activate.ps1
```

```bash
# macOS or Linux
source .venv/bin/activate
```

Install the packages and start Flask:

```bash
python -m pip install -r requirements.txt
python app.py
```

Open `http://127.0.0.1:5000` in a browser.

The source snapshot initializes and seeds its SQLite database when the Flask app starts. The local database file is `database/moviebooking.db` and is excluded from Git.

## Configuration and security notes

- Set a strong, private Flask secret key through the environment variable `FLASK_SECRET_KEY`.
- Do not commit `.env` files, passwords, AWS credentials, or secret keys to the repository.
- The source snapshot’s `render.yaml` generates a secret key for its Render deployment configuration.
- The AWS app should use its EC2 IAM role for AWS access. Avoid placing long-lived AWS access keys in application files.
- The IAM role should have only the permissions the app needs.
- The demo checkout is not a real payment integration.
- The current showtime seed date was December 14, 2026. As of December 18, 2026, that date has passed; update showtimes to future dates before demonstrating current availability.

## Repository layout

| Path | Contents |
|---|---|
| `app.py` | Flask application and website routes |
| `database.py` | SQLite connection, initialization, and seat-layout helpers |
| `database/moviebooking.sql` | SQLite schema and demo seed records |
| `templates/` | Jinja HTML pages |
| `static/css/style.css` | Website styles |
| `static/js/main.js` | Shared browser interactions |
| `static/js/seats.js` | Seat-selection interactions |
| `static/js/theatre3d.js` | Interactive theatre view |
| `static/images/posters/` | Movie posters and backdrops |
| `models/cinema.glb` | 3D theatre model |
| `requirements.txt` | Python package list |
| `render.yaml` | Render hosting configuration for the source snapshot |

## Glossary

| Term | Meaning in this project |
|---|---|
| **API** | A way for parts of the app to exchange data. The seat availability route is an API endpoint. |
| **ARN** | AWS Resource Name: a unique identifier for an AWS resource such as an SNS topic. |
| **Attribute** | A named piece of information stored on a DynamoDB item, similar to a field in a record. |
| **Booking code** | The unique code used to identify a booking and its ticket. |
| **CRUD** | Create, Read, Update, Delete: the basic operations performed on stored data. |
| **DynamoDB item** | One stored record in a DynamoDB table. |
| **EC2** | AWS Elastic Compute Cloud; a virtual server in the cloud. |
| **Environment variable** | A setting provided to the app when it runs, such as its secret key or database configuration. |
| **Flask** | A Python framework used to build the website and handle browser requests. |
| **Foreign key** | A database value that connects one record to another, such as a showtime’s movie ID. |
| **GLB** | A binary 3D model file format used for the cinema model. |
| **Gunicorn** | A server that runs the Python web app and handles requests passed to it by Nginx. |
| **HTTP** | The protocol used by a browser to request web pages. The current public demo uses HTTP. |
| **HTTPS** | Encrypted HTTP. It is not configured on the current public IP deployment. |
| **IAM** | AWS Identity and Access Management; controls permissions for AWS users and services. |
| **IAM role** | A set of AWS permissions that an AWS service, such as EC2, can use. |
| **Index / GSI** | A DynamoDB lookup structure. GSI means Global Secondary Index and enables searches using keys other than a table’s main key. |
| **Jinja template** | An HTML file with placeholders that Flask fills with movie, theatre, or booking data. |
| **Nginx** | A web server that accepts public browser traffic and forwards app requests to Gunicorn. |
| **Partition key** | The main DynamoDB key used to group and find items. |
| **Password hash** | A one-way protected representation of a password. The original password should not be stored. |
| **Primary key** | The value or combination of values that uniquely identifies a database record. |
| **Region** | The AWS geographic area where cloud resources run. This project’s deployment uses `ap-southeast-2`. |
| **Route** | A URL path that the Flask app handles, such as `/movies` or `/seats/1`. |
| **Seed data** | Example records loaded to make the demo usable, such as movies, theatres, and showtimes. |
| **Session** | Temporary browser-linked state used to remember whether a visitor is signed in or has selected seats. |
| **Showtime** | One scheduled screening of a movie at a theatre, on a date and time. |
| **SNS** | Amazon Simple Notification Service; publishes a message to subscribers of a topic. |
| **Sort key** | An optional second DynamoDB key that sorts or distinguishes items sharing a partition key. |
| **SQLite** | A lightweight database stored in a local file, used by the checked-in source snapshot. |
| **Table** | A collection of related database items or records. |
| **Three.js** | A JavaScript library used to render 3D scenes in a web browser. |
| **Virtual environment (`venv`)** | An isolated Python environment for installing this project’s packages. |
| **WSGI** | The standard interface between a Python web application and a server such as Gunicorn. |

## Current demo status

- The deployed website is reachable at `http://54.252.211.34/`.
- The EC2 app and Nginx health checks returned OK during the deployment check.
- The deployed DynamoDB catalog contains six tables.
- The SNS booking-notification topic has a confirmed email subscription.
- SMS delivery has not been checked.
- No real booking is required for the project demonstration.
- The seeded showtimes need to be moved to future dates for a current booking demo.
- The source snapshot and deployed AWS app currently describe different database backends; align them before treating the repository as the exact deployment source.
