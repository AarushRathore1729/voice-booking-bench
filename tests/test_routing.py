import unittest

from agent.routing import direct_request, normalized_time


class RoutingTests(unittest.TestCase):
    def decide(self, text, selected=None, phone="+919000000011"):
        return direct_request(text, "2026-12-12T09:00:00+05:30", phone, selected)

    def test_clear_time_and_selected_move(self):
        call = self.decide("Please move the appointment to Thursday at three thirty PM", "appointment-id")
        self.assertEqual(call["function"]["name"], "reschedule")
        self.assertEqual(call["function"]["arguments"]["slot_iso"], "2026-12-17T15:30:00+05:30")

    def test_ambiguous_and_qualified_prompts_require_fallback(self):
        for text in [
            "Book an appointment tomorrow at 10 AM or 2 PM",
            "What if I book an appointment tomorrow at 5 PM?",
            "Book a slot tomorrow at 5 PM if one is available",
            "Book a slot tomorrow at 5 PM, actually at 4 PM",
            "Don't book my appointment tomorrow at 3 PM",
            "Book a meeting tomorrow at noon, my phone is 9000000012",
            "Book a slot tomorrow at 10 AM and one on Wednesday",
        ]:
            with self.subTest(text=text):
                self.assertIsNone(self.decide(text))

    def test_missing_identity_and_ambiguous_target(self):
        self.assertIsNone(self.decide("Book a slot tomorrow at noon", phone=None))
        self.assertIsNone(self.decide("Book a slot tomorrow at noon", selected="id"))
        self.assertIsNone(self.decide("Reschedule my appointment tomorrow at noon"))

    def test_periods(self):
        self.assertEqual(normalized_time("ten thirty in the morning"), "ten:30 am")
        self.assertEqual(normalized_time("noon"), "12:00 pm")
        self.assertEqual(normalized_time("4.15 p.m."), "4:15 pm")
