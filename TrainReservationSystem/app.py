from flask import (
    Flask,
    render_template,
    request,
    redirect,
    url_for,
    session,
    flash
)

from train_bst import TrainBST
print("RAILSPHERE APP FILE IS RUNNING")
from werkzeug.security import check_password_hash, generate_password_hash

from datetime import date, timedelta
from decimal import Decimal
from functools import wraps

from db_config import get_db_connection


app = Flask(__name__)

@app.route('/', methods=['GET'])
def home():
    return render_template('login.html')


@app.route('/login', methods=['GET', 'POST'])
def login():

    if request.method == 'GET':
        return render_template('login.html')

    email = request.form.get('username', '').strip()
    password = request.form.get('password', '')

    connection = get_db_connection()

    if connection is None:
        return render_template(
            'login.html',
            error="Database connection failed."
        )

    cursor = None

    try:
        cursor = connection.cursor(dictionary=True)

        cursor.execute(
            """
            SELECT user_id, full_name, email, password_hash, role
            FROM users
            WHERE email = %s
            """,
            (email,)
        )

        user = cursor.fetchone()

        if user and check_password_hash(
            user['password_hash'], password
        ):

            session['user_id'] = user['user_id']
            session['full_name'] = user['full_name']
            session['email'] = user['email']
            session['role'] = user['role']

            if user['role'] == 'admin':
                return redirect(url_for('admin_dashboard'))

            return redirect(url_for('passenger_dashboard'))

        return render_template(
            'login.html',
            error="Invalid email or password."
        )

    except Exception as error:
        print("Login error:", error)

        return render_template(
            'login.html',
            error="Something went wrong. Please try again."
        )

    finally:
        if cursor:
            cursor.close()

        connection.close()
@app.route('/register', methods=['GET', 'POST'])
def register():

    if request.method == 'GET':
        return render_template('register.html')

    full_name = request.form.get('full_name', '').strip()
    email = request.form.get('email', '').strip().lower()
    phone = request.form.get('phone', '').strip()
    password = request.form.get('password', '')
    confirm_password = request.form.get('confirm_password', '')

    if not all([full_name, email, phone, password, confirm_password]):
        return render_template(
            'register.html',
            error="Please fill in all fields."
        )

    if password != confirm_password:
        return render_template(
            'register.html',
            error="Passwords do not match."
        )

    if len(password) < 6:
        return render_template(
            'register.html',
            error="Password must contain at least 6 characters."
        )

    connection = get_db_connection()

    if connection is None:
        return render_template(
            'register.html',
            error="Database connection failed."
        )

    cursor = None

    try:
        cursor = connection.cursor()

        cursor.execute(
            "SELECT user_id FROM users WHERE email = %s",
            (email,)
        )

        if cursor.fetchone():
            return render_template(
                'register.html',
                error="Email already registered."
            )

        password_hash = generate_password_hash(password)

        cursor.execute("""
            INSERT INTO users
            (full_name, email, phone, password_hash, role)
            VALUES (%s, %s, %s, %s, 'passenger')
        """, (full_name, email, phone, password_hash))

        connection.commit()

        flash("Registration successful! Please log in.")
        return redirect(url_for('login'))

    except Exception as error:
        connection.rollback()
        print("Registration error:", error)

        return render_template(
            'register.html',
            error="Registration failed. Please try again."
        )

    finally:
        if cursor:
            cursor.close()

        connection.close()

@app.route('/admin')
def admin_dashboard():

    if 'user_id' not in session or session.get('role') != 'admin':
        return redirect(url_for('login'))

    return render_template('admin.html')


@app.route('/trains')
def passenger_dashboard():

    if 'user_id' not in session or session.get('role') != 'passenger':
        return redirect(url_for('login'))

    try:
        load_trains_and_fares()

        print("DEBUG: Number of trains loaded:", len(trains))
        print("DEBUG: Train records:", trains)

        return render_template(
            'trains.html',
            trains=trains,
            journey_date=request.args.get('date', ''),
            passengers=request.args.get('passengers', 1)
        )

    except Exception as error:
        print("TRAIN LOADING ERROR:", error)
        return "Unable to load trains. Check the Flask terminal."
