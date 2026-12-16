import sqlite3
import unittest
from analyze import aggregate, generate

class SalesTests(unittest.TestCase):
    def test_refunds_cancellations_and_period_bounds(self):
        rows=[
            (1,'2026-01-01','зал','paid',300,50),
            (2,'2026-01-02','зал','cancelled',450,0),
            (3,'2026-01-03','зал','paid',200,200),
            (4,'2026-02-01','зал','paid',990,0),
            (5,'2025-12-31','зал','paid',700,0),
        ]
        _,got=aggregate(rows,'2026-01-01','2026-02-01')
        self.assertEqual(got,[('2026-01','зал',3,1,2,500,250,250,125.0)])
    def test_division_by_zero(self):
        _,got=aggregate([(1,'2026-01-01','зал','cancelled',100,0)],'2026-01-01','2026-02-01')
        self.assertEqual(got[0][-2:],(0,None))
    def test_duplicate_order_is_rejected(self):
        order=(1,'2026-01-01','зал','paid',300,0)
        with self.assertRaises(sqlite3.IntegrityError):
            aggregate([order,order],'2026-01-01','2026-02-01')
    def test_generator_is_reproducible(self):
        rows=list(generate())
        self.assertEqual(rows,list(generate()))
        self.assertEqual(len(rows),len({row[0] for row in rows}))
        self.assertTrue(all(0<=row[-1]<=row[-2] for row in rows))
    def test_out_of_range_refund_is_rejected(self):
        with self.assertRaises(sqlite3.IntegrityError):
            aggregate([(1,'2026-01-01','зал','paid',300,400)],'2026-01-01','2026-02-01')

if __name__=='__main__':
    unittest.main()
