import unittest
from unittest.mock import patch
import test_portal
from ticket_workflow import ticket_action


class Tickets(unittest.TestCase):
    setUp = test_portal.Portal.setUp
    create = test_portal.Portal.create
    profile = test_portal.Portal.profile
    send = test_portal.Portal.send

    @patch("company_selector.predict", side_effect=AssertionError("Wrongly routed as lookup"))
    def test_return_and_generate(self, _):
        first = self.send("The order was received and damaged so what can I do?").json()
        cid = first["call_id"]
        draft = self.send("I want to return my order and generate a ticket", cid).json()
        self.assertIn("damaged", draft["pending"])
        self.assertIn("return my order", draft["pending"])
        self.assertNotIn("TKT-", draft["answer"])
        self.assertTrue(self.send("Yes but wait",cid).json()["pending"])
        result = self.send("Yes, please.",cid).json()
        self.assertRegex(result["answer"], r"TKT-[0-9]{10}")
        self.assertIn("damaged", self.send("check my ticket",cid).json()["answer"])
        self.assertIn("damaged", self.send("I want my ticket status", cid).json()["answer"])
        self.assertIn("damaged", self.send("check my open ticket", cid).json()["answer"])
        self.user = "other_customer"
        self.assertIn("no tickets", self.send("Show my tickets").json()["answer"])
        self.user = self.owner
        rows = self.client.get(self.path).json()["records"]
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["origin"], cid)
        self.assertEqual(rows[0]["customer"], self.code)

    def test_direct_request(self):
        for text in ("I want to return my order and generate a ticket",
                     "I want to return my order. Will you generate the ticket or should I?",
                     "Can you create a support ticket for my broken phone?",
                     "My parcel never arrived, please open a case"):
            with self.subTest(text=text):
                response = self.send(text).json()
                self.assertTrue(response["pending"])
                self.assertIsNone(self.send("cancel",response["call_id"]).json()["pending"])
        self.user = self.owner
        self.assertEqual(self.client.get(self.path).json()["records"], [])

    def test_missing_details(self):
        for text in ("Create a support ticket", "Can you generate a ticket for me?",
                     "I need a ticket","ticket bana do","ٹکٹ بنا دیں"):
            with self.subTest(text=text):
                state = {}
                ticket_action(text,state)
                self.assertTrue(state["describe"])
                ticket_action("my box is broken",state)
                self.assertEqual(state["pending"], "my box is broken")

    def test_status_policy_negation(self):
        for text in ("check ticket TKT-501","Can I return a damaged product?",
                     "What is the return policy?", "How do I create a ticket?",
                     "Don't open a ticket", "My order is broken but do not open a ticket"):
            state = {}
            ticket_action(text,state)
            self.assertFalse(state)
