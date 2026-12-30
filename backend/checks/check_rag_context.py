from unittest.mock import patch

from rag_context import (

    requires_personal_knowledge,

    build_rag_context
)


def run_tests():


    # ============================
    # QUERY ROUTING
    # ============================

    assert requires_personal_knowledge(
        "What are my skills?"
    )


    assert requires_personal_knowledge(
        "Where do I study?"
    )


    assert not requires_personal_knowledge(
        "What is artificial intelligence?"
    )


    print("PASS: Personal and general query routing")


    # ============================
    # GENERAL QUESTION
    # ============================

    with patch(
        "rag_context.hybrid_retrieve"
    ) as mock_retrieve:


        result = build_rag_context(

            "user_A",

            "What is Python?"
        )


        assert result["mode"] == "general"

        assert result["context"] == "[]"


        mock_retrieve.assert_not_called()


    print("PASS: General question skips retrieval")


    # ============================
    # NO AUTHENTICATED TENANT
    # ============================

    with patch(
        "rag_context.hybrid_retrieve"
    ) as mock_retrieve:


        result = build_rag_context(

            None,

            "What are my skills?"
        )


        assert result["context"] == "[]"


        mock_retrieve.assert_not_called()


    print("PASS: No private retrieval without tenant")


    # ============================
    # PERSONAL RETRIEVAL
    # ============================

    with patch(

        "rag_context.hybrid_retrieve",

        return_value=[

            {

                "id": "chunk_001",

                "document_id": "doc_001",

                "content":
                    "The user specializes in Python.",

                "rrf_score": 0.032787,

                "bm25_score": 2.81,

                "semantic_score": 0.91
            }

        ]

    ) as mock_retrieve:


        result = build_rag_context(

            "user_A",

            "What are my skills?"
        )


        assert result["mode"] == "personal"


        assert "Python" in result["context"]


        assert len(result["sources"]) == 1


        mock_retrieve.assert_called_once_with(

            tenant_id="user_A",

            query="What are my skills?",

            top_k=5
        )


        print("\nGENERATED CONTEXT:")

        print(result["context"])


    print("\nPASS: Tenant identity forwarded")

    print("PASS: Personal context generated")


    print("\nAll RAG context tests passed!")


if __name__ == "__main__":

    run_tests()