app.secret_key = "train_reservation_development_key_2026"

@app.route('/book', methods=['GET', 'POST'])
def book_ticket():

    if 'user_id' not in session or session.get('role') != 'passenger':
        return redirect(url_for('login'))

    load_trains_and_fares()

    # Display booking form
    if request.method == 'GET':
        return render_template(
            'book.html',
            trains=trains,
            selected_train=request.args.get('train', ''),
            source=request.args.get('source', ''),
            destination=request.args.get('destination', ''),
            journey_date=request.args.get('date', '')
        )

    connection = None
    cursor = None

    try:
        # Get details from booking form
        passenger_name = request.form.get('passenger_name', '').strip()
        age = int(request.form.get('age', 0))
        gender = request.form.get('gender', '')
        train_number = request.form.get('train', '')
        source = request.form.get('source', '')
        destination = request.form.get('destination', '')
        journey_date = request.form.get('journey_date', '')
        tickets = int(request.form.get('tickets', 1))
        travel_class = request.form.get('travel_class', '')
        berth_preference = request.form.get('berth_preference', 'No Preference')

        # Basic validation
        if not passenger_name or not train_number or not journey_date:
            flash('Please fill in all required details.', 'error')
            return redirect(url_for('book_ticket'))

        if age < 1 or age > 120:
            flash('Please enter a valid age.', 'error')
            return redirect(url_for('book_ticket'))

        if tickets < 1 or tickets > 5:
            flash('Ticket count must be between 1 and 5.', 'error')
            return redirect(url_for('book_ticket'))

        connection = get_db_connection()
        cursor = connection.cursor()

        # Find selected train
        cursor.execute("""
            SELECT train_id
            FROM trains
            WHERE train_number = %s
              AND is_active = 1
        """, (train_number,))

        train_record = cursor.fetchone()

        if not train_record:
            flash('Selected train was not found.', 'error')
            return redirect(url_for('passenger_dashboard'))

        train_id = train_record[0]

        # Get fare for selected class
        cursor.execute("""
            SELECT fare_amount
            FROM train_fares
            WHERE train_id = %s
              AND travel_class = %s
        """, (train_id, travel_class))

        fare_record = cursor.fetchone()

        if not fare_record:
            flash('Fare not available for the selected class.', 'error')
            return redirect(url_for('book_ticket'))

        fare_per_ticket = Decimal(str(fare_record[0]))
        total_fare = fare_per_ticket * tickets

        # Insert passenger details
        cursor.execute("""
            INSERT INTO passengers
                (passenger_name, age, gender)
            VALUES (%s, %s, %s)
        """, (passenger_name, age, gender))

        passenger_id = cursor.lastrowid

        # Insert booking details
        cursor.execute("""
            INSERT INTO bookings
                (
                    passenger_id,
                    train_id,
                    journey_date,
                    travel_class,
                    ticket_count,
                    berth_preference,
                    fare_per_ticket,
                    total_fare,
                    booking_status,
                    user_id,
                    source_station,
                    destination_station
                )
            VALUES
                (%s, %s, %s, %s, %s, %s, %s, %s,
                 'CONFIRMED', %s, %s, %s)
        """, (
            passenger_id,
            train_id,
            journey_date,
            travel_class,
            tickets,
            berth_preference,
            fare_per_ticket,
            total_fare,
            session['user_id'],
            source,
            destination
        ))

        connection.commit()

        flash('Your booking was saved successfully!', 'success')

        return redirect(url_for('view_bookings'))

    except Exception as error:
        if connection:
            connection.rollback()

        print("BOOKING ERROR:", error)
        return "Unable to save booking. Check the Flask terminal for the error."

    finally:
        if cursor:
            cursor.close()

        if connection:
            connection.close()
