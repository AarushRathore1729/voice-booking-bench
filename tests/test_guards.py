import unittest
from agent.guards import grounded_args
class EvidenceRules(unittest.TestCase):
    def checked(self,text,number=None,ts='invalid'):
        return grounded_args({'phone_e164':'+919876543210','slot_iso':ts},text,'2026-12-12T09:00:00+05:30',number)[0]
    def test_no_invented_phone(self):
        self.assertIsNone(self.checked('Tomorrow at 3 pm. My phone is 900000001.'))
    def test_relative_day(self):
        self.assertEqual(self.checked('Tomorrow at 7:15 pm','+919000000009')['slot_iso'],'2026-12-13T19:15:00+05:30')
    def test_change_of_mind(self):
        self.assertEqual(self.checked('Book Monday at 8 am, actually 2 pm','+919000000009')['slot_iso'],'2026-12-14T14:00:00+05:30')
    def test_unavailable(self):
        self.assertIsNone(self.checked('I am unavailable tomorrow at 6 pm','+919000000009'))

class SelectedAppointmentTests(unittest.TestCase):
    def test_accidental_second_booking(self):
        from agent.guards import allows_new_booking
        self.assertFalse(allows_new_booking("book","existing-id","My appointment Monday morning"))

    def test_explicit_additional_booking(self):
        from agent.guards import allows_new_booking
        self.assertTrue(allows_new_booking("book","existing-id","Book another appointment for Friday"))
        self.assertTrue(allows_new_booking("reschedule","existing-id","Move my appointment"))
        self.assertTrue(allows_new_booking("book",None,"Book a slot for Friday"))
