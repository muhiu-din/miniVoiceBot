import json

from unittest.mock import patch

from langchain_core.messages import ToolMessage

from langchain_core.utils.function_calling import (
    convert_to_openai_tool
)

from csr_rag_tools import (
    create_personal_knowledge_tool
)


# ==========================================
# 1. SYNTHETIC RETRIEVAL DATA
# ==========================================

TEST_KNOWLEDGE = {

    "customer_A": [
        {
            "id": 101,
            "document_id": 1,
            "content": (
                "My name is Ahmed. "
                "My preferred language is Urdu."
            ),
            "rrf_score": 0.0327,
            "bm25_score": 4.72,
            "semantic_score": 0.89
        }
    ],

    "customer_B": [
        {
            "id": 202,
            "document_id": 2,
            "content": (
                "My name is Sara. "
                "My preferred language is English."
            ),
            "rrf_score": 0.0319,
            "bm25_score": 3.95,
            "semantic_score": 0.86
        }
    ],

    "customer_C": []
}


# ==========================================
# 2. SIMULATED HYBRID RETRIEVER
# ==========================================

def mock_hybrid_retrieve(
    tenant_id: str,
    query: str,
    top_k: int = 5
):

    print("\nRETRIEVAL REQUEST")

    print("Tenant:", tenant_id)
    print("Query:", query)
    print("Top K:", top_k)

    return TEST_KNOWLEDGE.get(
        tenant_id,
        []
    )[:top_k]


# ==========================================
# 3. INVOKE TOOL WITH A TOOL CALL ID
# ==========================================

def execute_knowledge_tool(
    knowledge_tool,
    query: str,
    call_id: str
):

    result = knowledge_tool.invoke({
        "type": "tool_call",
        "name": knowledge_tool.name,
        "args": {
            "query": query
        },
        "id": call_id
    })

    assert isinstance(result, ToolMessage)

    print("\nMODEL CONTENT:")

    print(
        json.dumps(
            json.loads(result.content),
            indent=4,
            ensure_ascii=False
        )
    )

    print("\nQA ARTIFACT:")

    print(
        json.dumps(
            result.artifact,
            indent=4,
            ensure_ascii=False
        )
    )

    return result


# ==========================================
# 4. TEST TOOL SCHEMA
# ==========================================

def test_tool_schema():

    print("\nTEST 1: TOOL SCHEMA")

    knowledge_tool = (
        create_personal_knowledge_tool(
            "customer_A"
        )
    )

    schema = convert_to_openai_tool(
        knowledge_tool
    )

    print(
        json.dumps(
            schema,
            indent=4
        )
    )

    properties = schema["function"][
        "parameters"
    ]["properties"]

    assert "query" in properties

    assert "tenant_id" not in properties

    assert set(properties) == {"query"}

    print("TEST 1 PASSED")


# ==========================================
# 5. TEST CUSTOMER A
# ==========================================

def test_customer_a():

    print("\nTEST 2: CUSTOMER A")

    tool_a = create_personal_knowledge_tool(
        "customer_A"
    )

    result = execute_knowledge_tool(
        tool_a,
        "What is my name?",
        "call_001"
    )

    data = json.loads(result.content)

    assert data["found"] is True

    assert "Ahmed" in result.content

    assert "Sara" not in result.content

    assert result.artifact["source_count"] == 1

    assert (
        result.artifact["sources"][0]["chunk_id"]
        == 101
    )

    print("TEST 2 PASSED")


# ==========================================
# 6. TEST CUSTOMER B
# ==========================================

def test_customer_b():

    print("\nTEST 3: CUSTOMER B")

    tool_b = create_personal_knowledge_tool(
        "customer_B"
    )

    result = execute_knowledge_tool(
        tool_b,
        "What is my name?",
        "call_002"
    )

    data = json.loads(result.content)

    assert data["found"] is True

    assert "Sara" in result.content

    assert "Ahmed" not in result.content

    assert (
        result.artifact["sources"][0]["chunk_id"]
        == 202
    )

    print("TEST 3 PASSED")


# ==========================================
# 7. TEST EMPTY KNOWLEDGE BASE
# ==========================================

def test_empty_knowledge():

    print("\nTEST 4: EMPTY KNOWLEDGE")

    tool_c = create_personal_knowledge_tool(
        "customer_C"
    )

    result = execute_knowledge_tool(
        tool_c,
        "What is my name?",
        "call_003"
    )

    data = json.loads(result.content)

    assert data["found"] is False

    assert data["passages"] == []

    assert result.artifact["source_count"] == 0

    assert (
        result.artifact["retrieval_mode"]
        == "personal"
    )

    print("TEST 4 PASSED")


# ==========================================
# 8. TEST GENERAL QUESTION
# ==========================================

def test_general_question():

    print("\nTEST 5: GENERAL QUESTION")

    tool_a = create_personal_knowledge_tool(
        "customer_A"
    )

    result = execute_knowledge_tool(
        tool_a,
        "What is the capital of Pakistan?",
        "call_004"
    )

    data = json.loads(result.content)

    assert data["found"] is False

    assert (
        result.artifact["retrieval_mode"]
        == "general"
    )

    print("TEST 5 PASSED")


# ==========================================
# 9. TEST MISSING TENANT
# ==========================================

def test_missing_tenant():

    print("\nTEST 6: MISSING TENANT")

    try:

        create_personal_knowledge_tool("")

    except ValueError as error:

        print("Correctly rejected:", error)

        print("TEST 6 PASSED")

        return

    raise AssertionError(
        "Empty tenant ID was accepted."
    )


# ==========================================
# 10. TEST URDU RETRIEVAL GATE
# ==========================================

def test_urdu_query():

    print("\nTEST 7: URDU QUERY")

    tool_a = create_personal_knowledge_tool(
        "customer_A"
    )

    result = execute_knowledge_tool(
        tool_a,
        "میرا نام کیا ہے؟",
        "call_005"
    )

    data = json.loads(result.content)

    assert data["found"] is True

    assert "Ahmed" in result.content

    print("TEST 7 PASSED")


# ==========================================
# 11. DIAGNOSE ROMAN URDU SUPPORT
# ==========================================

def diagnose_roman_urdu():

    print("\nROMAN URDU DIAGNOSTIC")

    tool_a = create_personal_knowledge_tool(
        "customer_A"
    )

    result = execute_knowledge_tool(
        tool_a,
        "Mera naam kya hai?",
        "call_006"
    )

    data = json.loads(result.content)

    if data["found"]:

        print("Roman Urdu retrieval gate triggered.")

    else:

        print(
            "Roman Urdu did not trigger personal "
            "knowledge retrieval."
        )


# ==========================================
# 12. MAIN PROGRAM
# ==========================================

if __name__ == "__main__":

    with patch(
        "rag_context.hybrid_retrieve",
        side_effect=mock_hybrid_retrieve
    ) as mocked_retriever:

        test_tool_schema()

        test_customer_a()

        test_customer_b()

        test_empty_knowledge()

        calls_before = mocked_retriever.call_count

        test_general_question()

        assert (
            mocked_retriever.call_count
            == calls_before
        )

        test_missing_tenant()

        test_urdu_query()

        diagnose_roman_urdu()

    print("\n" + "=" * 60)

    print("ALL SEVEN RAG TOOL TESTS PASSED")

    print("=" * 60)