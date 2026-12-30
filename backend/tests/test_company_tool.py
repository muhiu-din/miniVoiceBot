import json
import unittest

from unittest.mock import Mock

from pydantic import ValidationError

from langchain_core.messages import ToolMessage

from langchain_core.utils.function_calling import (
    convert_to_openai_tool
)

from company_tool import build_company_tool


class CompanyToolTests(unittest.TestCase):

    # ======================================
    # INITIALIZATION
    # ======================================

    def setUp(self):

        self.retrieval_result = {

            "found": True,

            "passages": [

                {

                    "chunk_id": "chunk_001",

                    "document_id": "doc_001",

                    "content": (
                        "Refunds are processed within "
                        "5 to 7 business days."
                    ),

                    "semantic_score": 0.8911

                }

            ],

            "qa_artifact": {

                "decision": "relevant",

                "threshold": 0.80,

                "best_semantic_score": 0.8911,

                "accepted_count": 1

            }

        }

        self.search = Mock(

            return_value=self.retrieval_result

        )

        self.tool = build_company_tool(
            self.search
        )

    # ======================================
    # HELPER FUNCTION
    # ======================================

    def invoke_tool(self, query):

        return self.tool.invoke({

            "name": self.tool.name,

            "args": {

                "query": query

            },

            "id": "call_test_001",

            "type": "tool_call"

        })

    # ======================================
    # TEST 1: TOOL NAME
    # ======================================

    def test_tool_name(self):

        self.assertEqual(

            self.tool.name,

            "search_company_knowledge"

        )

    # ======================================
    # TEST 2: INPUT SCHEMA
    # ======================================

    def test_tool_schema(self):

        schema = convert_to_openai_tool(
            self.tool
        )

        properties = (

            schema["function"]
            ["parameters"]
            ["properties"]

        )

        self.assertEqual(

            set(properties),

            {"query"}

        )

        self.assertNotIn(

            "tenant_id",

            properties

        )

        self.assertNotIn(

            "company_id",

            properties

        )

    # ======================================
    # TEST 3: SUCCESSFUL RETRIEVAL
    # ======================================

    def test_successful_retrieval(self):

        result = self.invoke_tool(
            "How long does a refund take?"
        )

        self.assertIsInstance(
            result,
            ToolMessage
        )

        content = json.loads(
            result.content
        )

        self.assertTrue(
            content["found"]
        )

        self.assertEqual(

            len(content["passages"]),

            1

        )

        self.assertIn(

            "5 to 7 business days",

            content["passages"][0]

        )

        self.search.assert_called_once_with(

            "How long does a refund take?"

        )

    # ======================================
    # TEST 4: QA ARTIFACT
    # ======================================

    def test_qa_artifact(self):

        result = self.invoke_tool(
            "What is the refund policy?"
        )

        artifact = result.artifact

        self.assertEqual(

            artifact["retrieval"]["decision"],

            "relevant"

        )

        self.assertEqual(

            artifact["sent_chunk_ids"],

            ["chunk_001"]

        )

    # ======================================
    # TEST 5: METADATA SEPARATION
    # ======================================

    def test_metadata_separation(self):

        result = self.invoke_tool(
            "What is the refund policy?"
        )

        self.assertNotIn(
            "semantic_score",
            result.content
        )

        self.assertNotIn(
            "chunk_001",
            result.content
        )

        self.assertNotIn(
            "doc_001",
            result.content
        )

    # ======================================
    # TEST 6: NO EVIDENCE
    # ======================================

    def test_no_evidence(self):

        self.search.return_value = {

            "found": False,

            "passages": [],

            "qa_artifact": {

                "decision": "insufficient_evidence"

            }

        }

        result = self.invoke_tool(
            "Do you offer free shipping?"
        )

        content = json.loads(
            result.content
        )

        self.assertFalse(
            content["found"]
        )

        self.assertEqual(
            content["passages"],
            []
        )

        self.assertEqual(

            result.artifact["sent_chunk_ids"],

            []

        )

    # ======================================
    # TEST 7: EMPTY QUERY
    # ======================================

    def test_empty_query(self):

        with self.assertRaises(
            ValidationError
        ):

            self.invoke_tool("   ")

        self.search.assert_not_called()

    # ======================================
    # TEST 8: UNAUTHORIZED INPUT FIELD
    # ======================================

    def test_tenant_injection(self):

        with self.assertRaises(
            ValidationError
        ):

            self.tool.invoke({

                "query": "Return policy",

                "tenant_id": "other_company"

            })

        self.search.assert_not_called()

    # ======================================
    # TEST 9: EVIDENCE LIMIT
    # ======================================

    def test_evidence_limit(self):

        self.search.return_value = {

            "found": True,

            "passages": [

                {

                    "chunk_id": f"chunk_{i}",

                    "content": f"Policy {i}"

                }

                for i in range(10)

            ],

            "qa_artifact": {

                "accepted_count": 10

            }

        }

        result = self.invoke_tool(
            "Tell me your policies."
        )

        content = json.loads(
            result.content
        )

        self.assertEqual(

            len(content["passages"]),

            3

        )

        self.assertEqual(

            len(
                result.artifact["sent_chunk_ids"]
            ),

            3

        )

    # ======================================
    # TEST 10: COMPANY TOOL ISOLATION
    # ======================================

    def test_company_isolation(self):

        def company_a_search(query):

            return {

                "found": True,

                "passages": [

                    {

                        "chunk_id": "a1",

                        "content": "Returns within 14 days."

                    }

                ],

                "qa_artifact": {}

            }

        def company_b_search(query):

            return {

                "found": True,

                "passages": [

                    {

                        "chunk_id": "b1",

                        "content": "Returns within 30 days."

                    }

                ],

                "qa_artifact": {}

            }

        tool_a = build_company_tool(
            company_a_search
        )

        tool_b = build_company_tool(
            company_b_search
        )

        result_a = tool_a.invoke({

            "query": "Return policy?"

        })

        result_b = tool_b.invoke({

            "query": "Return policy?"

        })

        self.assertIn(
            "14 days",
            result_a
        )

        self.assertNotIn(
            "30 days",
            result_a
        )

        self.assertIn(
            "30 days",
            result_b
        )

        self.assertNotIn(
            "14 days",
            result_b
        )


if __name__ == "__main__":

    unittest.main(verbosity=2)