@app.route('/bookings')
def view_bookings():

    if 'user_id' not in session or session.get('role') != 'passenger':
        return redirect(url_for('login'))

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        cursor.execute("""
            SELECT
                b.booking_id,
                p.passenger_name AS name,
                p.age,
                p.gender,
                t.train_name,
                t.train_number,
                b.journey_date,
                b.source_station,
                b.destination_station,
                b.ticket_count,
                b.travel_class,
                b.berth_preference,
                b.fare_per_ticket,
                b.total_fare
            FROM bookings b
            JOIN passengers p
                ON b.passenger_id = p.passenger_id
            JOIN trains t
                ON b.train_id = t.train_id
            WHERE b.user_id = %s
              AND b.booking_status = 'CONFIRMED'
            ORDER BY b.booking_id
        """, (session['user_id'],))

        rows = cursor.fetchall()

        bookings = []

        for row in rows:
            bookings.append({
                "booking_id": row["booking_id"],
                "name": row["name"],
                "age": row["age"],
                "gender": row["gender"],
                "train": f'{row["train_name"]} ({row["train_number"]})',
                "date": str(row["journey_date"]),
                "source": row["source_station"],
                "destination": row["destination_station"],
                "tickets": row["ticket_count"],
                "travel_class": row["travel_class"],
                "berth": row["berth_preference"] or "No Preference",
                "fare_per_ticket": float(row["fare_per_ticket"]),
                "total_fare": float(row["total_fare"])
            })

        sort_by = request.args.get('sort', 'booking_id')

        if sort_by == 'name':
            bookings.sort(key=lambda x: x['name'].lower())
        elif sort_by == 'train':
            bookings.sort(key=lambda x: x['train'].lower())
        else:
            bookings.sort(key=lambda x: x['booking_id'])

        return render_template(
            'bookings.html',
            bookings=bookings,
            sort_by=sort_by
        )

    except Exception as error:
        print("BOOKINGS ERROR:", error)
        return "Unable to load bookings. Check the Flask terminal."

    finally:
        if cursor is not None:
            cursor.close()
        if connection is not None:
            connection.close()
# ============================================================
# DEFAULT TRAINS AND FARES
# ============================================================

DEFAULT_TRAINS = [
    {
        "number": "12627",
        "name": "Karnataka Express",
        "from": "Bangalore",
        "to": "New Delhi",
        "source": "Bangalore",
        "destination": "New Delhi"
    },
    {
        "number": "16526",
        "name": "Kanyakumari Express",
        "from": "Bangalore",
        "to": "Kanyakumari",
        "source": "Bangalore",
        "destination": "Kanyakumari"
    },
    {
        "number": "12028",
        "name": "Chennai Shatabdi",
        "from": "Bangalore",
        "to": "Chennai",
        "source": "Bangalore",
        "destination": "Chennai"
    }
]


DEFAULT_FARES = {
    "12627": {
        "Sleeper": 650,
        "3A": 1650,
        "2A": 2350
    },
    "16526": {
        "Sleeper": 450,
        "3A": 1200,
        "2A": 1750
    },
    "12028": {
        "Sleeper": 350,
        "3A": 900,
        "2A": 1300
    }
}


DEFAULT_CAPACITIES = {
    "Sleeper": 100,
    "3A": 60,
    "2A": 30
}


TRAVEL_CLASSES = ["Sleeper", "3A", "2A"]

trains = []
fares = {}

booking_list = None
waiting_queue = None
cancelled_stack = None


# ============================================================
# DATA STRUCTURES
# ============================================================

class BookingNode:

    def __init__(
        self,
        booking_id,
        name,
        age,
        gender,
        train,
        journey_date,
        source,
        destination,
        tickets,
        travel_class,
        berth,
        fare_per_ticket,
        total_fare
    ):
        self.booking_id = int(booking_id)
        self.name = name
        self.age = int(age)
        self.gender = gender
        self.train = train
        self.date = str(journey_date)
        self.source = source
        self.destination = destination
        self.tickets = int(tickets)
        self.travel_class = travel_class
        self.berth = berth
        self.fare_per_ticket = float(fare_per_ticket)
        self.total_fare = float(total_fare)
        self.next = None


