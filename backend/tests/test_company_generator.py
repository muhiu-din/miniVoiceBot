import unittest

from unittest.mock import Mock

from company_generator import (

    generate_company_response,

    prepare_company_evidence,

    NO_EVIDENCE_RESPONSE

)


class CompanyGeneratorTests(unittest.TestCase):

    def setUp(self):

        self.retrieval = {

            "found": True,

            "passages": [

                {

                    "chunk_id": "chunk_001",

                    "document_id": "doc_001",

                    "content": (
                        "Refunds are processed within "
                        "5 to 7 business days."
                    ),

                    "semantic_score": 0.89

                }

            ]

        }

    # ======================================
    # TEST 1: GROUNDED GENERATION
    # ======================================

    def test_grounded_generation(self):

        model = Mock(

            return_value=(
                "Your refund takes "
                "5 to 7 business days."
            )

        )

        result = generate_company_response(

            question="How long does a refund take?",

            retrieval_result=self.retrieval,

            generate_fn=model

        )

        self.assertTrue(
            result["llm_called"]
        )

        self.assertEqual(
            result["llm_calls"],
            1
        )

        self.assertEqual(
            result["generation_mode"],
            "grounded_generation"
        )

        model.assert_called_once()

    # ======================================
    # TEST 2: NO EVIDENCE
    # ======================================

    def test_no_evidence(self):

        model = Mock()

        result = generate_company_response(

            question="What is the capital of Pakistan?",

            retrieval_result={

                "found": False,

                "passages": []

            },

            generate_fn=model

        )

        self.assertFalse(
            result["llm_called"]
        )

        self.assertEqual(
            result["answer"],
            NO_EVIDENCE_RESPONSE
        )

        model.assert_not_called()

    # ======================================
    # TEST 3: MODEL ABSTENTION
    # ======================================

    def test_model_abstention(self):

        model = Mock(
            return_value="INSUFFICIENT_EVIDENCE"
        )

        result = generate_company_response(

            question="Will I receive cash or bank transfer?",

            retrieval_result=self.retrieval,

            generate_fn=model

        )

        self.assertEqual(

            result["generation_mode"],

            "model_abstained"

        )

        self.assertEqual(

            result["answer"],

            NO_EVIDENCE_RESPONSE

        )

    # ======================================
    # TEST 4: EMPTY MODEL RESPONSE
    # ======================================

    def test_empty_response(self):

        model = Mock(
            return_value=""
        )

        result = generate_company_response(

            question="When will I get my refund?",

            retrieval_result=self.retrieval,

            generate_fn=model

        )

        self.assertEqual(

            result["generation_mode"],

            "model_abstained"

        )

    # ======================================
    # TEST 5: INVALID QUESTION
    # ======================================

    def test_empty_question(self):

        with self.assertRaises(ValueError):

            generate_company_response(

                question="   ",

                retrieval_result=self.retrieval,

                generate_fn=Mock()

            )

    # ======================================
    # TEST 6: EVIDENCE LIMIT
    # ======================================

    def test_evidence_limit(self):

        passages = [

            {
                "content": f"Policy number {i}"
            }

            for i in range(10)

        ]

        evidence = prepare_company_evidence(
            passages
        )

        self.assertEqual(
            len(evidence),
            3
        )

    # ======================================
    # TEST 7: PROMPT CONTENT
    # ======================================

    def test_prompt_contains_evidence(self):

        model = Mock(
            return_value="Refunds take 5 to 7 days."
        )

        generate_company_response(

            question="When will I get my refund?",

            retrieval_result=self.retrieval,

            generate_fn=model

        )

        prompt_value = model.call_args.args[0]

        messages = prompt_value.to_messages()

        self.assertEqual(
            len(messages),
            2
        )

        self.assertIn(

            "5 to 7 business days",

            messages[1].content

        )

        self.assertIn(

            "When will I get my refund?",

            messages[1].content

        )

    # ======================================
    # TEST 8: INVALID EVIDENCE
    # ======================================

    def test_invalid_evidence(self):

        model = Mock()

        result = generate_company_response(

            question="What is your refund policy?",

            retrieval_result={

                "found": True,

                "passages": [

                    {"content": ""},

                    {"content": None},

                    {}

                ]

            },

            generate_fn=model

        )

        self.assertFalse(
            result["llm_called"]
        )

        model.assert_not_called()


if __name__ == "__main__":

    unittest.main(verbosity=2)