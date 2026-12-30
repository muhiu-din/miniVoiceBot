import unittest
from unittest.mock import Mock
from company_generator import generate_company_response
from csr_language import FALLBACK_RESPONSES, LANGUAGE_INSTRUCTIONS

class LanguageTests(unittest.TestCase):
    def test_three_languages(self):
        questions = {
            "english": "How long does a refund take?",
            "roman_urdu": "Mera refund kitne din mein ayega?",
            "urdu": "\u0645\u06cc\u0631\u0627 \u0631\u06cc\u0641\u0646\u0688",
        }
        for lang, question in questions.items():
            with self.subTest(language=lang):
                model = Mock(return_value="INSUFFICIENT_EVIDENCE")
                result = generate_company_response(question, {"found": False}, model)
                model.assert_not_called()
                self.assertEqual(result["answer"], FALLBACK_RESPONSES[lang])
                hit = {"found": True, "passages": [{"content": "Policy text"}]}
                result = generate_company_response(question, hit, model)
                model.assert_called_once()
                prompt = model.call_args.args[0].to_messages()[0].content
                self.assertIn(LANGUAGE_INSTRUCTIONS[lang], prompt)
                self.assertEqual(result["target_language"], lang)
                self.assertEqual(result["generation_mode"], "model_abstained")
                self.assertEqual(result["answer"], FALLBACK_RESPONSES[lang])
