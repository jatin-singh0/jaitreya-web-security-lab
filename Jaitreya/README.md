# Jaitreya

*An educational web-security lab disguised as a small online store, created by **Jatin Singh Kushwaha**.*

> ⚠️ **Intentionally vulnerable application.** For learning purposes only. Run it on your own computer
> (it refuses to start in vulnerable mode on anything other than `127.0.0.1`). Never deploy it publicly.

Jaitreya is a fully working, Flipkart-style online store (accounts, cart, checkout, orders and an admin
dashboard) with **5 real products, each with a photo, in each of its 10 categories** (50 seeded products).
It also contains controlled demonstrations of **SQL Injection (×4), XSS, IDOR and CSRF**, each paired with its
secure fix. There is no "Security Lab" menu anywhere in the interface: the vulnerable behaviour lives inside the
ordinary `/login`, `/products` and `/product/<id>` pages and appears only when the app is started in a
developer-only demo mode (see [Security modes](#security-modes-secure-vs-vulnerable)).

> **Product photos and brand names** (Samsung, Apple, Nike, etc.) appear only as demo shop content for learning.
> All trademarks and product images belong to their respective owners; no affiliation or endorsement is implied.
> If you are an owner and would like an image removed, please open an issue.

## Contents

- [Quick start (Windows)](#quick-start-windows)
- [Hidden pages](#hidden-pages)
- [Author, license and attribution](#author-license-and-attribution)
- [Objectives](#objectives)
- [Features](#features)
- [Technology stack](#technology-stack)
- [Architecture](#architecture)
- [Database structure](#database-structure)
- [Installation](#installation)
- [Running the application](#running-the-application)
- [Test accounts](#test-accounts)
- [Security modes: secure vs. vulnerable](#security-modes-secure-vs-vulnerable)
- [Sandbox mode](#sandbox-mode-after-the-login-bypass)
- [Vulnerability summary](#vulnerability-summary)
- [Testing](#testing)
- [Troubleshooting](#troubleshooting)
- [Project limitations](#project-limitations)
- [Conclusion and future scope](#conclusion-and-future-scope)

## Quick start (Windows)

1. Install **Python 3.10 or newer** from [python.org](https://www.python.org/downloads/).
   During installation, tick **"Add python.exe to PATH"**.
2. Extract the project folder anywhere on your computer.
3. **Double-click `run.bat`.**

On its first run, `run.bat` automatically:

1. creates a virtual environment in the `venv` folder,
2. installs the dependencies from `requirements.txt` (an internet connection is needed for this step only),
3. creates and seeds both SQLite databases.

It then shows a menu:

```
 [1] Start shop - SECURE mode (normal site)
 [2] Start shop - VULNERABLE demo mode (localhost only)
 [3] Run automated tests
 [4] Reset lab database
 [5] Reset main shop database
 [6] Exit
```

Choose **1** and your browser opens at `http://127.0.0.1:5000/`. Press `Ctrl+C` in the console window to stop the server.

`run.bat` can also be used directly from Command Prompt or PowerShell:

| Command | What it does |
|---|---|
| `run.bat` | Opens the interactive menu |
| `run.bat secure` | Starts the shop in secure mode (the default, real site) |
| `run.bat vulnerable` | Starts the intentionally vulnerable demo mode (localhost only) |
| `run.bat test` | Runs the automated test suite |
| `run.bat reset-lab` | Rebuilds the disposable lab database |
| `run.bat reset-main` | Rebuilds the main shop database (asks for confirmation) |
| `run.bat setup` | Only prepares the virtual environment and databases, then exits |

The optional environment variables `PORT` (default `5000`) and `SECRET_KEY` are respected. For example, in
Command Prompt: `set PORT=8000 && run.bat secure`.

## Hidden pages

Two pages are **not linked anywhere** in the interface and respond only in vulnerable demo mode
(they return 404 in secure mode):

| URL | What it shows |
|---|---|
| `/sandbox` | A row-by-row comparison between the real database and the disposable sandbox clone, plus a SHA-256 proof that the real database was never touched |
| `/lab-logs` | A report of every vulnerability demo that was triggered (category, route, mode and outcome; passwords are never logged) |

## Author, license and attribution

Created and copyrighted by **Jatin Singh Kushwaha** (© 2026) and released under the [MIT License](LICENSE).
If you fork, reuse or redistribute this project, you **must keep the original copyright notice and author credit**
(see [NOTICE](NOTICE)). You may add yourself as an additional contributor, but you may not remove or replace the
author's name. The application enforces this itself: `authorship.py` checks at start-up that `LICENSE`, `NOTICE`,
`README.md` and `CITATION.cff` still credit the author, and the credit is rendered in the page footer, the
`<meta name="author">` tag, the JSON-LD data, the `X-Author` response header and `/humans.txt`.

To cite this project, use [`CITATION.cff`](CITATION.cff) (GitHub shows a "Cite this repository" button).

## Objectives

1. Build a realistic, fully dynamic e-commerce website (catalog, accounts, cart, checkout, orders and an admin
   dashboard).
2. Demonstrate SQL Injection in four distinct places (login, search, category filter and product lookup), with a
   documented, reproducible payload for each.
3. Demonstrate XSS, IDOR and CSRF in the same way.
4. Pair every vulnerable implementation with a secure counterpart (parameterized queries, validation,
   authorization and token checks) and prove that both behave as described using automated tests.
5. Keep the vulnerable code strictly isolated to a disposable lab database and dummy accounts, never touching real
   site data, and never reachable from outside `127.0.0.1`.

## Features

**Storefront:** a homepage with a hero banner and five curated sections, 10 categories, 50 seeded products
(5 per category, each with a photo), search with live suggestions, category / price / stock filtering, sorting,
pagination, and product detail pages with an image gallery, ratings and customer reviews.

**Accounts:** registration, login (by username or email, with "remember me"), logout and profile editing, using
session-based authentication and hashed passwords (Werkzeug `scrypt`).

**Shopping:** a cart that works for guests (session-based) and persists across visits once the user is logged in
(database-backed and merged automatically at login), a wishlist, and a simulated checkout that creates a real
order, decrements stock and generates a unique order code. No real payment gateway is used anywhere.

**Admin dashboard:** product, category, order and user management, product image upload, a low-stock and revenue
overview, and order-status updates. Access is role-based: customers receive a 403 error if they try to open it.

**Security demonstrations:** SQL Injection ×4, XSS ×2, IDOR and CSRF. See the
[Vulnerability summary](#vulnerability-summary) and the documents in `docs/` for full details.

## Technology stack

- **Frontend:** HTML5, hand-written CSS3 (a sage-green and brown design system, no framework) and vanilla
  JavaScript (search suggestions and add-to-cart via `fetch`; no build step).
- **Backend:** Python 3 and Flask (one blueprint per feature area).
- **Database:** SQLite, in two separate files (see below).
- **Security:** Werkzeug (`generate_password_hash` / `check_password_hash` and `secure_filename`), a small
  dependency-free CSRF module (`csrf.py`, per-session tokens generated with `secrets`) and Flask's signed session
  cookies.

Flask-WTF is **not** used; see [Project limitations](#project-limitations) for the reason.

## Architecture

```
Jaitreya/
├── run.bat                   # Windows launcher (setup + menu + run)
├── app.py                    # application factory: blueprints, error handlers, template filters
├── config.py                 # SECURITY_MODE, database paths, loopback-only guard
├── database.py               # get_main_db() / get_lab_db() connections
├── csrf.py                   # per-session CSRF tokens (no Flask-WTF)
├── security_log.py           # writes to lab_test_logs
├── sandbox.py                # disposable sandbox clone used in vulnerable mode
├── authorship.py             # author credit and start-up attribution check
├── LICENSE  NOTICE  CITATION.cff
│
├── database/
│   ├── jaitreya.db         # main site data (created by init_db.py)
│   ├── lab.db                # isolated lab data (created by init_db.py)
│   └── init_db.py            # schema and seed data for both databases
│
├── auth/        routes.py, security.py     # register / login / logout / account
├── products/    routes.py, models.py       # catalog, search, reviews
├── cart/        routes.py, service.py      # cart and wishlist
├── orders/      routes.py                  # checkout, order history and detail
├── admin/       routes.py                  # dashboard, product / order / user management
│
├── vulnerable/  login.py, search.py, filters.py, product_lookup.py,
│                xss.py, idor.py           # intentionally unsafe code
├── secure/      authentication.py, search.py, filters.py,
│                product_lookup.py, xss.py, idor.py   # the fixed counterparts
│
├── templates/   …                          # Jinja2 templates
├── static/      css/, js/, images/         # one stylesheet, one script, product photos
├── tests/       test_app.py, test_auth.py, test_products.py,
│                test_sandbox.py, test_security.py, helpers.py
└── docs/
    ├── exploitation_guide.md   # step-by-step reproduction of every payload
    ├── security_report.md      # vulnerable-vs-secure comparison and proof
    └── screenshots_guide.md    # checklist for the practical demonstration
```

Every file in `vulnerable/` has a matching file of the same name in `secure/`, with the same function
signatures, so the two can be read side by side.

## Database structure

Two independent SQLite files, opened through two independent connection helpers
(`database.get_main_db()` and `database.get_lab_db()`). The vulnerable code can only ever reach the lab data.

**`database/jaitreya.db`** (the real site): `users`, `categories`, `products`, `cart_items`, `wishlist`,
`orders`, `order_items` and `reviews`, with primary keys, foreign keys and `CHECK` constraints throughout
(see `database/init_db.py` for the full schema).

**`database/lab.db`** (isolated, disposable, dummy data only): `lab_users`, `lab_categories`, `lab_products`
(including one row flagged `is_hidden = 1`, used by the search, filter and lookup demos) and `lab_test_logs`
(category, route, mode, outcome and timestamp; see [Security logging](#security-logging)).

## Installation

### Windows (recommended: `run.bat`)

Follow the [Quick start](#quick-start-windows). Everything below is done for you automatically.

If you prefer to set things up by hand in PowerShell or Command Prompt:

```bat
:: 1. Open the project folder
cd Jaitreya

:: 2. Create and activate a virtual environment
py -3 -m venv venv
venv\Scripts\activate

:: 3. Install the dependencies
pip install -r requirements.txt

:: 4. Create and seed both databases (safe to re-run: it only seeds empty tables)
python database\init_db.py
```

> If PowerShell refuses to run `venv\Scripts\Activate.ps1`, use Command Prompt instead, or run
> `Set-ExecutionPolicy -Scope Process RemoteSigned` first.

### Linux and macOS (including Kali Linux)

```bash
# 1. Unzip and enter the project
cd Jaitreya

# 2. Create and activate a virtual environment
python3 -m venv venv
source venv/bin/activate

# 3. Install the dependencies
pip install -r requirements.txt

# 4. Create and seed both databases (safe to re-run: it only seeds empty tables
#    and never touches existing data without an explicit --reset flag)
python database/init_db.py
```

## Running the application

**Windows:** use `run.bat` (see the [Quick start](#quick-start-windows)).

**Linux / macOS:**

```bash
# Normal, secure mode (the real site); binds to 127.0.0.1:5000 by default
python app.py

# Vulnerable demo mode, for the SQL Injection / XSS / IDOR / CSRF walkthrough
SECURITY_MODE=vulnerable python app.py
```

**Windows, manual equivalent:**

```bat
:: Command Prompt
python app.py
set SECURITY_MODE=vulnerable && python app.py

:: PowerShell
python app.py
$env:SECURITY_MODE = "vulnerable"; python app.py
```

Open `http://127.0.0.1:5000/` in a browser. The server refuses to start in `vulnerable` mode on any host other
than `127.0.0.1` / `localhost` (`config.assert_safe_host`); do not override `HOST` to expose it.

Optional environment variables:

| Variable | Default | Purpose |
|---|---|---|
| `HOST` | `127.0.0.1` | Address to bind to |
| `PORT` | `5000` | Port to listen on |
| `SECRET_KEY` | built-in dev key | Set your own for anything beyond local testing |
| `SECURITY_MODE` | `secure` | `secure` or `vulnerable` |
| `SANDBOX_PERSIST` | `0` | Set to `1` to keep `sandbox.db` between vulnerable-mode runs |

To reset the lab database to a clean slate, run `python database/init_db.py --reset-lab`
(or `run.bat reset-lab`). To reset the main database, run `python database/init_db.py --reset-main`
(or `run.bat reset-main`); it asks you to type `YES` before deleting anything.

## Test accounts

All accounts are dummy, local-only accounts; they are never real credentials.

| Role | Username | Password |
|---|---|---|
| Customer | `jatin` | `Jatin@123` |
| Customer | `nandini` | `Nandini@123` |
| Admin | `admin` | `Admin@123` |

These accounts sign in to the **real** site (main database) through the always-secure login path, in either
`SECURITY_MODE`.

For the login SQL Injection demo, use the same plain usernames (`admin`, `jatin`, `nandini`) together with an
injection payload such as `admin' --`. See [Security modes](#security-modes-secure-vs-vulnerable).

## Security modes: secure vs. vulnerable

`SECURITY_MODE` is read once, at start-up, from the environment. There is no in-app switch. It affects exactly
the following things:

| Page | `secure` (default) | `vulnerable` |
|---|---|---|
| `/login` | Parameterized lookup; injection payloads are rejected | String-concatenated query on the sandbox `users` table; exploitable (`admin' --`) |
| `/login`, any other username | Always the real, secure check against `users` (main DB), unaffected by this setting | Same |
| `/products` (search / category filter) | The real main-catalog listing | Served from the lab catalog via the unsafe query builder |
| `/product/<id>` | The real main-catalog product page | Served from the lab catalog via the unsafe query builder |
| Search-results heading, review text | HTML-escaped | Rendered raw (XSS) |
| `/orders/<id>` ownership check | Enforced (403 if the order is not yours) | Skipped (IDOR) |
| "Write a review" form | CSRF token required | CSRF token not checked |

Everything else (homepage, cart, wishlist, checkout, order list and the entire admin dashboard) behaves
identically in both modes, because none of it is part of the designated vulnerability surfaces. Logging in as
the real `admin`, `jatin` or `nandini` accounts and using the site normally works the same in both modes;
`vulnerable` mode changes only what happens on the specific pages listed above.

## Sandbox mode (after the login bypass)

In `vulnerable` mode the app never works on the real shop database. At start-up, `sandbox.py` clones
`database/jaitreya.db` into `database/sandbox.db` (the real file is opened read-only), and every shop feature
then runs on that clone.

1. Start the app in vulnerable mode (`run.bat vulnerable` on Windows, or `SECURITY_MODE=vulnerable python app.py`).
2. Log in with `admin' --` and any password. You are redirected to the **home page** and signed in to the sandbox
   as `admin` (`jatin' --` signs you in as `jatin`, and `nandini' --` as `nandini`).
3. The site looks completely normal (there is no banner). Attack details and the executed query are shown on the
   hidden `/sandbox` page.
4. Do anything you like: edit products in the admin dashboard, place orders, change your profile, fill the cart.
   All of it is written to `sandbox.db` only.
5. Open `http://127.0.0.1:5000/sandbox` (type the URL; there is no link in the UI) for a table-by-table diff
   (rows added, modified and removed) and a SHA-256 proof that `jaitreya.db` is unchanged. **Reset sandbox**
   restores a fresh copy.
6. Start the app in secure mode again: the original data is exactly as before, and `/sandbox` returns 404.

The sandbox is re-cloned on every vulnerable start; set `SANDBOX_PERSIST=1` to keep it between runs.
Note that `/products` and `/product/<id>` in vulnerable mode still use the lab catalog (for the SQLi search,
filter and lookup demos).

## Vulnerability summary

Full reproduction steps: [`docs/exploitation_guide.md`](docs/exploitation_guide.md).
Full before-and-after comparison and proof: [`docs/security_report.md`](docs/security_report.md).

| # | Vulnerability | Where | Payload |
|---|---|---|---|
| 1 | SQL Injection: login | `vulnerable/login.py` | `admin' --` |
| 2 | SQL Injection: search | `vulnerable/search.py` | `x' OR '1'='1' --` |
| 3 | SQL Injection: category filter | `vulnerable/filters.py` | `x' OR '1'='1' --` |
| 4 | SQL Injection: product lookup | `vulnerable/product_lookup.py` | `51 --` |
| 5 | XSS: search and reviews | `vulnerable/xss.py` | `<script>alert('XSS')</script>` |
| 6 | IDOR: order detail | `vulnerable/idor.py` | View another dummy account's order ID |
| 7 | CSRF: review form | checked in `products/routes.py` | POST with no token |

### Security logging

Each of the seven demonstrations above writes one row to `lab_test_logs` in `database/lab.db`: the vulnerability
category, route, `SECURITY_MODE` and outcome (for example `bypass`, `rejected`, `success` or `no_match`).
Plaintext passwords, tokens and real customer data are never logged. To inspect the most recent entries
(requires the `sqlite3` command-line tool):

```bash
sqlite3 database/lab.db "select * from lab_test_logs order by id desc limit 20;"
```

Alternatively, open the hidden `/lab-logs` page while running in vulnerable mode.

### Prevention techniques used

- **SQL Injection:** parameterized queries (`?` placeholders) everywhere in `secure/` and throughout the real
  site's own code (`products/models.py`, `auth/`, `cart/`, `orders/`, `admin/`), with input validation
  (digit-only IDs) as a second layer for the product-lookup fix.
- **XSS:** output encoding (`markupsafe.escape`) before content is marked safe for the template.
- **IDOR:** explicit object-level ownership and role checks before any record is returned.
- **CSRF:** a per-session random token (`secrets.token_hex`), compared with `secrets.compare_digest`, required on
  every state-changing form.

## Testing

```bash
# Either runner works
python -m unittest discover -s tests -v     # no extra install needed
python -m pytest tests -v                   # pytest is listed in requirements.txt
```

On Windows you can simply run `run.bat test`.

**120 automated tests, all passing**, across five files:

| File | Covers |
|---|---|
| `tests/test_app.py` | App factory, seeded data, password hashing and database separation (9 tests) |
| `tests/test_products.py` | Homepage, search, filters, sorting, pagination, product detail and suggestions (46 tests) |
| `tests/test_auth.py` | Registration, login / logout, profile, cart persistence and merge, wishlist, checkout, orders, admin authorization and CRUD (26 tests) |
| `tests/test_sandbox.py` | Sandbox isolation and the hidden `/sandbox` and `/lab-logs` pages (11 tests) |
| `tests/test_security.py` | All four SQL Injection demos, XSS, IDOR and CSRF, covering both vulnerable and secure behaviour (28 tests) |

The full suite takes roughly one minute because password hashing (`scrypt`) is intentionally slow.

## Troubleshooting

| Problem | Solution |
|---|---|
| `run.bat` says **"Python 3 was not found"** | Install Python 3.10+ from [python.org](https://www.python.org/downloads/) and tick **"Add python.exe to PATH"**. Then run `run.bat` again. |
| The window closes immediately | Open Command Prompt in the project folder and run `run.bat`, so you can read the error message. |
| **"Installing dependencies failed"** | Check your internet connection (needed on the first run only) and try again. |
| **"Address already in use"** / port 5000 is busy | Close the other program, or use a different port: `set PORT=8000 && run.bat secure`. |
| **"Attribution check failed"** at start-up | `LICENSE`, `NOTICE`, `README.md` or `CITATION.cff` no longer credits the author. Restore the author credit (see [Author, license and attribution](#author-license-and-attribution)). |
| Vulnerable mode refuses to start | It only runs on `127.0.0.1` / `localhost`. Do not set `HOST` to anything else. |
| You want a completely fresh start | Delete the `venv` folder and the `database\*.db` files, then run `run.bat` again. |
| Browser does not open automatically | Open `http://127.0.0.1:5000/` manually. |

## Project limitations

- **No real payment integration.** Checkout is fully simulated end to end (address capture, stock deduction and
  order creation), but it takes no card or UPI details and contacts no payment gateway.
- **No Flask-WTF.** CSRF protection is implemented directly in `csrf.py` (session tokens via `secrets`), so the
  project has only two runtime dependencies (Flask and Werkzeug) and is simple to audit end to end. The behaviour,
  a required and validated per-session token on state-changing forms, is the same either way.
- **Admin user management is read-only** in this build (it lists registered users and their roles). Promoting or
  demoting a role, or deactivating an account, is not implemented.
- **No password-reset email.** "Forgot password?" on the login page links to a contact page; there is no working
  reset flow because this local demo sends no email.
- **The vulnerable-mode product pages hide "Add to Cart" on purpose.** In that mode `/products` and
  `/product/<id>` are sourced from the lab catalog, whose IDs form a separate id space from the real `products`
  table, so wiring "Add to Cart" through to the real cart would silently add the wrong item. Normal shopping
  should always be done in `secure` mode (the default).
- **CSRF is demonstrated on one form only** (the review form), to keep the vulnerable surface small, documented
  and reproducible. Every other form on the site requires a valid token in both `SECURITY_MODE` settings.
- **`run.bat` is Windows-only.** On Linux and macOS, follow the manual steps in [Installation](#installation).

## Conclusion and future scope

Jaitreya meets two goals at once: a genuinely usable, database-driven storefront, and four fully working,
documented SQL Injection demonstrations (plus XSS, IDOR and CSRF) that a student can trigger, explain, fix and
re-test. All of this happens through the site's ordinary pages, with no separate "Security Lab" anywhere in the
interface, and with the vulnerable code permanently confined to an isolated, disposable, dummy database.

Possible extensions include broken-access-control and SSRF demonstrations in the same style, a reporting view over
`lab_test_logs`, full admin user management, real email-based password reset, a payment-sandbox integration for a
more complete checkout demo, and a cross-platform launcher script for Linux and macOS.
