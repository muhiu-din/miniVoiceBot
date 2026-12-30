import unittest
from unittest.mock import patch
from threading import Event
import csr
import test_company_api


class Desk(unittest.TestCase):
    create = test_company_api.CompanyTests.create

    def setUp(self):
        test_company_api.CompanyTests.setUp(self)
        csr.init_desk()
        self.app.include_router(csr.router)
        self.path = self.create().replace("/knowledge", "/desk")
        self.call = None
        model = patch("company_selector.predict", return_value="ORDER")
        self.model = model.start()
        self.addCleanup(model.stop)

    def say(self, query):
        response = self.client.post(self.path+"/turn", json={"query": query, "call_id": self.call})
        self.assertEqual(response.status_code, 200, response.text)
        self.call = response.json()["call_id"]
        return response.json()["answer"]

    def desk(self):
        return self.client.get(self.path).json()

    def test_memory_and_access(self):
        for status in ["Processing", "Delivered"]:
            self.assertEqual(self.client.put(self.path+"/records", json={
                "ref": "123", "status": status}).status_code, 200)
        self.say("where is my order")
        self.assertIn("Delivered", self.say("123"))
        self.assertIn("Delivered", self.say("check again"))
        self.assertEqual(self.desk()["metrics"]["turns"], 3)
        self.assertEqual(len(self.client.get(self.path+"/calls/"+self.call).json()), 3)
        self.path = self.create().replace("/knowledge", "/desk")
        self.assertEqual(self.client.post(self.path+"/turn", json={
            "query":"yes", "call_id":self.call}).status_code, 404)
        self.assertEqual(self.desk()["records"], [])
        self.user = "other"
        self.assertEqual(self.client.get(self.path).status_code, 404)

    def test_confirm(self):
        self.say("file a complaint")
        self.say("box damaged")
        self.say("yes but wait")
        self.assertFalse(self.desk()["records"])
        self.say("no")
        self.say("yes")
        self.assertFalse(self.desk()["records"])
        self.say("open a ticket for late delivery")
        answer = self.say("yes")
        self.say("yes")
        ticket, = self.desk()["records"]
        self.assertIn(ticket["ref"], answer)
        self.model.return_value = "TICKET"
        self.assertIn("Open", self.say(ticket["ref"]))

    def test_cancel_voice(self):
        event = Event()
        event.set()
        self.assertIsNone(csr.respond(self.path.split("/")[2], self.user, None,
                                      "order 123", "voice", event))
        self.assertFalse(self.desk()["calls"])

    def test_policy(self):
        self.model.return_value = "POLICY"
        with patch("csr.retrieve_company", return_value={
            "found": False, "passages": [], "qa_artifact": {}}):
            self.say("hours?")
        self.assertEqual(self.desk()["metrics"]["fallbacks"], 1)


    def test_voice_socket(self):
        import sys
        import time
        import numpy as np
        from types import SimpleNamespace
        from unittest.mock import Mock
        from fastapi import APIRouter
        from fastapi.testclient import TestClient
        import ws_auth

        recognizer = Mock(side_effect=[("file a complaint for damage", "en"), ("yes", "en"),
                                       ("yes", "en"), ("yes", "en")])
        modules = {
            "processing_api": SimpleNamespace(router=APIRouter()),
            "conversation": SimpleNamespace(clear_history=Mock(), stream_chat=Mock()),
            "speaker": SimpleNamespace(warmup=Mock(), synthesize=lambda *_: (np.zeros(128), 16000)),
            "transcriber": SimpleNamespace(transcribe_audio=recognizer),
        }
        payload = {"sub": self.user, "sid": "session", "exp": time.time()+60}
        with patch.dict(sys.modules, modules), patch.object(ws_auth, "AUTHORIZED_PARTIES", ["http://test"]),                 patch.object(ws_auth, "verify_token", return_value=payload):
            import api
            client = TestClient(api.app)
            self.addCleanup(client.close)
            url = "/ws?company="+self.path.split("/")[2]
            with client.websocket_connect(url, headers={"origin":"http://test"}) as ws:
                ws.send_json({"type":"auth","token":"test"})
                self.assertEqual(ws.receive_json()["type"], "authenticated")
                self.assertEqual(ws.receive_json()["status"], "ready")
                for i in range(3):
                    if i == 2:
                        ws.send_text("clear")
                        self.assertEqual(ws.receive_json()["type"], "history_cleared")
                    ws.send_bytes(b"mock audio")
                    for kind in ["transcript", "status", "text", "audio", "done"]:
                        event = ws.receive_json()
                        self.assertEqual(event["type"], kind, event)
            self.assertEqual(len(self.desk()["records"]), 1)
            self.assertEqual(self.desk()["metrics"]["calls"], 2)
            payload["sub"] = "outsider"
            with client.websocket_connect(url, headers={"origin":"http://test"}) as ws:
                ws.send_json({"type":"auth","token":"test"})
                ws.receive_json()
                self.assertEqual(ws.receive()["code"], 4403)

            self.client.put(self.path+"/activate").raise_for_status()
            self.app.include_router(csr.portal)
            self.user = "outsider"
            org = self.path.split("/")[2]
            self.client.post("/support/account",json={"role":"customer"}).raise_for_status()
            self.client.put("/support/destination/"+org).raise_for_status()
            result = self.client.post("/support/turn", json={
                "company": org, "query": "File a complaint for missing delivery"})
            cid = result.json()["call_id"]
            with client.websocket_connect(url+"&call="+cid, headers={"origin":"http://test"}) as ws:
                ws.send_json({"type":"auth","token":"test"})
                self.assertEqual(ws.receive_json()["type"], "authenticated")
                self.assertEqual(ws.receive_json()["status"], "ready")
                ws.send_bytes(b"mock audio")
                for kind in ["transcript", "status", "text", "audio", "done"]:
                    event = ws.receive_json()
                    self.assertEqual(event["type"], kind)
                    if kind == "text":
                        self.assertIn("TKT-", event["text"])
            self.user = "user_A"
            self.assertEqual(self.desk()["calls"][0]["channel"], "mixed")
            for invalid in ["/ws", url, url+"&call="+cid]:
                payload["sub"] = "another_customer"
                with client.websocket_connect(invalid, headers={"origin":"http://test"}) as ws:
                    ws.send_json({"type":"auth","token":"test"})
                    ws.receive_json()
                    self.assertEqual(ws.receive()["code"], 4403)

    def test_concurrent_confirmations(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Barrier
        from fastapi import HTTPException
        self.say("file a complaint about damaged goods")
        barrier = Barrier(2)
        decide = csr.decide

        def synchronize(*args):
            result = decide(*args)
            barrier.wait(timeout=5)
            return result

        def confirm(_):
            try:
                csr.respond(self.path.split("/")[2], self.user, self.call, "yes")
                return 200
            except HTTPException as exc:
                return exc.status_code

        with patch("csr.decide", side_effect=synchronize), ThreadPoolExecutor(2) as pool:
            self.assertEqual(sorted(pool.map(confirm, range(2))), [200, 409])
        self.assertEqual(len(self.desk()["records"]), 1)
        self.assertEqual(self.desk()["metrics"]["turns"], 2)

    def test_ticket_number_followup(self):
        self.model.return_value = "TICKET"
        self.client.put(self.path+"/records", json={"ref":"TKT-42", "status":"Resolved"})
        self.say("where is my ticket?")
        self.assertIn("Resolved", self.say("42"))