class BookingLinkedList:

    def __init__(self):
        self.head = None
        self.next_id = 1

    def add_booking(self, booking):
        node = BookingNode(
            booking_id=booking.get("booking_id", self.next_id),
            name=booking["name"],
            age=booking["age"],
            gender=booking["gender"],
            train=booking["train"],
            journey_date=booking["date"],
            source=booking["source"],
            destination=booking["destination"],
            tickets=booking["tickets"],
            travel_class=booking["travel_class"],
            berth=booking["berth"],
            fare_per_ticket=booking["fare_per_ticket"],
            total_fare=booking["total_fare"]
        )

        if self.head is None:
            self.head = node
        else:
            current = self.head

            while current.next is not None:
                current = current.next

            current.next = node

        self.next_id = max(self.next_id, node.booking_id + 1)

        return node

    def get_all_bookings(self):
        result = []
        current = self.head

        while current is not None:
            result.append(booking_to_dict(current))
            current = current.next

        return result

    def find_booking(self, booking_id):
        current = self.head

        while current is not None:
            if current.booking_id == int(booking_id):
                return current

            current = current.next

        return None

    def update_booking(self, booking_id, booking):
        current = self.find_booking(booking_id)

        if current is None:
            return False

        current.name = booking["name"]
        current.age = booking["age"]
        current.gender = booking["gender"]
        current.train = booking["train"]
        current.date = str(booking["date"])
        current.source = booking["source"]
        current.destination = booking["destination"]
        current.tickets = booking["tickets"]
        current.travel_class = booking["travel_class"]
        current.berth = booking["berth"]
        current.fare_per_ticket = booking["fare_per_ticket"]
        current.total_fare = booking["total_fare"]

        return True

    def delete_booking(self, booking_id):
        current = self.head
        previous = None

        while current is not None:
            if current.booking_id == int(booking_id):

                if previous is None:
                    self.head = current.next
                else:
                    previous.next = current.next

                return current

            previous = current
            current = current.next

        return None

    def search_passenger(self, search_text):
        search_text = search_text.lower()

        return [
            booking
            for booking in self.get_all_bookings()
            if search_text in booking["name"].lower()
        ]

    def sort_bookings(self):
        return sorted(
            self.get_all_bookings(),
            key=lambda booking: booking["booking_id"]
        )
def booking_to_dict(booking):
    return {
        "booking_id": booking.booking_id,
        "name": booking.name,
        "age": booking.age,
        "gender": booking.gender,
        "train": booking.train,
        "date": booking.date,
        "source": booking.source,
        "destination": booking.destination,
        "tickets": booking.tickets,
        "travel_class": booking.travel_class,
        "berth": booking.berth,
        "fare_per_ticket": booking.fare_per_ticket,
        "total_fare": booking.total_fare
    }

class WaitingNode:

    def __init__(self, passenger):
        self.passenger = passenger
        self.next = None


class WaitingQueue:

    def __init__(self):
        self.front = None
        self.rear = None
        self.next_id = 1

    def enqueue(self, passenger):
        passenger = dict(passenger)
        passenger.setdefault("waiting_id", self.next_id)
        self.next_id += 1

        node = WaitingNode(passenger)

        if self.rear is None:
            self.front = node
            self.rear = node
        else:
            self.rear.next = node
            self.rear = node

        return passenger

    def dequeue(self):
        if self.front is None:
            return None

        passenger = self.front.passenger
        self.front = self.front.next

        if self.front is None:
            self.rear = None

        return passenger

    def get_waiting_list(self):
        result = []
        current = self.front

        while current is not None:
            result.append(current.passenger)
            current = current.next

        return result


class CancelledTicketStack:

    def __init__(self):
        self.items = []

    def push(self, ticket):
        self.items.append(ticket)

    def get_all(self):
        return list(reversed(self.items))


# ============================================================
# GENERAL HELPERS
# ============================================================

def normalize_text(value):
    return " ".join(str(value or "").strip().split())


def get_train_number(value):
    value = normalize_text(value)

    if not value:
        return ""

    if value in [train["number"] for train in trains]:
        return value

    for train in trains:
        if train["number"] in value:
            return train["number"]

        if value.lower() == train["name"].lower():
            return train["number"]

    return value


