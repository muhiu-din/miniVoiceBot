import unittest
import csr
import test_company_api
from database import get_db


class AccountRoles(unittest.TestCase):
    def setUp(self):
        test_company_api.CompanyTests.setUp(self)
        csr.init_desk()
        self.app.include_router(csr.portal)
        self.app.include_router(csr.router)

    def profile(self):
        return self.client.get("/support").json()

    def register(self, name):
        response = self.client.post("/support/account",json={"role":"company","name":name})
        self.assertEqual(response.status_code,201)
        return response.json()["id"]

    def connect(self, org):
        self.client.put(f"/companies/{org}/desk/activate").raise_for_status()

    def test_role_lock(self):
        self.assertEqual(self.profile(), {"role":"choose"})
        self.client.post("/support/account",json={"role":"customer"}).raise_for_status()
        self.assertEqual(self.client.post("/companies/add",json={"name":"Test"}).status_code,403)
        self.assertEqual(self.client.post("/support/account",json={"role":"company","name":"Test"}).status_code,409)
        self.assertEqual(self.profile()["role"],"customer")
        self.user = "owner"
        first = self.register("Test")
        self.connect(first)
        self.client.post("/companies/add",json={"name":"Another"}).raise_for_status()
        self.assertEqual(len(self.profile()["companies"]),2)
        self.assertEqual(self.profile()["active"],first)
        self.assertEqual(self.client.post("/support/account",json={"role":"customer"}).status_code,409)

    def test_independent_owners(self):
        first = self.register("Shop")
        self.connect(first)
        self.user = "owner_two"
        second = self.register("Shop")
        self.assertEqual(self.client.put(f"/companies/{first}/desk/activate").status_code,404)
        self.connect(second)
        self.user = "shopper"
        self.client.post("/support/account",json={"role":"customer"}).raise_for_status()
        self.assertEqual(len(self.profile()["options"]),2)
        self.client.put("/support/destination/"+first).raise_for_status()
        code = self.profile()["code"]
        self.client.put("/support/destination/"+second).raise_for_status()
        self.assertNotEqual(self.profile()["code"], code)
        self.assertEqual(self.client.get(f"/support/{first}/conversations").status_code,403)
        self.user = "user_A"
        self.assertEqual(self.profile()["active"],first)

    def test_upgrade(self):
        first = self.register("Shop")
        with get_db() as db:
            db.execute("INSERT INTO support_settings VALUES(1,?)",(first,))
            db.execute("INSERT INTO support_customers VALUES(?,?,?)",(first,"shopper","C-123456789ABC"))
            db.execute("DELETE FROM support_accounts")
        csr.init_desk()
        self.assertEqual(self.profile()["active"],first)
        self.user = "shopper"
        self.assertEqual(self.profile()["code"],"C-123456789ABC")
        self.user = "user_A"
        self.client.delete(f"/companies/{first}/desk/activate").raise_for_status()
        csr.init_desk()
        self.assertIsNone(self.profile()["active"])
