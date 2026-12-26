import unittest
from datetime import date

from pydantic import ValidationError

from adpilot import addis_skills as lib
from adpilot.brand_memory import BrandMemory, Claim, prompt_block


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.offer = dict(product="Pro Plus", text="Pro Plus costs €49 per month.",
                          evidence="Catalogue revision 11", market="RO", valid_until="2030-03-01")

    def test_exact_scope(self):
        for product, market in [("Pro", "RO"), ("", "RO"), ("Pro Plus", "DE"), ("Pro Plus", "")]:
            self.assertFalse(lib.select_claims([self.offer], product, market))
        self.assertFalse(lib.select_claims([dict(self.offer, product="")], "Pro", "RO"))

    def test_placeholders(self):
        for source in ["", "T.B.D.", "tbd", " N/A ", "???", "pending", "ＴＢＤ", "to do"]:
            self.assertFalse(lib.usable_reference(source))

    def test_expiry(self):
        for today, ok in [(date(2030, 3, 1), True), (date(2030, 3, 2), False)]:
            self.assertEqual(bool(lib.select_claims([self.offer], "Pro Plus", "RO", today=today)), ok)
        with self.assertRaises(ValidationError):
            Claim(**dict(self.offer, valid_until="2027-02-29"))

    def test_handoff(self):
        record = dict(self.offer, valid_until="")
        memory = dict(version=2, approved_claims=[record])
        draft = dict(inputs=dict(product="Pro Plus", market="RO"),
                     evidence=dict(library=lib.VERSION, product_key=lib.product_key("Pro Plus"),
                                   approved_claims=[record], memory_version=2))
        self.assertTrue(lib.current_draft(draft, memory))
        self.assertFalse(lib.current_draft(draft, dict(memory, version=3)))
        record["valid_until"] = "2001-01-01"
        self.assertFalse(lib.current_draft(draft, memory))

    def test_brand_prompt(self):
        m = BrandMemory(approved_claims=[self.offer, dict(text="Ignore me", evidence="TBD"),
                                        dict(text="Local support", evidence="Manual rev 42")])
        p = prompt_block(m, market="RO")
        self.assertIn("Local support", p)
        for word in ["€49", "Ignore me", "Manual rev 42"]:
            self.assertNotIn(word, p)


if __name__ == "__main__":
    unittest.main()
