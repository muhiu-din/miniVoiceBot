import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

import test_company_api
from knowledge_store import list_chunks, save_processed_knowledge


class CompanyIntegration(unittest.TestCase):
    setUp = test_company_api.CompanyTests.setUp
    create = test_company_api.CompanyTests.create

    def test_authorized_tool(self):
        a, b = self.create(), self.create()
        rows = []
        for path, days in [(a, 14), (b, 30)]:
            tenant = path.split("/")[2]
            text = f"Returns within {days} days."
            doc = self.client.post(path, json={**self.doc, "raw_text": text}).json()
            save_processed_knowledge(tenant_id=tenant, document_id=doc["id"],
                                     source_text=text, facts=[], chunks=[text])
            rows.extend(list_chunks(tenant))

        # Even if the vector backend returns both companies, SQL ownership must win.
        vectors = Mock(return_value=[dict(row, semantic_score=0.91) for row in rows])
        import sys
        with patch.dict(sys.modules, {"vector_store": SimpleNamespace(search_vectors=vectors)}):
            for module in ("hybrid_retriever", "vector_retriever"):
                sys.modules.pop(module, None)
            body = {"query": "How many days for returns?"}
            for path, days in [(a, 14), (b, 30), (a, 14)]:
                r = self.client.post(path+"/tool", json=body)
                self.assertEqual(r.status_code, 200, r.text)
                data = r.json()
                self.assertEqual(data["model_content"], {
                    "found": True, "passages": [f"Returns within {days} days."]})
                self.assertEqual(data["llm_calls"], 0)
                direct = self.client.post(path+"/search", json=body).json()
                self.assertEqual(data["qa_artifact"]["retrieval"], direct["qa_artifact"])
                self.assertEqual(data["qa_artifact"]["sent_chunk_ids"],
                                 [direct["passages"][0]["chunk_id"]])
            vectors.return_value = [dict(row, semantic_score=0.5) for row in rows]
            rejected = self.client.post(a+"/tool", json=body).json()
            self.assertEqual(rejected["model_content"], {"found": False, "passages": []})
            self.assertEqual(self.client.post(a+"/ask", json=body).json()["llm_calls"], 0)
            vectors.reset_mock()
            self.assertEqual(self.client.post(a+"/tool",json={**body,"tenant_id":"x"}).status_code,422)
            self.user = "outsider"
            self.assertEqual(self.client.post(a+"/tool",json=body).status_code,404)
            vectors.assert_not_called()


if __name__ == "__main__":
    unittest.main(verbosity=2)
