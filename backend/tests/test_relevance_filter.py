import unittest

from relevance_filter import (
    filter_relevant_chunks
)


class RelevanceFilterTests(unittest.TestCase):

    # ======================================
    # TEST 1
    # ======================================

    def test_relevant_chunk(self):

        chunks = [

            {
                "id": "chunk_1",
                "content": "Refund policy",
                "semantic_score": 0.8844
            }

        ]

        result = filter_relevant_chunks(chunks)

        self.assertTrue(result["found"])

        self.assertEqual(
            result["decision"],
            "relevant"
        )

        self.assertEqual(
            result["accepted_count"],
            1
        )

    # ======================================
    # TEST 2
    # ======================================

    def test_irrelevant_chunk(self):

        chunks = [

            {
                "id": "chunk_2",
                "semantic_score": 0.6690
            }

        ]

        result = filter_relevant_chunks(chunks)

        self.assertFalse(result["found"])

        self.assertEqual(
            result["decision"],
            "insufficient_evidence"
        )

    # ======================================
    # TEST 3
    # ======================================

    def test_roman_urdu(self):

        chunks = [

            {
                "id": "chunk_3",
                "semantic_score": 0.8098
            }

        ]

        result = filter_relevant_chunks(chunks)

        self.assertTrue(result["found"])

    # ======================================
    # TEST 4
    # ======================================

    def test_urdu(self):

        chunks = [

            {
                "id": "chunk_4",
                "semantic_score": 0.8154
            }

        ]

        result = filter_relevant_chunks(chunks)

        self.assertTrue(result["found"])

    # ======================================
    # TEST 5
    # ======================================

    def test_missing_score(self):

        chunks = [

            {
                "id": "chunk_5",
                "bm25_score": 1.25
            }

        ]

        result = filter_relevant_chunks(chunks)

        self.assertFalse(result["found"])

        self.assertEqual(
            result["rejected_count"],
            1
        )

    # ======================================
    # TEST 6
    # ======================================

    def test_empty_results(self):

        result = filter_relevant_chunks([])

        self.assertFalse(result["found"])

        self.assertEqual(
            result["decision"],
            "no_results"
        )

    # ======================================
    # TEST 7
    # ======================================

    def test_multiple_chunks(self):

        chunks = [

            {
                "id": "a",
                "semantic_score": 0.91
            },

            {
                "id": "b",
                "semantic_score": 0.86
            },

            {
                "id": "c",
                "semantic_score": 0.71
            },

            {
                "id": "d",
                "semantic_score": 0.65
            }

        ]

        result = filter_relevant_chunks(chunks)

        self.assertEqual(
            result["accepted_count"],
            2
        )

        self.assertEqual(
            result["rejected_count"],
            2
        )

        self.assertEqual(
            result["best_semantic_score"],
            0.91
        )

    # ======================================
    # TEST 8
    # ======================================

    def test_exact_threshold(self):

        chunks = [

            {
                "id": "chunk_8",
                "semantic_score": 0.80
            }

        ]

        result = filter_relevant_chunks(chunks)

        self.assertTrue(result["found"])

    # ======================================
    # TEST 9
    # ======================================

    def test_invalid_threshold(self):

        with self.assertRaises(ValueError):

            filter_relevant_chunks(
                [],
                threshold=1.5
            )

    # ======================================
    # TEST 10
    # ======================================

    def test_invalid_scores(self):

        chunks = [

            {
                "id": "a",
                "semantic_score": float("nan")
            },

            {
                "id": "b",
                "semantic_score": float("inf")
            },

            {
                "id": "c",
                "semantic_score": None
            }

        ]

        result = filter_relevant_chunks(chunks)

        self.assertFalse(result["found"])

        self.assertEqual(
            result["rejected_count"],
            3
        )


if __name__ == "__main__":

    unittest.main(verbosity=2)