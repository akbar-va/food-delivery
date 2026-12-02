import os
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime
from flask import (
    Flask,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
DB_PATH = os.path.join(BASE_DIR, "foodorder.db")

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "dev-foodorder-secret-key-2026")

DELIVERY_FEE = 3.99
FREE_DELIVERY_THRESHOLD = 30.00

MENU_ITEMS = [
    {
        "id": 1,
        "name": "Classic Smash Cheeseburger",
        "category": "Burgers",
        "price": 12.99,
        "description": "Double seared beef patties, melted aged cheddar, crisp lettuce, vine tomato, house sauce on a toasted brioche bun.",
        "image": "images/classic-burger.jpg",
        "prep_time": "15-20 min",
        "badge": "Popular",
    },
    {
        "id": 2,
        "name": "Crispy Artisan Pepperoni Pizza",
        "category": "Pizza",
        "price": 16.50,
        "description": "Hand-stretched sourdough crust topped with cupped pepperoni, rich marinara, and bubbling mozzarella.",
        "image": "images/pepperoni-pizza.jpg",
        "prep_time": "20-25 min",
        "badge": "Chef's Pick",
    },
    {
        "id": 3,
        "name": "Creamy Truffle Alfredo Pasta",
        "category": "Pasta",
        "price": 15.99,
        "description": "Silky fettuccine tossed in roasted garlic parmesan cream sauce, cracked black pepper, and fresh parsley.",
        "image": "images/truffle-pasta.jpg",
        "prep_time": "15-20 min",
        "badge": "Vegetarian",
    },
    {
        "id": 4,
        "name": "Parmesan Herb Crispy Fries",
        "category": "Sides",
        "price": 5.99,
        "description": "Golden double-fried shoestring potatoes tossed with aged parmesan, sea salt, and chopped parsley.",
        "image": "images/crispy-fries.jpg",
        "prep_time": "10 min",
        "badge": "Popular",
    },
    {
        "id": 5,
        "name": "Warm Chocolate Lava Cake",
        "category": "Desserts",
        "price": 8.50,
        "description": "Rich dark chocolate cake with a molten fudge center, dusted with powdered sugar and served with vanilla bean ice cream.",
        "image": "images/chocolate-lava-cake.jpg",
        "prep_time": "12-15 min",
        "badge": "Sweet Treat",
    },
    {
        "id": 6,
        "name": "Iced Berry Mint Lemonade",
        "category": "Drinks",
        "price": 4.99,
        "description": "Freshly squeezed lemon juice shaken with muddled blackberries, raspberries, and garden mint over crystal ice.",
        "image": "images/iced-berry-lemonade.jpg",
        "prep_time": "5 min",
        "badge": "Refreshing",
    },
]


@contextmanager
def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
    finally:
        conn.close()


