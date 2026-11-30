# Jaitreya - Copyright (c) 2026 Jatin Singh Kushwaha. MIT License (see LICENSE). Do not remove this notice.
"""Create and seed Jaitreya databases (dummy data only).

Usage (from project root):
    python database/init_db.py                 # create + seed whatever is missing/empty
    python database/init_db.py --reset-lab     # rebuild disposable lab.db
    python database/init_db.py --reset-main    # asks for confirmation first
"""
import hashlib
import os
import sqlite3
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import config  # noqa: E402
from werkzeug.security import generate_password_hash  # noqa: E402

MAIN_SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    full_name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    username TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'customer' CHECK (role IN ('customer','admin')),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS categories (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    slug TEXT NOT NULL UNIQUE
);
CREATE TABLE IF NOT EXISTS products (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    category_id INTEGER NOT NULL REFERENCES categories(id),
    price REAL NOT NULL CHECK (price > 0),
    discount_percent INTEGER NOT NULL DEFAULT 0 CHECK (discount_percent BETWEEN 0 AND 90),
    stock INTEGER NOT NULL DEFAULT 0 CHECK (stock >= 0),
    rating REAL NOT NULL DEFAULT 4.0 CHECK (rating BETWEEN 0 AND 5),
    image TEXT NOT NULL DEFAULT 'placeholder.svg',
    section TEXT NOT NULL DEFAULT 'recommended',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS cart_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE CASCADE,
    quantity INTEGER NOT NULL DEFAULT 1 CHECK (quantity > 0),
    UNIQUE (user_id, product_id)
);
CREATE TABLE IF NOT EXISTS wishlist (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE CASCADE,
    UNIQUE (user_id, product_id)
);
CREATE TABLE IF NOT EXISTS orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    order_code TEXT NOT NULL UNIQUE,
    user_id INTEGER NOT NULL REFERENCES users(id),
    total REAL NOT NULL CHECK (total >= 0),
    status TEXT NOT NULL DEFAULT 'Placed'
        CHECK (status IN ('Placed','Packed','Shipped','Delivered','Cancelled')),
    address TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS order_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
    product_id INTEGER NOT NULL REFERENCES products(id),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price REAL NOT NULL CHECK (unit_price >= 0)
);
CREATE TABLE IF NOT EXISTS reviews (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE CASCADE,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    rating INTEGER NOT NULL CHECK (rating BETWEEN 1 AND 5),
    comment TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
"""

LAB_SCHEMA = """
CREATE TABLE IF NOT EXISTS lab_users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE,
    email TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,   -- sha256 of a DUMMY password (lab only)
    role TEXT NOT NULL DEFAULT 'customer'
);
CREATE TABLE IF NOT EXISTS lab_categories (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    slug TEXT NOT NULL UNIQUE
);
CREATE TABLE IF NOT EXISTS lab_products (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    category_id INTEGER NOT NULL REFERENCES lab_categories(id),
    price REAL NOT NULL CHECK (price > 0),
    stock INTEGER NOT NULL DEFAULT 0,
    discount_percent INTEGER NOT NULL DEFAULT 0,
    rating REAL NOT NULL DEFAULT 4.0,
    is_hidden INTEGER NOT NULL DEFAULT 0   -- dummy "unlisted" rows for the demos
);
CREATE TABLE IF NOT EXISTS lab_test_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    category TEXT NOT NULL,
    route TEXT NOT NULL,
    mode TEXT NOT NULL,
    outcome TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
