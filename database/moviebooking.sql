-- TICK 3D Movie Booking Database Schema & Seed Data (SQLite)
-- 26 rows (A to Z) x 18 seats (1 to 18) = 468 seats per auditorium
-- Tiers: Second Class A-F (Rs.100), First Class G-S (Rs.150), Balcony T-Z (Rs.200)
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    full_name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS movies (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    tagline TEXT NOT NULL,
    genre TEXT NOT NULL,
    format TEXT NOT NULL,
    duration_mins INTEGER NOT NULL,
    rating TEXT NOT NULL,
    score REAL NOT NULL,
    language TEXT NOT NULL,
    release_year INTEGER NOT NULL,
    director TEXT NOT NULL DEFAULT '',
    cast_names TEXT NOT NULL DEFAULT '',
    poster_url TEXT NOT NULL,
    accent_color TEXT NOT NULL,
    description TEXT NOT NULL,
    is_featured INTEGER DEFAULT 1
);

CREATE TABLE IF NOT EXISTS theatres (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    location TEXT NOT NULL,
    screen_name TEXT NOT NULL,
    format TEXT NOT NULL,
    total_rows INTEGER NOT NULL,
    seats_per_row INTEGER NOT NULL,
    audio_system TEXT NOT NULL,
    description TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS showtimes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    movie_id INTEGER NOT NULL,
    theatre_id INTEGER NOT NULL,
    show_date TEXT NOT NULL,
    show_time TEXT NOT NULL,
    base_price REAL NOT NULL,
    FOREIGN KEY (movie_id) REFERENCES movies(id) ON DELETE CASCADE,
    FOREIGN KEY (theatre_id) REFERENCES theatres(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS bookings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    booking_code TEXT NOT NULL UNIQUE,
    user_id INTEGER,
    customer_name TEXT NOT NULL,
    customer_email TEXT NOT NULL,
    showtime_id INTEGER NOT NULL,
    seats_csv TEXT NOT NULL,
    seat_count INTEGER NOT NULL,
    subtotal REAL NOT NULL,
    convenience_fee REAL NOT NULL,
    total_amount REAL NOT NULL,
    payment_method TEXT NOT NULL,
    payment_status TEXT NOT NULL DEFAULT 'CONFIRMED',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL,
    FOREIGN KEY (showtime_id) REFERENCES showtimes(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS booked_seats (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    showtime_id INTEGER NOT NULL,
    seat_code TEXT NOT NULL,
    booking_id INTEGER NOT NULL,
    FOREIGN KEY (showtime_id) REFERENCES showtimes(id) ON DELETE CASCADE,
    FOREIGN KEY (booking_id) REFERENCES bookings(id) ON DELETE CASCADE,
    UNIQUE(showtime_id, seat_code)
);

-- Seed the 8 Films with Authentic Web Summaries, Directors, Cast & Uploaded Posters
INSERT OR IGNORE INTO movies (id, title, tagline, genre, format, duration_mins, rating, score, language, release_year, director, cast_names, poster_url, accent_color, description, is_featured) VALUES
(1, 'Dune: Part Three', 'Based on Frank Herbert''s Dune Messiah.', 'Sci-Fi / Epic', '4K 3D Laser', 166, 'UA', 9.1, 'English / Telugu', 2026, 'Denis Villeneuve', 'Timothée Chalamet, Zendaya, Florence Pugh, Robert Pattinson, Anya Taylor-Joy', '/static/images/posters/dune.avif', '#f59e0b', 'Nearly two decades after seizing the Imperium, Emperor Paul Atreides is haunted by the devastating holy war fought in his name and estranged from Chani, who leads a desert insurgency on Arrakis. Within the royal court, a deadly conspiracy orchestrated by the Bene Gesserit, Bene Tleilax, and shapeshifter Scytale closes in—forcing Paul to confront the moral cost of absolute power.', 1),
(2, 'Aakasamlo Oka Tara', 'Every star begins with a quiet dream.', 'Drama / Inspirational', '4K Dolby', 142, 'U', 8.8, 'Telugu', 2026, 'Pavan Sadineni', 'Dulquer Salmaan, Satvika Veeravalli, Shruti Haasan, Ruhani Sharma', '/static/images/posters/aakasamlo_oka_tara.avif', '#38bdf8', 'Kalpana, a determined young girl from a remote village, harbors an extraordinary dream of becoming an astronaut against overwhelming societal odds. Backed by Krishna, a grounded middle-class mechanic who believes in her ambition, she pushes past forced circumstances and relentless doubts to reach the skies.', 1),
(3, 'Vrushakarma', 'When ancient myth awakens, destiny strikes.', 'Mythic Thriller / Adventure', '4K Atmos', 154, 'UA', 8.9, 'Telugu', 2026, 'Karthik Varma Dandu', 'Naga Chaitanya, Meenakshii Chaudhary, Jayaram, Sparsh Shrivastava, Kiara Khanna', '/static/images/posters/vrushakarma.avif', '#ef4444', 'Blending archaeology, mythology, and supernatural terror, the story brings together treasure hunter Arjun, obsessed archaeologist Prof. Ranganath, history student Daksha, and young Eesha. Racing against time, they must decode 5,000-year-old cave carvings tied to a forgotten royal lineage and stop an ancient destructive force from unleashing an apocalypse.', 1),
(4, 'Avengers: Doomsday', 'All realities collide against Doctor Doom.', 'Action / Sci-Fi', '4K 3D', 158, 'UA', 9.2, 'English / Telugu', 2026, 'Anthony & Joe Russo', 'Robert Downey Jr., Chris Evans, Chris Hemsworth, Pedro Pascal, Vanessa Kirby, Patrick Stewart, Ian McKellen', '/static/images/posters/doomsday.avif', '#10b981', 'As the multiverse fractures and collapses, heroes across separate realities—the Avengers, Wakandans, New Avengers, Fantastic Four, and the X-Men—are forced onto a collision course. At the center of the crisis stands Victor von Doom, wielding unmatched intellect, advanced science, and dark sorcery in a cataclysmic struggle for the survival of every universe.', 1),
(5, 'Alias Rukmini', 'One secret pen name, endless marital chaos.', 'Romantic Comedy / Drama', '2K Digital', 136, 'U', 8.5, 'Telugu', 2026, 'Murali Kanth Devasoth', 'Nithiin, Aafiya Sayed, Sai Kumar, Harsha Vardhan', '/static/images/posters/alias_rukmini.webp', '#e11d48', 'Krishna, a quiet court stenographer, secretly writes bold, provocative fiction under the pen name of his wife Rukmini—a strict and commanding schoolteacher. Comedy, conflict, and heartfelt drama erupt after their marriage when Rukmini discovers the books published under her name, forcing them both to confront secrets, social judgment, and identity.', 1),
(6, 'Idupu Kayitam', 'Love, family tension, and a village marriage on the edge.', 'Romantic Family / Comedy-Drama', '2K Digital', 132, 'U', 8.6, 'Telugu', 2026, 'Vamsi Reddy Dondapati', 'Priyadarshi Pulikonda, Naga Durga Gutha, Abhinav Gomatam, Mounika Reddy', '/static/images/posters/idupu_kayitam.webp', '#0ea5e9', 'Set in a Telangana village, AC service engineer Srinivas falls in love with and marries Srilatha after initially visiting for another alliance. Though their early married life blossoms, interference from extended family and financial strain over a coal-mine job deal drive them toward a traditional separation paper known as an "Idupu Kayitham," testing whether love can heal the rift.', 1),
(7, 'Aaruguru Pativrathalu', 'Six childhood friends, five untold realities of marriage.', 'Family / Social Drama', 'Digital 2K', 145, 'UA', 8.4, 'Telugu', 2004, 'E. V. V. Satyanarayana', 'Chalapati Rao, L. B. Sriram, Krishna Bhagavaan, Neetha, Shanti Rao, Vidya', '/static/images/posters/aaruguru_pativrathalu.webp', '#a855f7', 'Six childhood classmates from Korukonda reunite six years later when the final unmarried friend prepares for her wedding. Seeking honest advice before tying the knot, she listens as her five married friends share flashbacks revealing the hidden domestic realities, compromises, societal pressures, and quiet resilience behind closed doors.', 1),
(8, 'Train', 'A runaway express, a deadly conspiracy, one former officer.', 'Action / Crime Thriller', '4K Atmos', 147, 'UA', 8.7, 'Tamil / Telugu', 2026, 'Mysskin', 'Vijay Sethupathi, Shruti Haasan, Nassar, Narain, K. S. Ravikumar, Sampath Raj', '/static/images/posters/train.avif', '#ef4444', 'Former CBCID officer Chandrababu boards the Blue Mountain Express carrying a sapling for his late wife''s grave, only for a string of mysterious onboard murders and an armed hijack to turn the journey into a runaway survival crisis. Compelled by law enforcement officials aboard, he must outwit ruthless criminals and uncover the killer before the express reaches its destination.', 1);

-- Seed the 8 Theatres (1 dedicated film per theatre)
INSERT OR IGNORE INTO theatres (id, name, location, screen_name, format, total_rows, seats_per_row, audio_system, description) VALUES
(1, 'Raja Cinemas', 'Main Road, Cinema Center', 'Screen 1 - 4K Laser 3D', '4K 3D Laser', 26, 18, 'Dolby Atmos', '468-seat curved auditorium (A-Z x 18) featuring Second Class (A-F Rs.100), First Class (G-S Rs.150), and Balcony (T-Z Rs.200).'),
(2, 'PY Cinema', 'Station Road', 'Screen 1 - 4K Dolby', '4K Dolby', 26, 18, 'Dolby 7.1 Surround', '468-seat curved theatre offering Second Class (Rs.100), First Class (Rs.150), and elevated Balcony seating (Rs.200).'),
(3, 'Apasara Cinemas', 'Clock Tower Circle', 'Screen 1 - 4K Atmos', '4K Atmos', 26, 18, 'Dolby Atmos 64-Ch', '468-seat curved cinema hall with crisp 4K projection and stadium seating across Second Class, First Class, and Balcony.'),
(4, 'Ravi 4K', 'MG Road Plaza', 'Screen 1 - Ravi 4K 3D', '4K 3D', 26, 18, 'DTS:X Immersive', '468-seat 4K laser auditorium calibrated for 3D depth with Second Class (Rs.100), First Class (Rs.150), and Balcony (Rs.200).'),
(5, 'Sri Sai 4K', 'Temple Street', 'Screen 1 - Sri Sai 4K', '2K Digital', 26, 18, 'Dolby Digital', 'Family-friendly 468-seat curved theatre with comfortable First Class (G-S) and spacious Balcony (T-Z) tiers.'),
(6, 'SR Cinemas', 'Gandhi Nagar', 'Screen 1 - SR Curved Hall', '2K Digital', 26, 18, 'Dolby 7.1', '468-seat single-screen curved hall featuring clear sightlines from every row A through Z.'),
(7, 'Ramesh 4K', 'Bypass Road Complex', 'Screen 1 - Ramesh 4K', 'Digital 2K', 26, 18, 'QSC Spatial Audio', 'Classic 468-seat curved auditorium offering Second Class (Rs.100), First Class (Rs.150), and Balcony (Rs.200).'),
(8, 'Nsr Theater', 'Main Circle', 'Screen 1 - 4K Atmos', '4K Atmos', 26, 18, 'Dolby Atmos', '468-seat curved auditorium (A-Z x 18) featuring Second Class (Rs.100), First Class (Rs.150), and Balcony (Rs.200).');

-- Seed 48 Showtimes: 8 films x 1 dedicated theatre x 6 shows each
INSERT OR IGNORE INTO showtimes (id, movie_id, theatre_id, show_date, show_time, base_price) VALUES
-- Film 1: Dune: Part Three -> Theatre 1: Raja Cinemas
(1, 1, 1, '2026-12-14', '09:00 AM', 100.00),
(2, 1, 1, '2026-12-14', '12:00 PM', 100.00),
(3, 1, 1, '2026-12-14', '03:00 PM', 100.00),
(4, 1, 1, '2026-12-14', '06:00 PM', 100.00),
(5, 1, 1, '2026-12-14', '09:00 PM', 100.00),
(6, 1, 1, '2026-12-14', '11:30 PM', 100.00),
-- Film 2: Aakasamlo Oka Tara -> Theatre 2: PY Cinema
(7, 2, 2, '2026-12-14', '09:00 AM', 100.00),
(8, 2, 2, '2026-12-14', '12:00 PM', 100.00),
(9, 2, 2, '2026-12-14', '03:00 PM', 100.00),
(10, 2, 2, '2026-12-14', '06:00 PM', 100.00),
(11, 2, 2, '2026-12-14', '09:00 PM', 100.00),
(12, 2, 2, '2026-12-14', '11:30 PM', 100.00),
-- Film 3: Vrushakarma -> Theatre 3: Apasara Cinemas
(13, 3, 3, '2026-12-14', '09:00 AM', 100.00),
(14, 3, 3, '2026-12-14', '12:00 PM', 100.00),
(15, 3, 3, '2026-12-14', '03:00 PM', 100.00),
(16, 3, 3, '2026-12-14', '06:00 PM', 100.00),
(17, 3, 3, '2026-12-14', '09:00 PM', 100.00),
(18, 3, 3, '2026-12-14', '11:30 PM', 100.00),
-- Film 4: Avengers: Doomsday -> Theatre 4: Ravi 4K
(19, 4, 4, '2026-12-14', '09:00 AM', 100.00),
(20, 4, 4, '2026-12-14', '12:00 PM', 100.00),
(21, 4, 4, '2026-12-14', '03:00 PM', 100.00),
(22, 4, 4, '2026-12-14', '06:00 PM', 100.00),
(23, 4, 4, '2026-12-14', '09:00 PM', 100.00),
(24, 4, 4, '2026-12-14', '11:30 PM', 100.00),
-- Film 5: Alias Rukmini -> Theatre 5: Sri Sai 4K
(25, 5, 5, '2026-12-14', '09:00 AM', 100.00),
(26, 5, 5, '2026-12-14', '12:00 PM', 100.00),
(27, 5, 5, '2026-12-14', '03:00 PM', 100.00),
(28, 5, 5, '2026-12-14', '06:00 PM', 100.00),
(29, 5, 5, '2026-12-14', '09:00 PM', 100.00),
(30, 5, 5, '2026-12-14', '11:30 PM', 100.00),
-- Film 6: Idupu Kayitam -> Theatre 6: SR Cinemas
(31, 6, 6, '2026-12-14', '09:00 AM', 100.00),
(32, 6, 6, '2026-12-14', '12:00 PM', 100.00),
(33, 6, 6, '2026-12-14', '03:00 PM', 100.00),
(34, 6, 6, '2026-12-14', '06:00 PM', 100.00),
(35, 6, 6, '2026-12-14', '09:00 PM', 100.00),
(36, 6, 6, '2026-12-14', '11:30 PM', 100.00),
-- Film 7: Aaruguru Pativrathalu -> Theatre 7: Ramesh 4K
(37, 7, 7, '2026-12-14', '09:00 AM', 100.00),
(38, 7, 7, '2026-12-14', '12:00 PM', 100.00),
(39, 7, 7, '2026-12-14', '03:00 PM', 100.00),
(40, 7, 7, '2026-12-14', '06:00 PM', 100.00),
(41, 7, 7, '2026-12-14', '09:00 PM', 100.00),
(42, 7, 7, '2026-12-14', '11:30 PM', 100.00),
-- Film 8: Train -> Theatre 8: Nsr Theater
(43, 8, 8, '2026-12-14', '09:00 AM', 100.00),
(44, 8, 8, '2026-12-14', '12:00 PM', 100.00),
(45, 8, 8, '2026-12-14', '03:00 PM', 100.00),
(46, 8, 8, '2026-12-14', '06:00 PM', 100.00),
(47, 8, 8, '2026-12-14', '09:00 PM', 100.00),
(48, 8, 8, '2026-12-14', '11:30 PM', 100.00);

INSERT OR IGNORE INTO bookings (id, booking_code, user_id, customer_name, customer_email, showtime_id, seats_csv, seat_count, subtotal, convenience_fee, total_amount, payment_method, payment_status) VALUES
(1, 'TICK-804219', NULL, 'Karthik Rao', 'karthik@example.com', 1, 'M(12,8),M(12,9),M(12,10),N(13,9)', 4, 600.00, 0.00, 600.00, 'UPI', 'CONFIRMED'),
(2, 'TICK-519304', NULL, 'Divya Sharma', 'divya@example.com', 1, 'T(19,8),T(19,9),U(20,9),U(20,10)', 4, 800.00, 0.00, 800.00, 'Card', 'CONFIRMED');

INSERT OR IGNORE INTO booked_seats (showtime_id, seat_code, booking_id) VALUES
(1, 'M(12,8)', 1), (1, 'M(12,9)', 1), (1, 'M(12,10)', 1), (1, 'N(13,9)', 1),
(1, 'T(19,8)', 2), (1, 'T(19,9)', 2), (1, 'U(20,9)', 2), (1, 'U(20,10)', 2);