def get_train_details(train_number):
    train_number = get_train_number(train_number)

    for train in trains:
        if train["number"] == train_number:
            return train

    return None


def normalize_travel_class(value):
    value = normalize_text(value).lower()

    class_names = {
        "sl": "Sleeper",
        "sleeper": "Sleeper",
        "3a": "3A",
        "ac 3 tier": "3A",
        "ac 3-tier": "3A",
        "3 tier": "3A",
        "2a": "2A",
        "ac 2 tier": "2A",
        "ac 2-tier": "2A",
        "2 tier": "2A"
    }

    return class_names.get(value, "")


def get_fare(train_number, travel_class):
    train_number = get_train_number(train_number)
    travel_class = normalize_travel_class(travel_class)

    train_fares = fares.get(train_number, {})

    if travel_class in train_fares:
        return float(train_fares[travel_class])

    return {
        "Sleeper": 500,
        "3A": 1200,
        "2A": 1800
    }.get(travel_class, 0)


def safe_ticket_count(value):
    try:
        count = int(value)

        if count < 1 or count > 5:
            return None

        return count

    except (TypeError, ValueError):
        return None


def safe_age(value):
    try:
        age = int(value)

        if age < 1 or age > 120:
            return None

        return age

    except (TypeError, ValueError):
        return None


def bookng_to_dict(booking):
    if isinstance(booking, dict):
        return dict(booking)

    return {
        "booking_id": booking.booking_id,
        "name": booking.name,
        "age": booking.age,
        "gender": booking.gender,
        "train": booking.train,
        "date": booking.date,
        "source": booking.source,
        "destination": booking.destination,
        "tickets": booking.tickets,
        "travel_class": booking.travel_class,
        "berth": booking.berth,
        "fare_per_ticket": booking.fare_per_ticket,
        "total_fare": booking.total_fare
    }


# ============================================================
# DATABASE INITIALIZATION
# ============================================================

