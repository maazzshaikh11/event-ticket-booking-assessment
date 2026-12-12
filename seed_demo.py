"""Populate a local SQLite database with sample accounts and future events.

Run only on a disposable demo database. Existing records are never overwritten.
"""
import argparse
from datetime import datetime, timedelta, timezone
from app import connect, create_admin, init_db, password_hash

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--db', default='demo.db', help='SQLite database path (default: demo.db)')
args = parser.parse_args()
init_db(args.db)
c = connect(args.db)
try:
    if not c.execute('SELECT 1 FROM users WHERE email=?', ('demo@example.com',)).fetchone():
        c.execute('INSERT INTO users(email,password,role) VALUES(?,?,?)', ('demo@example.com', password_hash('password123'), 'user'))
    if not c.execute('SELECT 1 FROM users WHERE email=?', ('admin@gather.demo',)).fetchone():
        create_admin(args.db, 'admin@gather.demo', 'DemoAdmin123!')
    examples = [
        ('DEMO-JAZZ', 'Jazz Under the Stars', 'Phoenix Marketcity, Mumbai', 'concert', 14, 149900, 75),
        ('DEMO-TECH', 'Future Makers Conference', 'Jio World Convention Centre, Mumbai', 'conference', 25, 249900, 120),
        ('DEMO-THEATRE', 'An Evening at the Theatre', 'Prithvi Theatre, Mumbai', 'theatre', 35, 79900, 40),
        ('DEMO-SPORT', 'City Football Cup', 'Andheri Sports Complex, Mumbai', 'sports', 45, 49900, 100),
    ]
    for code, name, venue, category, days, price, seats in examples:
        start = (datetime.now(timezone.utc) + timedelta(days=days)).isoformat()
        c.execute('INSERT OR IGNORE INTO events(code,name,venue,category,starts_at,price_cents,seats_available) VALUES(?,?,?,?,?,?,?)', (code,name,venue,category,start,price,seats))
finally:
    c.close()
print('Demo data ready in', args.db)
print('Attendee: demo@example.com / password123')
print('Administrator: admin@gather.demo / DemoAdmin123!')
print('These are public demo credentials; use only on a disposable local database.')
