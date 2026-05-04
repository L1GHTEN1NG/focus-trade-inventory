# Focus Trade Inventory

A simple web-based inventory management system for Focus Trade LLP. The app helps manage household electrical appliance stock, search products, track quantities, restore the last deleted item, and view basic reports.

## Features

- Admin login
- Product list with ID, category, price, quantity, supplier, and date added
- Add, edit, and delete products
- Restore the last deleted product with CTRL+Z
- Search by ID, product name, or supplier
- Filter by category and stock status
- Basic stock reports

## Tech Stack

- Python Flask
- SQLite
- HTML and CSS

## Run Locally

```bash
py -m pip install -r requirements.txt
py app.py
```

Then open:

```text
http://127.0.0.1:5000/login
```

Demo account:

```text
username: admin
password: admin123
```
