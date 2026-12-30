import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from fastapi import FastAPI
from fastapi.testclient import TestClient
import database
from auth import get_current_user
from company_api import init_companies, router, CompanyCreate, new_company
from knowledge_api import router as personal


class CompanyTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        redirect = patch.object(database, "DB_PATH", Path(tmp.name) / "test.db")
        redirect.start()
        self.addCleanup(redirect.stop)
        database.init_db()
        init_companies()
        app = FastAPI()
        app.include_router(router)
        app.include_router(personal)
        self.app = app
        self.client = TestClient(app)
        self.addCleanup(self.client.close)
        self.user = "user_A"
        app.dependency_overrides[get_current_user] = lambda: {"user_id": self.user}
        self.doc = {"title": "Returns", "raw_text": "Seven days."}

    def create(self):
        company = new_company(CompanyCreate(name="Demo"), {"user_id": self.user})
        return "/companies/" + company["id"] + "/knowledge"

    def test_owner(self):
        path = self.create()
        init_companies()
        self.assertEqual(self.client.get("/companies").json()["companies"][0]["role"], "owner")
        doc = self.client.post(path, json=self.doc).json()
        self.assertEqual(self.client.get(path + "/" + doc["id"]).json()["title"], "Returns")

    def test_outsider(self):
        path = self.create()
        doc = self.client.post(path, json=self.doc).json()
        self.user = "user_B"
        self.assertEqual(self.client.get("/companies").json()["companies"], [])
        self.assertEqual(self.client.get(path).status_code, 404)
        self.assertEqual(self.client.post(path, json=self.doc).status_code, 404)
        other = self.create()
        self.assertEqual(self.client.get(other + "/" + doc["id"]).status_code, 404)

    def test_personal(self):
        self.client.post("/knowledge", json=self.doc)
        path = self.create()
        self.assertEqual(self.client.get(path).json()["count"], 0)
        self.client.post(path, json=self.doc)
        self.assertEqual(self.client.get("/knowledge").json()["count"], 1)
        self.assertEqual(self.client.get(self.create()).json()["count"], 0)

    def test_identity(self):
        self.assertEqual(self.client.post(self.create(), json={**self.doc, "tenant_id":"user_B"}).status_code, 422)
        self.app.dependency_overrides.clear()
        self.assertEqual(self.client.get("/companies").status_code, 401)


    def test_company_processing(self):
        from threading import Lock
        from types import SimpleNamespace
        from unittest.mock import Mock
        from knowledge_store import list_chunks
        a, b = self.create(), self.create()
        tenant = a.split("/")[2]
        doc = self.client.post(a, json=self.doc).json()
        suffix = "/" + doc["id"] + "/process"
        sync = Mock()
        runtime = SimpleNamespace(processing_lock=Lock(), sync_tenant_vectors=sync,
            tokenizer=SimpleNamespace(encode=lambda text, **kw: list(text),
                                      decode=lambda tokens, **kw: "".join(tokens)))
        with patch.dict("sys.modules", {"processing_api": runtime}):
            self.assertEqual(self.client.post(b + suffix).status_code, 404)
            self.user = "user_B"
            self.assertEqual(self.client.post(a + suffix).status_code, 404)
            self.user = "user_A"
            with runtime.processing_lock:
                self.assertEqual(self.client.post(a + suffix).status_code, 409)
            sync.assert_not_called()
            sync.side_effect = RuntimeError()
            with self.assertLogs("company_api", level="ERROR"):
                self.assertEqual(self.client.post(a + suffix).status_code, 500)
            sync.side_effect = None
            for _ in range(2):
                response = self.client.post(a + suffix)
                self.assertEqual(response.json(), {"status": "indexed", "chunks_count": 1})
            sync.assert_called_with(tenant)
            self.assertEqual(len(list_chunks(tenant)), 1)
            self.assertFalse(list_chunks(b.split("/")[2]))
            self.assertFalse(list_chunks(self.user))


if __name__ == "__main__":
    unittest.main(verbosity=2)
