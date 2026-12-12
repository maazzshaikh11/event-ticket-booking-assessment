"""Populate a disposable SQLite database with fictional future events and demo accounts."""
import argparse
from datetime import datetime, timedelta, timezone
from app import connect, create_admin, init_db, password_hash, sync_event_inventory

CATALOGUE = {
    'concert': ['Jazz Under the Stars', 'Indie Sounds in the Garden', 'Monsoon Melodies', 'The Vinyl Sessions', 'Sunset Acoustic Club', 'Symphony by Candlelight', 'Rhythm and Roots', 'The Weekend Gig', 'City Lights Live', 'Voices of Tomorrow', 'Strings at Sundown', 'The Riverside Concert'],
    'conference': ['Future Makers Conference', 'Designing for Everyone', 'The Product People Summit', 'Build Better Software', 'Ideas for a Greener City', 'The Creative Business Forum', 'Women in Technology Forum', 'Data and Decisions', 'The AI in Practice Summit', 'Founders and First Steps', 'Design Systems Day', 'The People and Culture Forum'],
    'theatre': ['An Evening at the Theatre', 'The House on Mango Street', 'Stories from the City', 'A Midsummer Evening', 'The Last Train Home', 'A Little Bit of Magic', 'The Open Stage', 'Letters to Tomorrow', 'The Comedy Room', 'Scenes from a Balcony', 'The Storytellers', 'The Art of Being Human'],
    'sports': ['City Football Cup', 'Sunrise 5K Run', 'The Weekend Badminton Open', 'Community Cricket Day', 'Riverside Cycling Challenge', 'The City Basketball Classic', 'Table Tennis Social', 'The Friendly Tennis Open', 'Run for the Park', 'Beach Volleyball Day', 'The Community Chess Cup', 'The Evening Athletics Meet'],
    'workshop': ['Pottery for Beginners', 'Make Your Own Terrarium', 'The Slow Photography Walk', 'Cook a Regional Feast', 'Watercolour Weekend', 'Introduction to Screen Printing', 'A Beginner’s Guide to Coffee', 'Create a Mini Garden', 'Illustration After Hours', 'Bread Baking Basics', 'The Mindful Writing Room', 'Flowers and Form'],
}
VENUES = [
    'Phoenix Marketcity, Mumbai', 'Nehru Centre, Mumbai', 'Jio World Convention Centre, Mumbai',
    'Prithvi Theatre, Mumbai', 'Andheri Sports Complex, Mumbai', 'NCPA, Mumbai',
    'Kala Ghoda Arts District, Mumbai', 'Bandra Community Centre, Mumbai',
    'Ravindra Natya Mandir, Mumbai', 'Powai Community Hall, Mumbai',
    'Nehru Science Centre, Mumbai', 'National Sports Club, Mumbai',
]

def seed(path):
    init_db(path)
    c = connect(path)
    try:
        if not c.execute('SELECT 1 FROM users WHERE email=?', ('demo@example.com',)).fetchone():
            c.execute('INSERT INTO users(email,password,role) VALUES(?,?,?)', ('demo@example.com', password_hash('password123'), 'user'))
        if not c.execute('SELECT 1 FROM users WHERE email=?', ('admin@gather.demo',)).fetchone():
            create_admin(path, 'admin@gather.demo', 'DemoAdmin123!')
        start_day = datetime.now(timezone.utc).replace(hour=12, minute=30, second=0, microsecond=0)
        for category_index, (category, names) in enumerate(CATALOGUE.items()):
            for i, name in enumerate(names):
                number = i * len(CATALOGUE) + category_index
                prefix = {'concert':'CON','conference':'CNF','theatre':'THE','sports':'SPO','workshop':'WOR'}[category]
                code = f'SAMPLE-{prefix}-{i+1:02d}'
                venue = VENUES[(number * 5 + category_index) % len(VENUES)]
                start = (start_day + timedelta(days=3 + number * 3, hours=(number % 4))).isoformat()
                price = [39900, 59900, 79900, 99900, 149900, 199900][number % 6]
                seats = [24, 40, 60, 80, 120, 200][number % 6]
                c.execute('INSERT OR IGNORE INTO events(code,name,venue,category,starts_at,price_cents,seats_available) VALUES(?,?,?,?,?,?,?)', (code, name, venue, category, start, price, seats))
        # Only add zones to untouched sample concerts. Preserve bookings and admin edits.
        for event in c.execute("SELECT * FROM events WHERE code LIKE 'SAMPLE-CON-%' AND deleted=0").fetchall():
            if c.execute('SELECT 1 FROM ticket_sections WHERE event_id=?',(event['id'],)).fetchone() or c.execute('SELECT 1 FROM bookings WHERE event_id=?',(event['id'],)).fetchone(): continue
            c.execute('BEGIN IMMEDIATE')
            total=event['seats_available']; bronze=total*45//100; silver=total*25//100; gold=total*20//100; platinum=total-bronze-silver-gold
            sections=[('Bronze','General admission, furthest from stage',100,bronze),('Silver','General admission, mid-venue',140,silver),('Gold','General admission, closer to stage',200,gold),('Platinum','General admission, closest to stage',300,platinum)]
            for order,(name,description,multiplier,available) in enumerate(sections):
                price=(event['price_cents']*multiplier+50)//100
                c.execute('INSERT INTO ticket_sections(event_id,name,description,price_cents,seats_available,sort_order) VALUES(?,?,?,?,?,?)',(event['id'],name,description,price,available,order))
            sync_event_inventory(c,event['id']); c.commit()
        return c.execute("SELECT COUNT(*) FROM events WHERE code LIKE 'SAMPLE-%' AND deleted=0").fetchone()[0]
    finally:
        c.close()

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--db', default='demo.db', help='SQLite database path (default: demo.db)')
    args = parser.parse_args()
    count = seed(args.db)
    print(f'Demo database ready: {count} fictional sample events in {args.db}')
    print('Attendee: demo@example.com / password123')
    print('Administrator: admin@gather.demo / DemoAdmin123!')
    print('These are public demo credentials; use only on a disposable local database.')
