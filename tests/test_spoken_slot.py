from unittest import TestCase
from agent.spoken_slot import resolve_spoken_booking


class SpokenSlotTests(TestCase):
    def resolve(self, transcript, *, action="book", selected=False):
        return resolve_spoken_booking(
            action, transcript, "2026-12-12T09:00:00+05:30", "+919000000099", selected
        )

    def test_english_dotted_time_and_half_hour(self):
        for phrase, time in [("10.30 a.m.", "10:30"), ("half past two", "14:30")]:
            with self.subTest(phrase=phrase):
                action, args, _ = self.resolve(f"Book me for Monday at {phrase}")
                self.assertEqual(action, "book")
                self.assertEqual(args["slot_iso"], f"2026-12-14T{time}:00+05:30")

    def test_time_only_self_correction_keeps_original_day(self):
        _, args, _ = self.resolve("Book me for tomorrow at 4 p.m., actually 5 p.m.")
        self.assertEqual(args["slot_iso"], "2026-12-13T17:00:00+05:30")

    def test_clear_reschedule_takes_precedence_over_create(self):
        action, args, _ = self.resolve("Move it to Monday at 10 a.m.", selected=True)
        self.assertEqual(action, "reschedule")
        self.assertEqual(args["slot_iso"], "2026-12-14T10:00:00+05:30")

    def test_hindi_period_and_hour(self):
        _, args, _ = self.resolve("कल शाम पाँच बजे बुक कर दो")
        self.assertEqual(args["slot_iso"], "2026-12-13T17:00:00+05:30")

    def test_ambiguous_negated_and_informational_requests_abstain(self):
        for text in (
            "Book me on Monday or Tuesday at 10.30 a.m.",
            "Book me on Monday at 10 a.m. or 11 a.m.",
            "Do not book a slot tomorrow at 5 p.m.",
            "Check my appointment on Tuesday at 10 a.m.",
            "Book for tomorrow at half past seven",
            "Book for today at 8 a.m.",
        ):
            with self.subTest(text=text):
                self.assertIsNone(self.resolve(text)[1])

    def test_existing_appointment_requires_explicit_additional_request(self):
        self.assertIsNone(self.resolve("Book for Monday at 10 a.m.", selected=True)[1])
        _, args, _ = self.resolve("Book another appointment for Monday at 10 a.m.", selected=True)
        self.assertEqual(args["phone_e164"], "+919000000099")
