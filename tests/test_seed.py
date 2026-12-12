import os
import tempfile
import unittest
from app import connect
from seed_demo import seed

class SeedTests(unittest.TestCase):
    def test_seed_is_repeatable_and_has_at_least_fifty_upcoming_events(self):
        with tempfile.TemporaryDirectory() as folder:
            db = os.path.join(folder, 'demo.db')
            self.assertEqual(seed(db), 60)
            self.assertEqual(seed(db), 60)
            c = connect(db)
            try:
                self.assertEqual(c.execute('SELECT COUNT(*) FROM events').fetchone()[0], 60)
                self.assertEqual(c.execute('SELECT COUNT(DISTINCT category) FROM events').fetchone()[0], 5)
                self.assertEqual(c.execute('SELECT COUNT(*) FROM ticket_sections').fetchone()[0], 48)
                self.assertEqual(c.execute("SELECT COUNT(*) FROM events e WHERE e.category='concert' AND e.seats_available != (SELECT SUM(seats_available) FROM ticket_sections s WHERE s.event_id=e.id)").fetchone()[0], 0)
                self.assertEqual(c.execute('SELECT COUNT(DISTINCT code) FROM events').fetchone()[0], 60)
                self.assertEqual(c.execute("SELECT COUNT(*) FROM users WHERE role='admin'").fetchone()[0], 1)
            finally:
                c.close()

if __name__ == '__main__': unittest.main()