def init_db():
    with get_db_connection() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                order_number TEXT UNIQUE NOT NULL,
                customer_name TEXT NOT NULL,
                phone TEXT NOT NULL,
                address TEXT NOT NULL,
                notes TEXT,
                payment_method TEXT NOT NULL,
                subtotal REAL NOT NULL,
                delivery_fee REAL NOT NULL,
                total REAL NOT NULL,
                status TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS order_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                order_id INTEGER NOT NULL,
                item_id INTEGER NOT NULL,
                item_name TEXT NOT NULL,
                unit_price REAL NOT NULL,
                quantity INTEGER NOT NULL,
                line_total REAL NOT NULL,
                FOREIGN KEY (order_id) REFERENCES orders (id)
            )
            """
        )
        conn.commit()


def get_menu_map():
    return {item["id"]: item for item in MENU_ITEMS}


def get_cart_details():
    cart = session.get("cart", {})
    menu_map = get_menu_map()
    cart_items = []
    subtotal = 0.0
    total_count = 0

    for item_id_str, qty in cart.items():
        try:
            item_id = int(item_id_str)
            qty = int(qty)
        except (TypeError, ValueError):
            continue
        item = menu_map.get(item_id)
        if not item or qty <= 0:
            continue
        line_total = round(item["price"] * qty, 2)
        subtotal += line_total
        total_count += qty
        cart_items.append(
            {
                **item,
                "quantity": qty,
                "line_total": line_total,
            }
        )

    subtotal = round(subtotal, 2)
    if subtotal == 0:
        delivery_fee = 0.0
    elif subtotal >= FREE_DELIVERY_THRESHOLD:
        delivery_fee = 0.0
    else:
        delivery_fee = DELIVERY_FEE
    total = round(subtotal + delivery_fee, 2)
    free_delivery_remaining = max(0.0, round(FREE_DELIVERY_THRESHOLD - subtotal, 2))
    return {
        "items": cart_items,
        "subtotal": subtotal,
        "delivery_fee": delivery_fee,
        "total": total,
        "total_count": total_count,
        "free_delivery_remaining": free_delivery_remaining,
    }


@app.context_processor
def inject_cart_count():
    cart_details = get_cart_details()
    return {
        "cart_count": cart_details["total_count"],
        "free_delivery_threshold": FREE_DELIVERY_THRESHOLD,
    }


@app.route("/")
def index():
    selected_category = request.args.get("category", "All").strip()
    search_query = request.args.get("q", "").strip()

    categories = ["All"] + list(dict.fromkeys(item["category"] for item in MENU_ITEMS))

    filtered_items = MENU_ITEMS
    if selected_category and selected_category != "All":
        filtered_items = [
            item for item in filtered_items if item["category"] == selected_category
        ]
    if search_query:
        q_lower = search_query.lower()
        filtered_items = [
            item
            for item in filtered_items
            if q_lower in item["name"].lower()
            or q_lower in item["description"].lower()
            or q_lower in item["category"].lower()
        ]

    return render_template(
        "index.html",
        items=filtered_items,
        categories=categories,
        selected_category=selected_category,
        search_query=search_query,
    )


@app.route("/add_to_cart/<int:item_id>", methods=["POST"])
def add_to_cart(item_id):
    menu_map = get_menu_map()
    item = menu_map.get(item_id)
    if not item:
        if request.headers.get("X-Requested-With") == "XMLHttpRequest":
            return jsonify({"ok": False, "error": "Item not found"}), 404
        flash("Menu item not found.", "error")
        return redirect(url_for("index"))

    try:
        qty = max(1, int(request.form.get("quantity", 1)))
    except ValueError:
        qty = 1

    cart = dict(session.get("cart", {}))
    key = str(item_id)
    cart[key] = cart.get(key, 0) + qty
    session["cart"] = cart
    session.modified = True

    if request.headers.get("X-Requested-With") == "XMLHttpRequest":
        details = get_cart_details()
        return jsonify(
            {
                "ok": True,
                "item_name": item["name"],
                "cart_count": details["total_count"],
            }
        )

    flash(f"Added {qty} x {item['name']} to your cart.", "success")
    return redirect(request.referrer or url_for("index"))


@app.route("/cart")
def cart():
    details = get_cart_details()
    return render_template("cart.html", cart=details)


@app.route("/update_cart/<int:item_id>", methods=["POST"])
def update_cart(item_id):
    cart = dict(session.get("cart", {}))
    key = str(item_id)
    action = request.form.get("action", "set")

    if key in cart:
        if action == "inc":
            cart[key] = cart[key] + 1
        elif action == "dec":
            cart[key] = cart[key] - 1
        else:
            try:
                cart[key] = int(request.form.get("quantity", 1))
            except ValueError:
                cart[key] = 1

        if cart[key] <= 0:
            cart.pop(key, None)
        session["cart"] = cart
        session.modified = True

    return redirect(url_for("cart"))


@app.route("/remove_from_cart/<int:item_id>", methods=["POST"])
def remove_from_cart(item_id):
    cart = dict(session.get("cart", {}))
    key = str(item_id)
    if key in cart:
        cart.pop(key, None)
        session["cart"] = cart
        session.modified = True
        flash("Item removed from your cart.", "info")
    return redirect(url_for("cart"))


@app.route("/clear_cart", methods=["POST"])
def clear_cart():
    session.pop("cart", None)
    session.modified = True
    flash("Your cart has been cleared.", "info")
    return redirect(url_for("cart"))


@app.route("/checkout", methods=["GET", "POST"])
def checkout():
    details = get_cart_details()
    if not details["items"]:
        flash("Your cart is empty. Add some dishes before checking out!", "error")
        return redirect(url_for("index"))

    if request.method == "POST":
        customer_name = request.form.get("customer_name", "").strip()
        phone = request.form.get("phone", "").strip()
        address = request.form.get("address", "").strip()
        notes = request.form.get("notes", "").strip()
        payment_method = request.form.get("payment_method", "Cash on Delivery").strip()

        if not customer_name or not phone or not address:
            flash("Please fill in your name, phone number, and delivery address.", "error")
            return render_template("checkout.html", cart=details, form_data=request.form)

        order_number = f"ORD-{uuid.uuid4().hex[:8].upper()}"
        created_at = datetime.now().strftime("%Y-%m-%d %H:%M")

        with get_db_connection() as conn:
            cursor = conn.execute(
                """
                INSERT INTO orders (
                    order_number, customer_name, phone, address, notes,
                    payment_method, subtotal, delivery_fee, total, status, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    order_number,
                    customer_name,
                    phone,
                    address,
                    notes,
                    payment_method,
                    details["subtotal"],
                    details["delivery_fee"],
                    details["total"],
                    "Preparing",
                    created_at,
                ),
            )
            order_id = cursor.lastrowid
            for item in details["items"]:
                conn.execute(
                    """
                    INSERT INTO order_items (
                        order_id, item_id, item_name, unit_price, quantity, line_total
                    ) VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        order_id,
                        item["id"],
                        item["name"],
                        item["price"],
                        item["quantity"],
                        item["line_total"],
                    ),
                )
            conn.commit()

        session.pop("cart", None)
        session.modified = True
        flash(f"Order {order_number} placed successfully!", "success")
        return redirect(url_for("order_confirmation", order_number=order_number))

    return render_template("checkout.html", cart=details, form_data={})


@app.route("/order/<order_number>")
def order_confirmation(order_number):
    with get_db_connection() as conn:
        order = conn.execute(
            "SELECT * FROM orders WHERE order_number = ?", (order_number,)
        ).fetchone()
        if not order:
            flash("Order not found.", "error")
            return redirect(url_for("index"))
        items = conn.execute(
            "SELECT * FROM order_items WHERE order_id = ?", (order["id"],)
        ).fetchall()

    return render_template("order_confirmation.html", order=order, items=items)


@app.route("/orders")
def orders():
    with get_db_connection() as conn:
        all_orders = conn.execute(
            "SELECT * FROM orders ORDER BY id DESC"
        ).fetchall()
        order_list = []
        for order in all_orders:
            items = conn.execute(
                "SELECT * FROM order_items WHERE order_id = ?", (order["id"],)
            ).fetchall()
            order_list.append({"order": order, "items": items})

    return render_template("orders.html", orders=order_list)


init_db()

if __name__ == "__main__":
    app.run(debug=True, host="127.0.0.1", port=5000)
