# Jaitreya — Security Report

## Purpose

This report documents the web application vulnerabilities intentionally
introduced into Jaitreya for security testing, the
secure fix for each one, and the test that proves both — that the
vulnerable implementation is exploitable and that the secure implementation
rejects the exact same input. Step-by-step reproduction is in
[`exploitation_guide.md`](exploitation_guide.md). Every claim below is
backed by an automated test in `tests/test_security.py`, which was run as
part of this build (`python -m pytest tests/test_security.py -v`, or
`python -m unittest tests.test_security -v`).

## How the comparison is kept controlled

Every vulnerable/secure pair in this project operates on the **isolated lab
database** (`database/lab.db`) with seeded dummy accounts and sample
products, never on real customer or administrator data. A single
environment variable, `SECURITY_MODE`, switches the running application
between the two implementations for the four SQL Injection points and the
XSS rendering points; the IDOR and CSRF checks switch the same way on the
real (but still entirely dummy) account data. There is no page, menu or
button in the website for this switch — see `config.py` and the module
docstrings in `vulnerable/` and `secure/` for exactly where it is read.

---

## 1. SQL Injection — Login

| | |
|---|---|
| Affected route | `POST /login` (username field) |
| Vulnerable file | `vulnerable/login.py` |
| Secure file | `secure/authentication.py` (`authenticate_lab`) |
| Root cause | Username concatenated into the SQL string |
| Test | `payload admin' --` |

**Vulnerable implementation.** String concatenation:
```python
query = ("SELECT * FROM users WHERE username = '" + username +
          "' AND password_hash = '" + pw_hash + "'")
```
**Result:** `admin' --` as the username, any password, returns the
`admin` row — the trailing password check is commented out.

**Secure implementation.** Parameter binding:
```python
db.execute("SELECT * FROM users WHERE username = ?", (username,))
```
**Result:** the same payload matches no row — SQLite treats the entire
string, `--` included, as literal data to compare against a username.

**Test outcome:** vulnerable → bypass succeeds; secure → rejected. ✅ both
proven in `TestSqliLogin`.

---

## 2. SQL Injection — Product Search

| | |
|---|---|
| Affected route | `GET /products?q=...` |
| Vulnerable file | `vulnerable/search.py` |
| Secure file | `secure/search.py` |
| Root cause | Search term concatenated into a `LIKE` clause |
| Test | `payload zzz_no_such_product' OR '1'='1' --` |

**Vulnerable implementation:**
```python
query = _SELECT + f"WHERE lp.name LIKE '%{q}%' AND lp.is_hidden = 0"
```
**Result:** the payload turns the `WHERE` clause permanently true and
comments out the hidden-item filter — all 51 lab products are returned,
including the one row flagged `is_hidden = 1`.

**Secure implementation:**
```python
query = _SELECT + "WHERE lp.name LIKE ? ESCAPE '\\' AND lp.is_hidden = 0"
db.execute(query, (like_pattern,))
```
**Result:** zero rows — the payload is just a literal (and very specific)
string to search for, which matches nothing.

**Test outcome:** vulnerable → hidden product leaks; secure → no leak,
no crash on a lone apostrophe either. ✅ `TestSqliSearchAndFilter`.

---

## 3. SQL Injection — Category Filter

| | |
|---|---|
| Affected route | `GET /products?category=...` |
| Vulnerable file | `vulnerable/filters.py` |
| Secure file | `secure/filters.py` |
| Root cause | Category slug concatenated into the `WHERE` clause |
| Test | `payload zzz' OR '1'='1' --` |

Same shape of bug and fix as #2, applied to the category slug instead of
the search term. Vulnerable mode returns all lab products (including the
hidden one) for a slug that does not exist; secure mode returns zero rows.
✅ `TestSqliSearchAndFilter`.

---

## 4. SQL Injection — Product Lookup

| | |
|---|---|
| Affected route | `GET /product/<id>` |
| Vulnerable file | `vulnerable/product_lookup.py` |
| Secure file | `secure/product_lookup.py` |
| Root cause | Id concatenated into a **numeric** SQL context (no quotes) |
| Test | `payload 51 --` (hidden lab product id = 51) |

**Vulnerable implementation:**
```python
query = _SELECT + f"WHERE lp.id = {pid_raw} AND lp.is_hidden = 0"
```
**Result:** `/product/51 --` returns the hidden "Unlisted Prototype
Gadget"; the normal `/product/51` 404s.

