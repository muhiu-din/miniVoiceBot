import unittest
from speech_text import normalize_refs, speech_parts
from ticket_workflow import ticket_action


class VoiceCommands(unittest.TestCase):
    def test_spoken_refs(self):
        self.assertEqual(normalize_refs("Order one oh zero two"), "order 1002")
        self.assertEqual(normalize_refs("Check ticket T K T two zero zero one"), "Check ticket TKT-2001")
        self.assertEqual(normalize_refs("ticket number 0 2 3 4"), "ticket TKT-0234")
        self.assertEqual(normalize_refs("order 1002 1003"), "order 1002 1003")

    def test_speak_numbers(self):
        parts = list(speech_parts("TKT-0203. Refund within 14 days. Shipping costs 250 rupees."))
        self.assertIn("zero two zero three", parts[0][0])
        self.assertIn("fourteen days", parts[0][0])
        self.assertIn("two hundred fifty rupees", parts[0][0])

    def test_mixed_language(self):
        self.assertEqual([lang for _,lang in speech_parts("Ticket: میرا فون خراب ہے. Confirm?")], ["en","ur","en"])

    def test_update_requires_new_confirmation(self):
        state = {"pending":"My order is missing"}
        ticket_action("Change it till my screen is broken.", state)
        ticket_action("Also add order 1002", state)
        self.assertEqual(state["pending"], "my screen is broken. order 1002")
        self.assertEqual(ticket_action("Yes, but wait",state)[0], "confirmation")
        self.assertEqual(ticket_action("Yes please submit it",state)[0], "create_ticket")
        self.assertEqual(ticket_action("No, cancel it.",state)[0], "cancel")
        self.assertFalse(state)
