import unittest
from unittest.mock import patch
import test_portal
import csr
from database import get_db
from service_checks import digits, order_request, evaluate


class FollowUp(unittest.TestCase):
    create = test_portal.Portal.create
    profile = test_portal.Portal.profile
    send = test_portal.Portal.send
    # Only reuse the portal fixture, with an assigned order.
    def setUp(self):
        test_portal.Portal.setUp(self)
        csr.save_record(csr.Record(ref="1005", customer=self.code, status="Refunded"),self.org)

    @patch("company_selector.predict", side_effect=AssertionError("Avoid guessing on an explicit reference"))
    def test_refund_dispute(self, _):
        reply = self.send("Can I please check my order status?").json()
        call = reply["call_id"]
        self.assertIn("order ID",reply["answer"])
        for q in ("1-0-0-5","check my order status 1005","order 1005"):
            self.assertIn("Refunded",self.send(q,call).json()["answer"])
        reply = self.send("I didn't receive the payment",call).json()
        self.assertIn("1005",reply["pending"])
        self.assertIn("trace",reply["answer"])
        self.assertEqual(len(csr.dashboard(self.org)["records"]),1)
        self.assertIn("TKT-",self.send("Yes",call).json()["answer"])
        self.assertEqual(len(csr.dashboard(self.org)["records"]),2)
        self.assertEqual(csr.dashboard(self.org)["calls"][0]["flagged"],0)

    def test_recheck_existing(self):
        cid = self.send("Check order 1005").json()["call_id"]
        with get_db() as db:
            db.execute("""UPDATE desk_turns SET question='1-0-0-5',route='greeting',score=100,
                review_score=NULL WHERE call_id=?""",(cid,))
        csr.init_desk()
        self.assertEqual(csr.dashboard(self.org)["calls"][0]["flagged"],1)
        self.assertIn("Greeting",csr.transcript(cid,self.org)[0]["flags"][0])


class Checks(unittest.TestCase):
    def test_ids(self):
        for value in ("1005","1 0 0 5","1-0-0-5","one zero oh five"):
            self.assertEqual(digits(value),"1005")
            self.assertEqual(order_request("check my order status "+value),"1005")
        for value in ("1005 1006","2026-01-01","1005/1006","1 and 2"):
            self.assertIsNone(digits(value))

    def test_flags(self):
        previous = {"route":"get_order_status","outcome":"answered"}
        turn = {"route":"missing_order_id","outcome":"clarify","question":"I didn't receive the payment","ms":30}
        self.assertIn("Lost order context", evaluate(turn,previous)[1][0])
        turn["question"] = "check my order status 1005"
        self.assertEqual(len(evaluate(turn,turn)[1]),2)
        turn.update(question="check my order status",ms=3500)
        self.assertEqual(evaluate(turn)[0],90)
