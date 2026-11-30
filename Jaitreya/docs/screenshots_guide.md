# Jaitreya — Screenshots Checklist

Use this as a checklist while preparing the practical demonstration or
the written report. Each item names the page, the mode it needs
(`SECURITY_MODE=secure` or `vulnerable`), and what should be visible.

## Normal e-commerce site (either mode, but secure is the real experience)

- [ ] Homepage — hero banner, categories, the five product sections
- [ ] `/products` — a full listing with the sidebar, sort/price filters
- [ ] `/products?category=mobiles` — category filtering in action
- [ ] `/products?q=headphones` — search results, and the live suggestion
      dropdown while typing
- [ ] A product detail page — gallery, price, stock, reviews, "write a
      review" form
- [ ] `/register` and `/login`
- [ ] Cart page with more than one item, quantities editable
- [ ] Wishlist page with "Move to cart"
- [ ] Checkout page (summary + address form) and the resulting order
      confirmation page
- [ ] `/orders` order history
- [ ] Admin dashboard (`/admin/`) — stats, low stock, recent orders
- [ ] Admin products list and the add/edit product form
- [ ] Admin orders list with a status change
- [ ] A phone-width screenshot (375–390px) of the homepage and the product
      listing, to show the responsive layout

## SQL Injection — Login (`vulnerable` then `secure`)

- [ ] `/login`, username `admin' --`, any password → home page, logged in as admin
      and the raw SQL query box
- [ ] Same payload with `SECURITY_MODE=secure` → "FAILED" message

## SQL Injection — Search (`vulnerable` then `secure`)

- [ ] `/products?q=zzz_no_such_product` → "No products found"
- [ ] `/products?q=zzz_no_such_product' OR '1'='1' --` → "Unlisted
      Prototype Gadget" appears among 51 results
- [ ] Same payload with `SECURITY_MODE=secure` → "No products found"

## SQL Injection — Category filter (`vulnerable` then `secure`)

- [ ] `/products?category=zzz' OR '1'='1' --` → hidden product appears
- [ ] Same URL with `SECURITY_MODE=secure` → no results

## SQL Injection — Product lookup (`vulnerable` then `secure`)

- [ ] `/product/51` → 404 (hidden by normal filtering)
- [ ] `/product/51 --` → hidden product page loads
- [ ] Same URL with `SECURITY_MODE=secure` → 404

## XSS (`vulnerable` then `secure`)

- [ ] `/products?q=<script>alert('XSS')</script>` → alert box fires
- [ ] A review containing `<img src=x onerror=alert('XSS')>` rendering as
      a broken-image script trigger
- [ ] Both of the above repeated with `SECURITY_MODE=secure`, showing the
      literal escaped text instead

## IDOR (`vulnerable` then `secure`)

- [ ] Logged in as jatin, opening nandini's `/orders/<id>` → order visible
- [ ] Same URL with `SECURITY_MODE=secure` → 403 page

## CSRF (`vulnerable` then `secure`)

- [ ] A terminal/curl screenshot of the forged review POST succeeding
      without a token (`vulnerable`)
- [ ] The same request rejected with 400 (`secure`)

## Logs and tests

- [ ] `sqlite3 database/lab.db "select * from lab_test_logs order by id
      desc limit 15;"` output
- [ ] Terminal output of `python -m unittest discover -s tests -v` (or
      `pytest tests -v`) showing all tests passing
