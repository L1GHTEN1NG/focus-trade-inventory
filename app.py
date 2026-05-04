from datetime import date
from functools import wraps
import sqlite3

from flask import Flask, flash, redirect, render_template, request, session, url_for


app = Flask(__name__)
app.config["SECRET_KEY"] = "change-this-secret-key"
DATABASE = "inventory.db"


CATEGORIES = [
    "Refrigerators",
    "Washing machines",
    "Microwave ovens",
    "Electric kettles",
    "Vacuum cleaners",
    "Irons",
    "Televisions",
    "Other",
]


def get_db():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db()
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            category TEXT NOT NULL,
            price REAL NOT NULL,
            quantity INTEGER NOT NULL,
            supplier TEXT NOT NULL,
            date_added TEXT NOT NULL
        )
        """
    )
    conn.commit()

    count = conn.execute("SELECT COUNT(*) FROM products").fetchone()[0]
    if count == 0:
        sample_products = [
            ("Samsung refrigerator RB33", "Refrigerators", 249990, 8, "Samsung Kazakhstan"),
            ("LG washing machine F2J3", "Washing machines", 179990, 4, "LG Electronics"),
            ("Bosch microwave oven", "Microwave ovens", 69990, 11, "Bosch Supplier"),
            ("Tefal electric kettle", "Electric kettles", 18990, 2, "Tefal Distributor"),
            ("Philips steam iron", "Irons", 22990, 0, "Philips Trade"),
        ]
        conn.executemany(
            """
            INSERT INTO products (name, category, price, quantity, supplier, date_added)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            [(name, category, price, quantity, supplier, date.today().isoformat()) for name, category, price, quantity, supplier in sample_products],
        )
        conn.commit()
    conn.close()


def login_required(view):
    @wraps(view)
    def wrapped_view(*args, **kwargs):
        if not session.get("logged_in"):
            return redirect(url_for("login"))
        return view(*args, **kwargs)

    return wrapped_view


def stock_status(quantity):
    if quantity <= 0:
        return "Out of stock"
    if quantity <= 3:
        return "Low stock"
    return "In stock"


@app.context_processor
def inject_helpers():
    return {"stock_status": stock_status, "categories": CATEGORIES}


@app.route("/", methods=["GET"])
@login_required
def index():
    search = request.args.get("search", "").strip()
    category = request.args.get("category", "").strip()
    status = request.args.get("status", "").strip()

    query = "SELECT * FROM products WHERE 1=1"
    params = []

    if search:
        query += " AND (CAST(id AS TEXT) LIKE ? OR LOWER(name) LIKE ? OR LOWER(supplier) LIKE ?)"
        term = f"%{search.lower()}%"
        params.extend([term, term, term])

    if category:
        query += " AND category = ?"
        params.append(category)

    query += " ORDER BY date_added DESC, id DESC"

    conn = get_db()
    products = conn.execute(query, params).fetchall()
    conn.close()

    if status:
        products = [product for product in products if stock_status(product["quantity"]) == status]

    return render_template("index.html", products=products, search=search, selected_category=category, selected_status=status)


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "")
        password = request.form.get("password", "")

        if username == "admin" and password == "admin123":
            session["logged_in"] = True
            flash("Welcome back, administrator.", "success")
            return redirect(url_for("index"))

        flash("Incorrect username or password.", "error")

    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.route("/products/add", methods=["GET", "POST"])
@login_required
def add_product():
    if request.method == "POST":
        save_product()
        flash("Product added successfully.", "success")
        return redirect(url_for("index"))

    return render_template("product_form.html", product=None, title="Add product")


@app.route("/products/<int:product_id>/edit", methods=["GET", "POST"])
@login_required
def edit_product(product_id):
    conn = get_db()
    product = conn.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()
    conn.close()

    if product is None:
        flash("Product was not found.", "error")
        return redirect(url_for("index"))

    if request.method == "POST":
        save_product(product_id)
        flash("Product updated successfully.", "success")
        return redirect(url_for("index"))

    return render_template("product_form.html", product=product, title="Edit product")


@app.route("/products/<int:product_id>/delete", methods=["POST"])
@login_required
def delete_product(product_id):
    conn = get_db()
    product = conn.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()

    if product is None:
        conn.close()
        flash("Product was not found.", "error")
        return redirect(url_for("index"))

    session["last_deleted_product"] = {
        "name": product["name"],
        "category": product["category"],
        "price": product["price"],
        "quantity": product["quantity"],
        "supplier": product["supplier"],
        "date_added": product["date_added"],
    }

    conn.execute("DELETE FROM products WHERE id = ?", (product_id,))
    conn.commit()
    conn.close()
    flash("Product deleted. Use CTRL+Z to restore it.", "success")
    return redirect(url_for("index"))


@app.route("/products/undo-delete", methods=["POST"])
@login_required
def undo_delete():
    product = session.pop("last_deleted_product", None)

    if product is None:
        flash("There is no deleted product to restore.", "error")
        return redirect(url_for("index"))

    conn = get_db()
    conn.execute(
        """
        INSERT INTO products (name, category, price, quantity, supplier, date_added)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (
            product["name"],
            product["category"],
            product["price"],
            product["quantity"],
            product["supplier"],
            product["date_added"],
        ),
    )
    conn.commit()
    conn.close()
    flash("Last deleted product restored.", "success")
    return redirect(url_for("index"))


@app.route("/reports")
@login_required
def reports():
    conn = get_db()
    products = conn.execute("SELECT * FROM products").fetchall()
    category_rows = conn.execute(
        "SELECT category, COUNT(*) AS product_count, SUM(quantity) AS total_quantity FROM products GROUP BY category ORDER BY category"
    ).fetchall()
    conn.close()

    total_products = len(products)
    total_units = sum(product["quantity"] for product in products)
    total_value = sum(product["price"] * product["quantity"] for product in products)
    low_stock = sum(1 for product in products if stock_status(product["quantity"]) == "Low stock")
    out_of_stock = sum(1 for product in products if stock_status(product["quantity"]) == "Out of stock")

    return render_template(
        "reports.html",
        total_products=total_products,
        total_units=total_units,
        total_value=total_value,
        low_stock=low_stock,
        out_of_stock=out_of_stock,
        category_rows=category_rows,
    )


def save_product(product_id=None):
    values = (
        request.form["name"].strip(),
        request.form["category"],
        float(request.form["price"]),
        int(request.form["quantity"]),
        request.form["supplier"].strip(),
        request.form.get("date_added") or date.today().isoformat(),
    )

    conn = get_db()
    if product_id is None:
        conn.execute(
            """
            INSERT INTO products (name, category, price, quantity, supplier, date_added)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            values,
        )
    else:
        conn.execute(
            """
            UPDATE products
            SET name = ?, category = ?, price = ?, quantity = ?, supplier = ?, date_added = ?
            WHERE id = ?
            """,
            values + (product_id,),
        )
    conn.commit()
    conn.close()


if __name__ == "__main__":
    init_db()
    app.run(debug=True)
