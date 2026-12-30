import unittest
from unittest.mock import patch

import csr
import test_company_api


class Portal(unittest.TestCase):
    create = test_company_api.CompanyTests.create

    def setUp(self):
        test_company_api.CompanyTests.setUp(self)
        csr.init_desk()
        self.app.include_router(csr.portal)
        self.app.include_router(csr.router)
        self.path = self.create().replace("/knowledge", "/desk")
        self.org = self.path.split("/")[2]
        self.other = self.create().replace("/knowledge", "/desk")
        self.owner = self.user
        self.assertIsNone(self.profile()["active"])
        self.assertEqual(self.client.put(self.path+"/activate").status_code, 200)
        self.user = "customer_one"
        self.code = self.profile()["code"]

    def profile(self):
        if self.client.get("/support").json()["role"] == "choose":
            self.client.post("/support/account",json={"role":"customer"}).raise_for_status()
            self.client.put("/support/destination/"+self.org).raise_for_status()
        return self.client.get("/support").json()

    def send(self, text, call=None):
        self.profile()
        return self.client.post("/support/turn", json={
            "company": self.org, "query": text, "call_id": call})

    def test_permissions(self):
        self.assertEqual(self.profile()["role"], "customer")
        self.assertNotIn("companies", self.profile())
        self.assertEqual(self.client.post("/companies", json={"name":"Hijack"}).status_code, 405)
        self.assertEqual(self.client.put(self.other+"/activate").status_code, 404)
        self.assertEqual(self.client.get(self.path).status_code, 404)
        self.assertEqual(self.client.get(self.path+"/calls/random").status_code, 404)
        self.assertEqual(self.client.put(self.path+"/records", json={"ref":"123","status":"OK"}).status_code, 404)
        self.assertEqual(self.client.post(self.path.replace("/desk","/knowledge"),json=self.doc).status_code,404)
        self.assertEqual(self.client.post("/support/turn", json={
            "company":self.org,"query":"yes","role":"owner"}).status_code, 422)
        self.user = self.owner
        self.assertEqual(self.profile()["role"], "owner")
        self.assertEqual(self.client.post("/companies", json={"name":"Extra"}).status_code,405)
        self.client.put(self.other+"/activate")
        self.user = "customer_one"
        self.assertEqual(self.send("hello").status_code,403)
        self.assertNotEqual(self.profile()["code"],self.code)

    @patch("company_selector.predict",return_value="ORDER")
    def test_records(self, model):
        self.user = self.owner
        order = {"ref":"42","status":"Delivered","customer":self.code}
        self.assertEqual(self.client.put(self.path+"/records",json=order).status_code,200)
        self.assertEqual(self.client.put(self.other+"/records",json=order).status_code,422)
        self.user = "customer_one"
        reply = self.send("Order 42").json()
        self.assertEqual(set(reply), {"answer","call_id","pending","created"})
        self.assertIn("Delivered",reply["answer"])
        self.user = "customer_two"
        self.assertNotIn("Delivered",self.send("Order 42").json()["answer"])
        self.assertEqual(self.send("Order 42",reply["call_id"]).status_code,404)
        self.assertEqual(self.client.get(f"/support/{self.org}/conversations/"+reply["call_id"]).status_code,404)

    def test_mixed_conversation(self):
        cid = self.send("File a complaint about a damaged parcel").json()["call_id"]
        result = csr.respond(self.org,self.user,cid,"yes","voice",customer=self.code)
        messages = self.client.get(f"/support/{self.org}/conversations/"+cid).json()
        self.assertEqual(set(messages[0]),{"question","answer","pending","created"})
        self.assertEqual(messages[1]["answer"],result["answer"])
        self.user = self.owner
        data = self.client.get(self.path).json()
        self.assertEqual(data["calls"][0]["channel"],"mixed")
        self.assertEqual(data["calls"][0]["customer"],self.code)
        ticket, = data["records"]
        self.assertEqual(ticket["customer"],self.code)
        ticket = {k:ticket[k] for k in ("ref","status","detail","customer")}
        ticket["status"]="Resolved"
        self.assertEqual(self.client.put(self.path+"/records",json=ticket).status_code,200)
        with patch("company_selector.predict",return_value="TICKET"):
            self.user="customer_two"
            self.assertNotIn("Resolved",self.send(ticket["ref"]).json()["answer"])
            self.user="customer_one"
            self.assertIn("Resolved",self.send(ticket["ref"]).json()["answer"])

    def test_correction_history_and_disconnect(self):
        call = self.send("File a complaint about delivery").json()["call_id"]
        edited = self.send("Correct: My box was opened", call).json()
        self.assertEqual(edited["pending"], "My box was opened")
        self.send("yes", call)
        path = f"/support/{self.org}/conversations"
        self.assertEqual(self.client.get(path).json()[0]["id"], call)
        self.user = "someone_else"
        self.profile()
        self.assertEqual(self.client.get(path).json(), [])
        self.user = self.owner
        ticket, = self.client.get(self.path).json()["records"]
        self.assertEqual(ticket["origin"], call)
        self.assertEqual(ticket["detail"], "My box was opened")
        self.client.delete(self.path+"/activate").raise_for_status()
        self.user = "customer_one"
        self.assertIsNone(self.profile()["company"])
        self.assertEqual(self.client.get(path).status_code, 403)

    def test_document_lifecycle(self):
        from types import SimpleNamespace
        from threading import Lock
        import sys
        self.user = self.owner
        path = self.path.replace("/desk", "/knowledge")
        doc = self.client.post(path, json=self.doc).json()
        target = path+"/"+doc["id"]
        self.assertEqual(self.client.put(target, json={**self.doc, "raw_text":"Revised"}).status_code,200)
        self.user = "someone_else"
        self.assertEqual(self.client.delete(target).status_code,404)
        self.assertEqual(self.client.put(target,json=self.doc).status_code,404)
        self.user = self.owner
        runtime=SimpleNamespace(processing_lock=Lock(), sync_tenant_vectors=lambda *_:None)
        with patch.dict(sys.modules, {"processing_api":runtime}):
            self.client.delete(target).raise_for_status()
        self.assertEqual(self.client.get(path).json()["documents"],[])

    def test_customer_cannot_reassign_a_reference(self):
        other_code = self.code
        self.user = "second"
        code = self.profile()["code"]
        self.user = self.owner
        url = self.path+"/records"
        data = {"customer":code,"ref":"321","status":"Packed"}
        self.client.put(url,json=data).raise_for_status()
        self.assertEqual(self.client.put(url,json={**data,"customer":other_code}).status_code,409)
        self.assertEqual(self.client.put(url,json={**data,"customer":None}).status_code,409)


class Provisioning(unittest.TestCase):
    setUp = test_company_api.CompanyTests.setUp

    @patch.dict("os.environ",{"MINIVOICEBOT_OWNER_ID":"user_A"})
    def test_only_designated_first_owner(self):
        self.app.include_router(csr.portal)
        self.user = "customer"
        path = "/companies/initialize"
        self.assertEqual(self.client.post(path,json={"name":"No"}).status_code,403)
        self.user = "user_A"
        self.assertEqual(self.client.get("/support").json()["role"],"setup")
        self.assertEqual(self.client.post(path,json={"name":"First"}).status_code,201)
        self.assertEqual(self.client.post(path,json={"name":"Duplicate"}).status_code,403)
