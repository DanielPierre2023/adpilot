import unittest
from scripts.twin_budget_review import net


class Ledger(unittest.TestCase):
    def test_orders(self):
        debit = dict(uuid="a", billing_type="deduct", price="3.90", order={"uuid":"q"},
                     prediction={"uuid":"p","model_uuid":"heygen/avatar-iv"})
        refund = dict(debit, uuid="b", billing_type="refund", price="1.90")
        other = dict(debit, uuid="c", price=19, prediction={"uuid":"z","model_uuid":"unrelated"})
        self.assertEqual(net([refund, debit, other]), (21, 2))
        self.assertEqual(net([refund, other]), (19, 0))
        for bad in [debit, dict(refund,price=5), dict(refund,price=-1),
                    dict(refund,price="NaN"),dict(refund,billing_type="other")]:
            with self.assertRaises(ValueError):
                net([debit,bad])
