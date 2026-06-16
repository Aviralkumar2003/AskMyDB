import random
import os
from datetime import datetime, timedelta
from faker import Faker

fake = Faker()
Faker.seed(42)
random.seed(42)

def generate_sql():
    schema = []
    seed = []
    
    # helper for insert
    def mk_insert(table, cols, rows):
        if not rows: return
        cols_str = ', '.join(cols)
        seed.append(f"-- Seeding {table}")
        
        # Batching inserts to avoid huge statements, but doing single batch for small ones
        batch_size = 100
        for i in range(0, len(rows), batch_size):
            batch = rows[i:i+batch_size]
            values_str = ',\n'.join(['(' + ', '.join(r) + ')' for r in batch])
            seed.append(f"INSERT INTO {table} ({cols_str}) VALUES\n{values_str};")
        seed.append("")

    def escape_str(s):
        if s is None: return "NULL"
        return "'" + str(s).replace("'", "''") + "'"

    def fake_datetime(start_days_ago=730, end_days_ago=0):
        start = datetime.now() - timedelta(days=start_days_ago)
        end = datetime.now() - timedelta(days=end_days_ago)
        return fake.date_time_between(start_date=start, end_date=end).strftime('%Y-%m-%d %H:%M:%S')

    def fake_bool():
        return "true" if random.choice([True, False]) else "false"

    # 1. Independent Tables
    schema.extend([
        "CREATE TABLE customer_segments (id SERIAL PRIMARY KEY, name VARCHAR(100), description TEXT, discount_rate DECIMAL(5,2));",
        "CREATE TABLE categories (id SERIAL PRIMARY KEY, name VARCHAR(100), slug VARCHAR(100) UNIQUE, description TEXT);",
        "CREATE TABLE brands (id SERIAL PRIMARY KEY, name VARCHAR(100), website VARCHAR(255), support_email VARCHAR(255));",
        "CREATE TABLE tags (id SERIAL PRIMARY KEY, name VARCHAR(100) UNIQUE);",
        "CREATE TABLE warehouses (id SERIAL PRIMARY KEY, name VARCHAR(100), location VARCHAR(255), capacity INTEGER);",
        "CREATE TABLE tax_rates (id SERIAL PRIMARY KEY, region VARCHAR(100), rate DECIMAL(5,2));",
        "CREATE TABLE coupons (id SERIAL PRIMARY KEY, code VARCHAR(50) UNIQUE, discount_amount DECIMAL(10,2), discount_percent DECIMAL(5,2), valid_from TIMESTAMP, valid_to TIMESTAMP, max_uses INTEGER);",
        "CREATE TABLE campaigns (id SERIAL PRIMARY KEY, name VARCHAR(255), start_date TIMESTAMP, end_date TIMESTAMP, budget DECIMAL(10,2), platform VARCHAR(100));",
        "CREATE TABLE ticket_categories (id SERIAL PRIMARY KEY, name VARCHAR(100), sla_hours INTEGER);",
        "CREATE TABLE agents (id SERIAL PRIMARY KEY, name VARCHAR(255), email VARCHAR(255) UNIQUE, level VARCHAR(50));",
        "CREATE TABLE feature_flags (id SERIAL PRIMARY KEY, flag_name VARCHAR(100) UNIQUE, is_enabled BOOLEAN);",
        "CREATE TABLE ab_tests (id SERIAL PRIMARY KEY, test_name VARCHAR(100) UNIQUE, description TEXT, start_date TIMESTAMP, end_date TIMESTAMP);"
    ])

    # 2. 1st order dependencies
    schema.extend([
        "CREATE TABLE customers (id SERIAL PRIMARY KEY, segment_id INTEGER REFERENCES customer_segments(id), first_name VARCHAR(100), last_name VARCHAR(100), email VARCHAR(255) UNIQUE, phone VARCHAR(50), created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);",
        "CREATE TABLE subcategories (id SERIAL PRIMARY KEY, category_id INTEGER REFERENCES categories(id), name VARCHAR(100), slug VARCHAR(100) UNIQUE);",
        "CREATE TABLE products (id SERIAL PRIMARY KEY, brand_id INTEGER REFERENCES brands(id), subcategory_id INTEGER REFERENCES subcategories(id), name VARCHAR(255), description TEXT, base_price DECIMAL(10,2), created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);"
    ])

    # 3. 2nd order
    schema.extend([
        "CREATE TABLE customer_addresses (id SERIAL PRIMARY KEY, customer_id INTEGER REFERENCES customers(id), address_line1 VARCHAR(255), city VARCHAR(100), state VARCHAR(100), postal_code VARCHAR(50), country VARCHAR(100), is_default BOOLEAN);",
        "CREATE TABLE wishlists (id SERIAL PRIMARY KEY, customer_id INTEGER REFERENCES customers(id), name VARCHAR(100), created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);",
        "CREATE TABLE product_variants (id SERIAL PRIMARY KEY, product_id INTEGER REFERENCES products(id), sku VARCHAR(100) UNIQUE, size VARCHAR(50), color VARCHAR(50), price_modifier DECIMAL(10,2) DEFAULT 0.00);",
        "CREATE TABLE product_images (id SERIAL PRIMARY KEY, product_id INTEGER REFERENCES products(id), image_url VARCHAR(500), is_primary BOOLEAN);",
        "CREATE TABLE product_tags (product_id INTEGER REFERENCES products(id), tag_id INTEGER REFERENCES tags(id), PRIMARY KEY (product_id, tag_id));",
        "CREATE TABLE campaign_products (campaign_id INTEGER REFERENCES campaigns(id), product_id INTEGER REFERENCES products(id), PRIMARY KEY (campaign_id, product_id));"
    ])

    # 4. 3rd order
    schema.extend([
        "CREATE TABLE wishlist_items (wishlist_id INTEGER REFERENCES wishlists(id), product_id INTEGER REFERENCES products(id), added_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP, PRIMARY KEY (wishlist_id, product_id));",
        "CREATE TABLE inventory (id SERIAL PRIMARY KEY, warehouse_id INTEGER REFERENCES warehouses(id), variant_id INTEGER REFERENCES product_variants(id), quantity_on_hand INTEGER, reserved_quantity INTEGER);",
        "CREATE TABLE orders (id SERIAL PRIMARY KEY, customer_id INTEGER REFERENCES customers(id), status VARCHAR(50), total_amount DECIMAL(10,2), shipping_address_id INTEGER REFERENCES customer_addresses(id), created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);"
    ])

    # 5. 4th order
    schema.extend([
        "CREATE TABLE order_items (id SERIAL PRIMARY KEY, order_id INTEGER REFERENCES orders(id), variant_id INTEGER REFERENCES product_variants(id), quantity INTEGER, unit_price DECIMAL(10,2), total_price DECIMAL(10,2));",
        "CREATE TABLE order_status_history (id SERIAL PRIMARY KEY, order_id INTEGER REFERENCES orders(id), status VARCHAR(50), changed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP, notes TEXT);",
        "CREATE TABLE payments (id SERIAL PRIMARY KEY, order_id INTEGER REFERENCES orders(id), amount DECIMAL(10,2), status VARCHAR(50), payment_date TIMESTAMP, transaction_id VARCHAR(100));",
        "CREATE TABLE shipments (id SERIAL PRIMARY KEY, order_id INTEGER REFERENCES orders(id), carrier VARCHAR(100), tracking_number VARCHAR(100), status VARCHAR(50), shipped_at TIMESTAMP, estimated_delivery TIMESTAMP);",
        "CREATE TABLE returns (id SERIAL PRIMARY KEY, order_id INTEGER REFERENCES orders(id), status VARCHAR(50), reason TEXT, requested_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);",
        "CREATE TABLE coupon_usage (id SERIAL PRIMARY KEY, coupon_id INTEGER REFERENCES coupons(id), order_id INTEGER REFERENCES orders(id), customer_id INTEGER REFERENCES customers(id), discount_applied DECIMAL(10,2), used_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);"
    ])

    # 6. 5th order
    schema.extend([
        "CREATE TABLE shipment_tracking (id SERIAL PRIMARY KEY, shipment_id INTEGER REFERENCES shipments(id), status VARCHAR(50), location VARCHAR(255), timestamp TIMESTAMP);",
        "CREATE TABLE return_items (id SERIAL PRIMARY KEY, return_id INTEGER REFERENCES returns(id), order_item_id INTEGER REFERENCES order_items(id), quantity INTEGER, condition VARCHAR(100));",
        "CREATE TABLE payment_methods (id SERIAL PRIMARY KEY, customer_id INTEGER REFERENCES customers(id), provider VARCHAR(50), last_four VARCHAR(4), is_default BOOLEAN);",
        "CREATE TABLE refunds (id SERIAL PRIMARY KEY, payment_id INTEGER REFERENCES payments(id), amount DECIMAL(10,2), reason TEXT, processed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);",
        "CREATE TABLE invoices (id SERIAL PRIMARY KEY, order_id INTEGER REFERENCES orders(id), payment_id INTEGER REFERENCES payments(id), invoice_number VARCHAR(100) UNIQUE, issued_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP, pdf_url VARCHAR(500));",
        "CREATE TABLE reviews (id SERIAL PRIMARY KEY, product_id INTEGER REFERENCES products(id), customer_id INTEGER REFERENCES customers(id), rating INTEGER, comment TEXT, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);",
        "CREATE TABLE support_tickets (id SERIAL PRIMARY KEY, customer_id INTEGER REFERENCES customers(id), order_id INTEGER REFERENCES orders(id), agent_id INTEGER REFERENCES agents(id), category_id INTEGER REFERENCES ticket_categories(id), subject VARCHAR(255), status VARCHAR(50), priority VARCHAR(50), created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);"
    ])

    # 7. 6th order
    schema.extend([
        "CREATE TABLE review_votes (id SERIAL PRIMARY KEY, review_id INTEGER REFERENCES reviews(id), customer_id INTEGER REFERENCES customers(id), vote_type VARCHAR(20), created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);",
        "CREATE TABLE review_images (id SERIAL PRIMARY KEY, review_id INTEGER REFERENCES reviews(id), image_url VARCHAR(500));",
        "CREATE TABLE ticket_messages (id SERIAL PRIMARY KEY, ticket_id INTEGER REFERENCES support_tickets(id), sender_type VARCHAR(50), sender_id INTEGER, message TEXT, sent_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);"
    ])

    # 8. Logs / Misc
    schema.extend([
        "CREATE TABLE page_views (id SERIAL PRIMARY KEY, customer_id INTEGER REFERENCES customers(id), product_id INTEGER REFERENCES products(id), url VARCHAR(500), ip_address VARCHAR(50), user_agent TEXT, viewed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);",
        "CREATE TABLE search_logs (id SERIAL PRIMARY KEY, customer_id INTEGER REFERENCES customers(id), search_query VARCHAR(255), results_count INTEGER, searched_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);",
        "CREATE TABLE ab_test_assignments (id SERIAL PRIMARY KEY, test_id INTEGER REFERENCES ab_tests(id), customer_id INTEGER REFERENCES customers(id), variant VARCHAR(50), assigned_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);",
        "CREATE TABLE audit_logs (id SERIAL PRIMARY KEY, user_type VARCHAR(50), user_id INTEGER, action VARCHAR(100), entity_type VARCHAR(100), entity_id INTEGER, details TEXT, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);",
        "CREATE TABLE email_logs (id SERIAL PRIMARY KEY, customer_id INTEGER REFERENCES customers(id), email_type VARCHAR(100), status VARCHAR(50), sent_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);",
        "CREATE TABLE notifications (id SERIAL PRIMARY KEY, customer_id INTEGER REFERENCES customers(id), message TEXT, is_read BOOLEAN, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);"
    ])

    # --- SEED DATA GENERATION ---

    # 1. Independent Data
    segments = [[escape_str(fake.word()), escape_str(fake.sentence()), str(round(random.uniform(0, 15), 2))] for _ in range(3)]
    mk_insert('customer_segments', ['name', 'description', 'discount_rate'], segments)

    cats = [[escape_str(f"Cat {i}"), escape_str(f"cat-{i}"), escape_str(fake.sentence())] for i in range(1, 6)]
    mk_insert('categories', ['name', 'slug', 'description'], cats)

    brands = [[escape_str(fake.company()), escape_str(fake.url()), escape_str(fake.email())] for _ in range(10)]
    mk_insert('brands', ['name', 'website', 'support_email'], brands)

    tags_data = [[escape_str(fake.word())] for _ in range(20)]
    mk_insert('tags', ['name'], tags_data)

    warehouses = [[escape_str(f"Warehouse {i}"), escape_str(fake.city()), str(random.randint(1000, 10000))] for i in range(1, 4)]
    mk_insert('warehouses', ['name', 'location', 'capacity'], warehouses)

    taxes = [[escape_str(fake.state()), str(round(random.uniform(0, 10), 2))] for _ in range(10)]
    mk_insert('tax_rates', ['region', 'rate'], taxes)

    coupons = [[escape_str(fake.bothify(text='PROMO-####')), str(round(random.uniform(5, 50), 2)), "NULL", escape_str(fake_datetime()), escape_str(fake_datetime(end_days_ago=-30)), str(random.randint(10, 100))] for _ in range(10)]
    mk_insert('coupons', ['code', 'discount_amount', 'discount_percent', 'valid_from', 'valid_to', 'max_uses'], coupons)

    campaigns = [[escape_str(fake.catch_phrase()), escape_str(fake_datetime()), escape_str(fake_datetime(end_days_ago=-10)), str(round(random.uniform(100, 5000), 2)), escape_str(random.choice(['Facebook', 'Google', 'Twitter']))] for _ in range(5)]
    mk_insert('campaigns', ['name', 'start_date', 'end_date', 'budget', 'platform'], campaigns)

    ticket_cats = [[escape_str(fake.word()), str(random.choice([12, 24, 48]))] for _ in range(5)]
    mk_insert('ticket_categories', ['name', 'sla_hours'], ticket_cats)

    agents = [[escape_str(fake.name()), escape_str(fake.email()), escape_str(random.choice(['L1', 'L2', 'L3']))] for _ in range(10)]
    mk_insert('agents', ['name', 'email', 'level'], agents)

    flags = [[escape_str(f"flag_{i}"), fake_bool()] for i in range(5)]
    mk_insert('feature_flags', ['flag_name', 'is_enabled'], flags)

    ab_tests = [[escape_str(f"test_{i}"), escape_str(fake.sentence()), escape_str(fake_datetime()), escape_str(fake_datetime(end_days_ago=-10))] for i in range(3)]
    mk_insert('ab_tests', ['test_name', 'description', 'start_date', 'end_date'], ab_tests)

    # 2. 1st order deps
    NUM_CUSTOMERS = 1000
    customers = [[str(random.randint(1, 3)), escape_str(fake.first_name()), escape_str(fake.last_name()), escape_str(fake.unique.email()), escape_str(fake.phone_number()), escape_str(fake_datetime())] for _ in range(NUM_CUSTOMERS)]
    mk_insert('customers', ['segment_id', 'first_name', 'last_name', 'email', 'phone', 'created_at'], customers)

    subcats = [[str(random.randint(1, 5)), escape_str(f"Subcat {i}"), escape_str(f"subcat-{i}")] for i in range(1, 16)]
    mk_insert('subcategories', ['category_id', 'name', 'slug'], subcats)

    NUM_PRODUCTS = 1000
    products = [[str(random.randint(1, 10)), str(random.randint(1, 15)), escape_str(fake.catch_phrase()), escape_str(fake.paragraph()), str(round(random.uniform(10, 1000), 2)), escape_str(fake_datetime())] for _ in range(NUM_PRODUCTS)]
    mk_insert('products', ['brand_id', 'subcategory_id', 'name', 'description', 'base_price', 'created_at'], products)

    # 3. 2nd order deps
    addresses = [[str(i), escape_str(fake.street_address()), escape_str(fake.city()), escape_str(fake.state()), escape_str(fake.zipcode()), escape_str(fake.country()), fake_bool()] for i in range(1, NUM_CUSTOMERS+1)]
    mk_insert('customer_addresses', ['customer_id', 'address_line1', 'city', 'state', 'postal_code', 'country', 'is_default'], addresses)

    wishlists = [[str(random.randint(1, NUM_CUSTOMERS)), escape_str("My Wishlist"), escape_str(fake_datetime())] for _ in range(500)]
    mk_insert('wishlists', ['customer_id', 'name', 'created_at'], wishlists)

    variants = []
    for p_id in range(1, NUM_PRODUCTS+1):
        for _ in range(random.randint(1, 3)):
            variants.append([str(p_id), escape_str(fake.unique.bothify(text='SKU-####-????')), escape_str(random.choice(['S', 'M', 'L'])), escape_str(fake.color_name()), str(round(random.uniform(0, 50), 2))])
    NUM_VARIANTS = len(variants)
    mk_insert('product_variants', ['product_id', 'sku', 'size', 'color', 'price_modifier'], variants)

    images = [[str(random.randint(1, NUM_PRODUCTS)), escape_str(fake.image_url()), fake_bool()] for _ in range(NUM_PRODUCTS * 2)]
    mk_insert('product_images', ['product_id', 'image_url', 'is_primary'], images)

    ptags = list(set([(random.randint(1, NUM_PRODUCTS), random.randint(1, 20)) for _ in range(NUM_PRODUCTS * 2)]))
    ptags_data = [[str(p), str(t)] for p, t in ptags]
    mk_insert('product_tags', ['product_id', 'tag_id'], ptags_data)

    # 4. 3rd order
    wishlist_items = list(set([(random.randint(1, 500), random.randint(1, NUM_PRODUCTS)) for _ in range(1000)]))
    wi_data = [[str(w), str(p), escape_str(fake_datetime())] for w, p in wishlist_items]
    mk_insert('wishlist_items', ['wishlist_id', 'product_id', 'added_at'], wi_data)

    inventories = [[str(random.randint(1, 3)), str(v_id), str(random.randint(10, 100)), str(random.randint(0, 5))] for v_id in range(1, NUM_VARIANTS+1)]
    mk_insert('inventory', ['warehouse_id', 'variant_id', 'quantity_on_hand', 'reserved_quantity'], inventories)

    NUM_ORDERS = 6000
    orders = [[str(random.randint(1, NUM_CUSTOMERS)), escape_str(random.choice(['PENDING', 'SHIPPED', 'DELIVERED', 'CANCELLED'])), str(round(random.uniform(20, 2000), 2)), str(random.randint(1, NUM_CUSTOMERS)), escape_str(fake_datetime())] for _ in range(NUM_ORDERS)]
    mk_insert('orders', ['customer_id', 'status', 'total_amount', 'shipping_address_id', 'created_at'], orders)

    # 5. 4th order
    order_items = []
    for o_id in range(1, NUM_ORDERS+1):
        for _ in range(random.randint(1, 4)):
            qty = random.randint(1, 5)
            price = round(random.uniform(10, 500), 2)
            total = qty * price
            order_items.append([str(o_id), str(random.randint(1, NUM_VARIANTS)), str(qty), str(price), str(total)])
    NUM_ORDER_ITEMS = len(order_items)
    mk_insert('order_items', ['order_id', 'variant_id', 'quantity', 'unit_price', 'total_price'], order_items)

    payments = [[str(o_id), str(round(random.uniform(20, 2000), 2)), escape_str(random.choice(['COMPLETED', 'FAILED', 'PENDING'])), escape_str(fake_datetime()), escape_str(fake.uuid4())] for o_id in range(1, NUM_ORDERS+1)]
    mk_insert('payments', ['order_id', 'amount', 'status', 'payment_date', 'transaction_id'], payments)

    shipments = [[str(o_id), escape_str(random.choice(['FedEx', 'UPS', 'DHL'])), escape_str(fake.bothify(text='TRK##########')), escape_str('IN_TRANSIT'), escape_str(fake_datetime()), escape_str(fake_datetime())] for o_id in range(1, int(NUM_ORDERS*0.8))]
    NUM_SHIPMENTS = len(shipments)
    mk_insert('shipments', ['order_id', 'carrier', 'tracking_number', 'status', 'shipped_at', 'estimated_delivery'], shipments)

    # 6. 5th order
    reviews = [[str(random.randint(1, NUM_PRODUCTS)), str(random.randint(1, NUM_CUSTOMERS)), str(random.randint(1, 5)), escape_str(fake.paragraph()), escape_str(fake_datetime())] for _ in range(2000)]
    mk_insert('reviews', ['product_id', 'customer_id', 'rating', 'comment', 'created_at'], reviews)

    tickets = [[str(random.randint(1, NUM_CUSTOMERS)), "NULL", str(random.randint(1, 10)), str(random.randint(1, 5)), escape_str(fake.sentence()), escape_str('OPEN'), escape_str('HIGH'), escape_str(fake_datetime())] for _ in range(500)]
    mk_insert('support_tickets', ['customer_id', 'order_id', 'agent_id', 'category_id', 'subject', 'status', 'priority', 'created_at'], tickets)
    
    # Other tables we can skip data for now or just generate basic
    page_views = [[str(random.randint(1, NUM_CUSTOMERS)), str(random.randint(1, NUM_PRODUCTS)), escape_str('/product/xyz'), escape_str(fake.ipv4()), escape_str(fake.user_agent()), escape_str(fake_datetime())] for _ in range(6000)]
    mk_insert('page_views', ['customer_id', 'product_id', 'url', 'ip_address', 'user_agent', 'viewed_at'], page_views)

    with open('seed/schema.sql', 'w', encoding='utf-8') as f:
        f.write('\n'.join(schema) + '\n')

    with open('seed/seed.sql', 'w', encoding='utf-8') as f:
        f.write('\n'.join(seed) + '\n')

if __name__ == '__main__':
    # Ensure directory exists
    os.makedirs('seed', exist_ok=True)
    generate_sql()
    print("Seed SQL files generated successfully in seed/ directory.")