**Secure implementation:** input validation *before* any query:
```python
if not text.isdigit():
    return None, ("input rejected: not a plain integer", (pid_raw,))
db.execute(query, (int(text),))
```
**Result:** `/product/51 --` 404s immediately; `/product/51` is still
correctly rejected because it is hidden, and `/product/1` works normally.

**Test outcome:** ✅ `TestSqliProductLookup`.

---

## 5. Cross-Site Scripting (XSS)

| | |
|---|---|
| Affected surfaces | Search-results heading (`/products?q=`), review text (`/product/<id>`) |
| Vulnerable file | `vulnerable/xss.py` |
| Secure file | `secure/xss.py` |
| Root cause | User text written into HTML without encoding |
| Test payload | `<script>alert('XSS')</script>` |

**Vulnerable:** `Markup(text)` — marks the raw string as "safe", so Jinja
emits it unescaped and the browser parses the tag.

**Secure:** `Markup(escape(text))` — `<`, `>`, `&`, quotes are converted to
entities (`&lt;`, `&gt;`, ...) before being marked safe, so the browser
renders visible text, never markup.

**Test outcome:** vulnerable → raw `<script>` tag present in the HTTP
response body for both the search heading and a review comment; secure →
only the escaped form (`&lt;script&gt;`) appears, for both. ✅ `TestXss`.

---

## 6. Insecure Direct Object Reference (IDOR)

| | |
|---|---|
| Affected route | `GET /orders/<id>` |
| Vulnerable file | `vulnerable/idor.py` |
| Secure file | `secure/idor.py` |
| Root cause | No check that the logged-in viewer owns the order |
| Test accounts | `jatin`, `nandini` (dummy customers) |

**Vulnerable:** `authorize()` always returns `True` — any logged-in account
can view any order by id.

**Secure:** `authorize()` returns `True` only if `viewer.id ==
order.user_id` or the viewer is an admin; otherwise the route responds
**403**.

**Test outcome:** vulnerable → jatin can open nandini's order and see its
address/items/total; secure → **403 Forbidden** for the same request;
admins can always view any order in both modes. ✅ `TestIdor`.

---

## 7. Cross-Site Request Forgery (CSRF)

| | |
|---|---|
| Affected form | "Write a review" (`POST /product/<id>/review`) |
| Check | `csrf.py` (`validate_csrf`), applied conditionally in `products/routes.py` |
| Root cause (when off) | No verification that the POST carries the session's CSRF token |

**Vulnerable:** the check is skipped entirely — any POST with a valid
session cookie succeeds, including one a browser would send automatically
from a forged third-party page.

**Secure:** the POST must include a `csrf_token` field matching the one
minted for that session (`secrets.token_hex(24)`, compared with
`secrets.compare_digest`); a missing or wrong token gets **400 Bad
Request**.

**Test outcome:** vulnerable → review saved with no token; secure → 400
without a token, 302 (success) with the correct one; login is still
required in both modes. ✅ `TestCsrf`.

Every other state-changing form in Jaitreya (checkout, profile update,
registration, login, admin product/category/order actions) requires this
same token unconditionally, in both `SECURITY_MODE` settings — the review
form is the one deliberate exception, used here as the single, documented
demonstration surface.

---

## Logging

Every vulnerable/secure code path above writes one row to
`lab_test_logs` (`database/lab.db`) — category, route, mode, and outcome
only. No plaintext password, token, or real customer data is ever logged.
Inspect it with:
```bash
sqlite3 database/lab.db "select * from lab_test_logs order by id desc limit 20;"
```

## Summary table

| # | Vulnerability | Vulnerable result | Secure result |
|---|---|---|---|
| 1 | SQL Injection — Login | Auth bypass | Rejected |
| 2 | SQL Injection — Search | Hidden item leaked | No leak |
| 3 | SQL Injection — Category filter | Hidden item leaked | No leak |
| 4 | SQL Injection — Product lookup | Hidden item leaked | 404 |
| 5 | XSS — search & reviews | Script executes | Escaped text shown |
| 6 | IDOR — order detail | Cross-account read | 403 Forbidden |
| 7 | CSRF — review form | Forged POST accepted | 400 Bad Request |

Every row above is exercised twice in `tests/test_security.py` (once per
mode) and all 29 of those tests pass, alongside 77 further tests covering
the rest of the site (106 tests total; see the README's "Testing" section
for the exact command and the full breakdown).