"""

CATEGORIES = ["Electronics", "Mobiles", "Fashion", "Home & Kitchen", "Beauty",
              "Sports", "Books", "Accessories", "Computers", "Lifestyle"]

MAX_PRODUCTS_PER_CATEGORY = 5   # Jaitreya keeps the catalogue small on purpose

# (name, category, price, discount%, stock, rating, section)  -- the 50 real Jaitreya products,
# 5 per category, in category order so product ids 1..50 match static/images/products/<id>-*.
PRODUCTS = [
    ("Canon Mirrorless EOS R50 Camera", "Electronics", 66999, 6, 9, 4.9, "bestseller"),
    ("JBL PartyBox 710 800W Bluetooth Party Speaker", "Electronics", 59999, 0, 0, 4.8, "deals"),
    ("DJI Osmo Action 5 Pro", "Electronics", 37999, 7, 24, 4.8, "recommended"),
    ("Sony BRAVIA Theater Bar 5 Wireless Soundbar", "Electronics", 30000, 9, 7, 4.8, "new"),
    ("Bose SoundLink Max Portable Bluetooth Speaker", "Electronics", 32999, 13, 20, 4.8, "trending"),
    ("Samsung Galaxy S26 Ultra", "Mobiles", 149999, 12, 32, 4.9, "trending"),
    ("Apple iPhone 17 Pro Max", "Mobiles", 144900, 6, 11, 4.7, "recommended"),
    ("Google Pixel 11 Pro XL", "Mobiles", 134999, 10, 9, 4.7, "new"),
    ("Vivo X300 Pro", "Mobiles", 119999, 14, 24, 4.7, "trending"),
    ("OPPO Find X9 Pro", "Mobiles", 109999, 0, 11, 4.7, "bestseller"),
    ("Nike Air Force 1 '07 Men's", "Fashion", 10995, 0, 27, 4.7, "trending"),
    ("Women's Puma Deviate NITRO 4 Running Shoes", "Fashion", 16999, 2, 6, 5.0, "bestseller"),
    ("Van Heusen Orange Cotton Regular Fit Checks Shirt", "Fashion", 1550, 6, 40, 4.7, "new"),
    ("Biba Women Printed Straight Kurta", "Fashion", 1450, 9, 19, 4.9, "trending"),
    ("Sunglasses Ray-Ban RB3751", "Fashion", 18990, 0, 13, 4.9, "new"),
    ("Hawkins Contura Pressure Cooker", "Home & Kitchen", 1595, 0, 29, 4.8, "recommended"),
    ("Milton Thermosteel Flask", "Home & Kitchen", 1199, 0, 56, 4.8, "bestseller"),
    ("Eureka Forbes Supervac", "Home & Kitchen", 6499, 0, 41, 4.8, "new"),
    ("Modern Decorative Table Lamp", "Home & Kitchen", 1899, 8, 21, 4.8, "bestseller"),
    ("Foldable Clothes Drying Stand", "Home & Kitchen", 1499, 4, 36, 4.7, "recommended"),
    ("Lakme 9to5 HyaGloss Powerplump Lip Oil", "Beauty", 755, 8, 25, 4.8, "trending"),
    ("Minimalist 10% Niacinamide Face Serum", "Beauty", 499, 0, 65, 4.8, "bestseller"),
    ("L'Oreal Paris Extraordinary Oil Hair Serum", "Beauty", 194, 0, 3, 4.8, "recommended"),
    ("Maybelline New York Super Stay Lumi Matte Liquid Foundation", "Beauty", 389, 10, 21, 4.9, "trending"),
    ("Lakme 9to5 Primer + Matte Lip", "Beauty", 325, 0, 2, 5.0, "bestseller"),
    ("Yonex Astrox Lite 43i Strung Badminton Racquet", "Sports", 1999, 3, 24, 4.8, "trending"),
    ("Strauss Standard Fabric Resistance Bands Hip Band", "Sports", 249, 0, 26, 4.7, "recommended"),
    ("Boldfit Skipping Rope For Men Women & Children", "Sports", 399, 0, 24, 5.0, "new"),
    ("Speedo Futura Classic Goggles", "Sports", 1399, 0, 17, 4.8, "trending"),
    ("Boldfit Yoga Mat", "Sports", 498, 0, 7, 4.7, "deals"),
    ("Atomic Habits", "Books", 550, 13, 12, 4.7, "trending"),
    ("The Spanish Love Deception", "Books", 250, 11, 3, 4.8, "deals"),
    ("Half Girlfriend (Movie Tie-in Edition)", "Books", 396, 13, 5, 4.9, "trending"),
    ("Hacking Essentials - The Beginner's Guide To Ethical Hacking…", "Books", 599, 7, 31, 4.9, "new"),
    ("Kali Linux, Ethical Hacking And Pen Testing For Beginners", "Books", 1470, 0, 4, 5.0, "bestseller"),
    ("Zevarna 8-Piece Women’s Fashion Jewelry hamper & Hair Access…", "Accessories", 320, 5, 32, 4.8, "trending"),
    ("Hades Classic Black Thick Bracelet", "Accessories", 799, 0, 6, 4.9, "bestseller"),
    ("VEMILIO Double Hole Artificial Leather Waist Belt for Men & …", "Accessories", 299, 0, 2, 4.2, "deals"),
    ("Boys Qiroko Set Of 2 Men Stainless Steel Finger Rings by Myn…", "Accessories", 449, 0, 4, 4.7, "new"),
    ("Boldfit Balaclava Face Mask Cycling/Bike Riding Mask Pack of…", "Accessories", 225, 0, 35, 4.8, "recommended"),
    ("HP 15-fd0006TU Intel Core i3 13th Gen", "Computers", 58990, 8, 9, 4.7, "bestseller"),
    ("Samsung Galaxy Book4 15.6\" Full HD Screen Intel Core i5 1335…", "Computers", 69999, 5, 4, 4.8, "deals"),
    ("Lenovo Smartchoice LOQ 12th Gen Intel Core i5-12450HX 15.6\" …", "Computers", 112999, 5, 5, 4.8, "recommended"),
    ("Ant Esports Crystal Neo Mini ARGB M-ATX Case", "Computers", 3999, 0, 23, 4.8, "trending"),
    ("Samsung Odyssey G5 2K Curved Gaming MonitorQHD", "Computers", 22500, 5, 11, 4.9, "recommended"),
    ("Solara Insulated Water Bottle Travel", "Lifestyle", 1479, 3, 16, 4.8, "bestseller"),
    ("Urban Tribe Laptop Backpack", "Lifestyle", 2099, 5, 21, 4.6, "deals"),
    ("Marshall Emberton III Portable Bluetooth Speaker", "Lifestyle", 17999, 0, 4, 4.7, "new"),
    ("boAt Nirvana Ion ANC Pro", "Lifestyle", 2299, 0, 16, 4.8, "deals"),
    ("IKEA BRUNBÅGE LED work lamp", "Lifestyle", 1990, 0, 6, 4.7, "new"),
]

DESCRIPTIONS = {
    "Canon Mirrorless EOS R50 Camera": "Mirrorless camera with a 24.2MP APS-C sensor, 4K video recording, interchangeable lenses and excellent autofocus for photography and content creation.",
    "JBL PartyBox 710 800W Bluetooth Party Speaker": "Powerful 800W party speaker with dynamic lighting effects, powerful bass, Bluetooth connectivity and an exciting karaoke experience.",
    "DJI Osmo Action 5 Pro": "Advanced action camera with 4K recording, excellent image stabilization, waterproof construction and dual OLED touchscreens for travel and adventure videos.",
    "Sony BRAVIA Theater Bar 5 Wireless Soundbar": "Premium wireless soundbar with Dolby Atmos support, immersive surround sound and enhanced dialogue for movies, music and television.",
    "Bose SoundLink Max Portable Bluetooth Speaker": "High-quality portable Bluetooth speaker with powerful stereo sound, deep bass, premium build and convenient portable design.",
    "Samsung Galaxy S26 Ultra": "200MP quad-camera system, Snapdragon flagship processor, 6.9-inch Dynamic AMOLED 2X display, S Pen support and Galaxy AI features. Ideal for photography and productivity.",
    "Apple iPhone 17 Pro Max": "A19 Pro chip, advanced 48MP camera system, Super Retina XDR display and premium video recording capabilities. Perfect for creators and Apple ecosystem users.",
    "Google Pixel 11 Pro XL": "Google Tensor G6 processor, advanced computational photography, premium OLED display and intelligent Gemini features. Excellent for users who love photography and clean Android.",
    "Vivo X300 Pro": "MediaTek Dimensity 9500, advanced ZEISS camera system, 200MP telephoto photography, AMOLED display and fast charging. Great for portrait and zoom photography.",
    "OPPO Find X9 Pro": "Dimensity 9500 processor, Hasselblad camera experience, 200MP telephoto camera, premium AMOLED display and large battery. Suitable for photography and everyday flagship use.",
    "Nike Air Force 1 '07 Men's": "Classic leather sneakers with iconic low-top styling, cushioned Air sole and versatile everyday design.",
    "Women's Puma Deviate NITRO 4 Running Shoes": "Advanced running shoes with responsive cushioning, lightweight construction and performance-focused design.",
    "Van Heusen Orange Cotton Regular Fit Checks Shirt": "Cotton checked shirt with a comfortable fit, stylish pattern and versatile look for casual and semi-formal occasions.",
    "Biba Women Printed Straight Kurta": "Beautiful printed straight kurta with traditional styling, comfortable fabric and an elegant everyday ethnic look.",
    "Sunglasses Ray-Ban RB3751": "Premium sunglasses with fashionable frames, sophisticated styling and UV-protective lenses.",
    "Hawkins Contura Pressure Cooker": "3-litre hard-anodised cooker for everyday Indian cooking.",
    "Milton Thermosteel Flask": "Insulated stainless-steel bottle for keeping beverages hot or cold.",
    "Eureka Forbes Supervac": "Vacuum cleaner for removing dust and dirt from floors and upholstery.",
    "Modern Decorative Table Lamp": "Stylish ambient lamp for bedrooms, study tables and living rooms.",
    "Foldable Clothes Drying Stand": "Space-saving drying rack for clothes, towels and household laundry.",
    "Lakme 9to5 HyaGloss Powerplump Lip Oil": "Hydrating lip oil for glossy, moisturised-looking lips.",
    "Minimalist 10% Niacinamide Face Serum": "Niacinamide-based face serum for an everyday skincare routine.",
    "L'Oreal Paris Extraordinary Oil Hair Serum": "Hair serum for smoother-looking hair and added shine.",
    "Maybelline New York Super Stay Lumi Matte Liquid Foundation": "Liquid foundation for a polished base makeup look.",
    "Lakme 9to5 Primer + Matte Lip": "Matte lipstick for everyday and occasion makeup.",
    "Yonex Astrox Lite 43i Strung Badminton Racquet": "Lightweight strung badminton racket for recreational and beginner players.",
    "Strauss Standard Fabric Resistance Bands Hip Band": "Fabric resistance band for stretching, mobility and lower-body exercises.",
    "Boldfit Skipping Rope For Men Women & Children": "Skipping rope for cardio, endurance and daily fitness routines.",
    "Speedo Futura Classic Goggles": "Swimming goggles with a comfortable fit for pool sessions.",
    "Boldfit Yoga Mat": "Exercise mat for yoga, stretching and floor workouts.",
    "Atomic Habits": "A practical guide to building good habits and breaking bad ones through small, consistent daily improvements.",
    "The Spanish Love Deception": "A fake-dating romance in which two colleagues pretend to be a couple, leading to unexpected feelings.",
    "Half Girlfriend (Movie Tie-in Edition)": "A relationship story about two people from different backgrounds trying to understand what they mean to each other.",
    "Hacking Essentials - The Beginner's Guide To Ethical Hacking…": "An introductory guide to ethical hacking and penetration testing concepts, useful for readers starting in cybersecurity.",
    "Kali Linux, Ethical Hacking And Pen Testing For Beginners": "Introduces Kali Linux and penetration-testing concepts for learning security assessment in authorized lab environments.",
    "Zevarna 8-Piece Women’s Fashion Jewelry hamper & Hair Access…": "A gift-style collection featuring a pendant chain, charm bracelet, earrings and hair accessories.",
    "Hades Classic Black Thick Bracelet": "A bold black bracelet that adds a stylish touch to casual and streetwear outfits.",
    "VEMILIO Double Hole Artificial Leather Waist Belt for Men & …": "An adjustable artificial-leather belt with eyelet detailing for jeans and casual outfits.",
    "Boys Qiroko Set Of 2 Men Stainless Steel Finger Rings by Myn…": "A two-piece stainless-steel ring set for everyday styling and casual looks.",
    "Boldfit Balaclava Face Mask Cycling/Bike Riding Mask Pack of…": "A face-covering balaclava designed for cycling and bike riding.",
    "HP 15-fd0006TU Intel Core i3 13th Gen": "A laptop for students, office work, browsing, online classes and everyday productivity.",
    "Samsung Galaxy Book4 15.6\" Full HD Screen Intel Core i5 1335…": "A laptop with a Full HD display and Intel Core i5 processor, suitable for productivity and entertainment.",
    "Lenovo Smartchoice LOQ 12th Gen Intel Core i5-12450HX 15.6\" …": "A gaming laptop designed for demanding applications, gaming and performance-focused workloads.",
    "Ant Esports Crystal Neo Mini ARGB M-ATX Case": "Compact gaming cabinet with an attractive ARGB design for smaller desktop builds.",
    "Samsung Odyssey G5 2K Curved Gaming MonitorQHD": "Samsung Odyssey G5 curved QHD gaming display for immersive gaming and entertainment.",
    "Solara Insulated Water Bottle Travel": "An insulated water bottle for carrying beverages during travel, office hours, gym sessions and outdoor activities.",
    "Urban Tribe Laptop Backpack": "A practical backpack for carrying laptops, books and everyday essentials to college, work or while travelling.",
    "Marshall Emberton III Portable Bluetooth Speaker": "A portable Bluetooth speaker designed for music listening at home, outdoors and during travel.",
    "boAt Nirvana Ion ANC Pro": "Wireless earbuds with active noise cancellation for music, calls, commuting and entertainment.",
    "IKEA BRUNBÅGE LED work lamp": "An adjustable LED work lamp for reading, studying and creating a comfortable desk setup.",
}


def _check_catalogue_size():
    counts = {}
    for _n, cat, *_rest in PRODUCTS:
        counts[cat] = counts.get(cat, 0) + 1
    too_many = {c: n for c, n in counts.items() if n > MAX_PRODUCTS_PER_CATEGORY}
    assert not too_many, f"More than {MAX_PRODUCTS_PER_CATEGORY} products in: {too_many}"


_check_catalogue_size()

DUMMY_USERS = [  # (full_name, email, username, password, role) -- DUMMY ONLY
    ("Site Admin", "admin@jaitreya.com", "admin", "Admin@123", "admin"),
    ("Jatin Singh Kushwaha", "jatin@jaitreya.com", "jatin", "Jatin@123", "customer"),
    ("Nandini", "nandini@jaitreya.com", "nandini", "Nandini@123", "customer"),
]

LAB_USERS = [  # DUMMY lab-only accounts
    ("lab_admin", "lab_admin@lab.local", "LabAdmin@123", "admin"),
    ("lab_jatin", "lab_jatin@lab.local", "LabJatin@123", "customer"),
    ("lab_nandini", "lab_nandini@lab.local", "LabNandini@123", "customer"),
]


REVIEWS = [  # (product name, username, rating, comment) -- DUMMY text only
    ("Canon Mirrorless EOS R50 Camera", "jatin", 5, "Sharp photos and the autofocus is quick."),
    ("Bose SoundLink Max Portable Bluetooth Speaker", "nandini", 4, "Rich sound and the battery lasts all day."),
    ("Samsung Galaxy S26 Ultra", "jatin", 5, "Smooth performance and a superb screen."),
    ("Apple iPhone 17 Pro Max", "nandini", 4, "Great camera, a little heavy to hold."),
    ("Van Heusen Orange Cotton Regular Fit Checks Shirt", "nandini", 5, "Soft fabric and true to size."),
    ("Women's Puma Deviate NITRO 4 Running Shoes", "jatin", 4, "Light and comfortable for daily runs."),
    ("Hawkins Contura Pressure Cooker", "jatin", 5, "Cooks evenly and is easy to clean."),
    ("Boldfit Yoga Mat", "nandini", 4, "Good grip and the right thickness."),
    ("Atomic Habits", "jatin", 5, "Practical ideas that are easy to apply."),
    ("Kali Linux, Ethical Hacking And Pen Testing For Beginners", "nandini", 5, "Clear explanations. Useful for security students."),
    ("HP 15-fd0006TU Intel Core i3 13th Gen", "jatin", 4, "Fast enough for study and office work."),
    ("Samsung Galaxy Book4 15.6\" Full HD Screen Intel Core i5 1335\u2026", "nandini", 5, "Light, fast and the battery lasts a full day."),
]


def slugify(name):
    return name.lower().replace("&", "and").replace(" ", "-")


def _count(conn, table):
    return conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]


def init_main(path=None):
    path = path or config.MAIN_DB
    conn = sqlite3.connect(path)
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript(MAIN_SCHEMA)
    if _count(conn, "categories") == 0:
        conn.executemany("INSERT INTO categories(name, slug) VALUES (?,?)",
                         [(c, slugify(c)) for c in CATEGORIES])
    if _count(conn, "users") == 0:
        conn.executemany(
            "INSERT INTO users(full_name,email,username,password_hash,role) VALUES (?,?,?,?,?)",
            [(n, e, u, generate_password_hash(p), r) for n, e, u, p, r in DUMMY_USERS])
    if _count(conn, "products") == 0:
        cat_ids = {r[1]: r[0] for r in conn.execute("SELECT id, name FROM categories")}
        conn.executemany(
            "INSERT INTO products(name,description,category_id,price,discount_percent,stock,rating,section)"
            " VALUES (?,?,?,?,?,?,?,?)",
            [(n, DESCRIPTIONS.get(n) or f"{n}. Quality product from the Jaitreya {c} range.", cat_ids[c], p, d, s, r, sec)
             for n, c, p, d, s, r, sec in PRODUCTS])
    if _count(conn, "reviews") == 0:
        uid = {r[1]: r[0] for r in conn.execute("SELECT id, username FROM users")}
        pid = {r[1]: r[0] for r in conn.execute("SELECT id, name FROM products")}
        conn.executemany(
            "INSERT INTO reviews(product_id,user_id,rating,comment) VALUES (?,?,?,?)",
            [(pid[n], uid[u], rt, cm) for n, u, rt, cm in REVIEWS if n in pid and u in uid])
    conn.commit()
    conn.close()


def init_lab(path=None, reset=False):
    path = path or config.LAB_DB
    if reset and os.path.exists(path):
        os.remove(path)
    conn = sqlite3.connect(path)
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript(LAB_SCHEMA)
    if _count(conn, "lab_categories") == 0:
        conn.executemany("INSERT INTO lab_categories(name, slug) VALUES (?,?)",
                         [(c, slugify(c)) for c in CATEGORIES])
    if _count(conn, "lab_users") == 0:
        conn.executemany(
            "INSERT INTO lab_users(username,email,password_hash,role) VALUES (?,?,?,?)",
            [(u, e, hashlib.sha256(p.encode()).hexdigest(), r) for u, e, p, r in LAB_USERS])
    if _count(conn, "lab_products") == 0:
        cat_ids = {r[1]: r[0] for r in conn.execute("SELECT id, name FROM lab_categories")}
        rows = [(n, DESCRIPTIONS.get(n) or f"{n} (lab copy).", cat_ids[c], p, s, d, r, 0)
                for n, c, p, d, s, r, sec in PRODUCTS]
        rows.append(("Unlisted Prototype Gadget", "Dummy hidden lab row.", cat_ids["Electronics"], 99999, 1, 0, 4.0, 1))
        conn.executemany(
            "INSERT INTO lab_products(name,description,category_id,price,stock,discount_percent,rating,is_hidden)"
            " VALUES (?,?,?,?,?,?,?,?)", rows)
    conn.commit()
    conn.close()


if __name__ == "__main__":
    args = sys.argv[1:]
    if "--reset-main" in args:
        if input("This DELETES jaitreya.db. Type YES to confirm: ").strip() != "YES":
            print("Aborted; main database untouched.")
            sys.exit(1)
        if os.path.exists(config.MAIN_DB):
            os.remove(config.MAIN_DB)
    init_main()
    init_lab(reset="--reset-lab" in args)
    print(f"Main DB: {config.MAIN_DB}\nLab DB : {config.LAB_DB}\nDone.")