def initialize_database():
    connection = get_db_connection()

    if connection is None:
        raise RuntimeError(
            "Could not connect to MySQL. Check db_config.py."
        )

    cursor = None

    try:
        cursor = connection.cursor()

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS train_fares (
                fare_id INT AUTO_INCREMENT PRIMARY KEY,
                train_id INT NOT NULL,
                travel_class VARCHAR(30) NOT NULL,
                fare_amount DECIMAL(10,2) NOT NULL,
                UNIQUE KEY unique_train_class (
                    train_id,
                    travel_class
                ),
                FOREIGN KEY (train_id)
                    REFERENCES trains(train_id)
                    ON DELETE CASCADE
            )
        """)

        for train in DEFAULT_TRAINS:
            cursor.execute("""
                INSERT INTO trains (
                    train_number,
                    train_name,
                    source,
                    destination
                )
                VALUES (%s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE
                    train_name = VALUES(train_name),
                    source = VALUES(source),
                    destination = VALUES(destination)
            """, (
                train["number"],
                train["name"],
                train["from"],
                train["to"]
            ))

        connection.commit()

        for train_number, class_fares in DEFAULT_FARES.items():
            cursor.execute("""
                SELECT train_id
                FROM trains
                WHERE train_number = %s
            """, (train_number,))

            row = cursor.fetchone()

            if row is None:
                continue

            train_id = row[0]

            for travel_class, amount in class_fares.items():
                cursor.execute("""
                    INSERT IGNORE INTO train_fares (
                        train_id,
                        travel_class,
                        fare_amount
                    )
                    VALUES (%s, %s, %s)
                """, (train_id, travel_class, amount))

        connection.commit()

    except Exception:
        connection.rollback()
        raise

    finally:
        if cursor is not None:
            cursor.close()

        connection.close()


def load_trains_and_fares():
    global trains, fares, train_bst
    connection = get_db_connection()
    cursor = None

    try:
        cursor = connection.cursor(dictionary=True)

        cursor.execute("""
            SELECT train_number, train_name, source, destination
            FROM trains
            ORDER BY train_id
        """)

        train_rows = cursor.fetchall()
        trains = []

        for row in train_rows:
            trains.append({
                "number": str(row["train_number"]),
                "name": row["train_name"],
                "from": row["source"],
                "to": row["destination"],
                "source": row["source"],
                "destination": row["destination"]
            })
                    # Create Binary Search Tree
        train_bst = TrainBST()

        # Insert all MySQL trains into BST
        for train in trains:
            train_bst.insert(train)

        fares = {}

        cursor.execute("""
            SELECT t.train_number, tf.travel_class, tf.fare_amount
            FROM train_fares tf
            JOIN trains t ON t.train_id = tf.train_id
        """)

        for row in cursor.fetchall():
            number = str(row["train_number"])
            fares.setdefault(number, {})
            fares[number][row["travel_class"]] = float(
                row["fare_amount"]
            )

    finally:
        if cursor is not None:
            cursor.close()

        connection.close()


def load_bookings_from_database():
    global booking_list

    connection = get_db_connection()
    cursor = None

    try:
        cursor = connection.cursor(dictionary=True)

        cursor.execute("""
            SELECT
                b.booking_id,
                p.passenger_name,
                p.age,
                p.gender,
                t.train_number,
                t.train_name,
                b.journey_date,
                t.source,
                t.destination,
                b.ticket_count,
                b.travel_class,
                b.berth_preference,
                b.fare_per_ticket,
                b.total_fare
            FROM bookings b
            JOIN passengers p
                ON b.passenger_id = p.passenger_id
            JOIN trains t
                ON b.train_id = t.train_id
            WHERE b.booking_status = 'CONFIRMED'
            ORDER BY b.booking_id
        """)

        rows = cursor.fetchall()
        booking_list = BookingLinkedList()

        for row in rows:
            train_text = (
                f'{row["train_name"]} ({row["train_number"]})'
            )

            booking_list.add_booking({
                "booking_id": row["booking_id"],
                "name": row["passenger_name"],
                "age": row["age"],
                "gender": row["gender"],
                "train": train_text,
                "date": str(row["journey_date"]),
                "source": row["source"],
                "destination": row["destination"],
                "tickets": row["ticket_count"],
                "travel_class": row["travel_class"],
                "berth": row["berth_preference"] or "No Preference",
                "fare_per_ticket": float(row["fare_per_ticket"]),
                "total_fare": float(row["total_fare"])
            })

    finally:
        if cursor is not None:
            cursor.close()

        connection.close()


def load_cancelled_tickets():
    global cancelled_stack

    cancelled_stack = CancelledTicketStack()

    connection = get_db_connection()
    cursor = None

    try:
        cursor = connection.cursor(dictionary=True)

        cursor.execute("""
            SELECT
                cancellation_id,
                booking_id,
                passenger_name,
                train_number,
                journey_date,
                ticket_count,
                refund_amount,
                cancellation_time
            FROM cancelled_tickets
            ORDER BY cancellation_id
        """)

        for row in cursor.fetchall():
            cancelled_stack.push({
                "cancellation_id": row["cancellation_id"],
                "booking_id": row["booking_id"],
                "name": row["passenger_name"],
                "passenger_name": row["passenger_name"],
                "train": row["train_number"],
                "train_number": row["train_number"],
                "date": str(row["journey_date"]),
                "journey_date": str(row["journey_date"]),
                "ticket_count": row["ticket_count"],
                "refund_amount": float(row["refund_amount"]),
                "cancellation_time": str(row["cancellation_time"])
            })

    finally:
        if cursor is not None:
            cursor.close()

        if connection is not None:
            connection.close()


# Start Flask application
if __name__ == "__main__":
    print("Starting RailSphere-Express...")

    try:
        initialize_database()
        load_trains_and_fares()
        load_bookings_from_database()
        load_cancelled_tickets()

        print("Database connected successfully!")
        print("Trains loaded:", len(trains))
        print("Bookings loaded:", len(booking_list.get_all_bookings()))

    except Exception as error:
        print("Startup error:", error)
        raise

    app.run(host="127.0.0.1", port=5000, debug=True)