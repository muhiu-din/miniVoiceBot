import sqlite3
import database

from pathlib import Path
from tempfile import TemporaryDirectory

from fastapi import FastAPI
from fastapi.testclient import TestClient

from database import init_db
from auth import get_current_user
from knowledge_api import router


app = FastAPI()

app.include_router(router)


def login_as(tenant_id):

    app.dependency_overrides[
        get_current_user
    ] = lambda: {

        "user_id": tenant_id,

        "session_id": "test_session"
    }


def run_tests():

    init_db()


    with TestClient(app) as client:

        # ============================
        # UNAUTHENTICATED REQUEST
        # ============================

        response = client.get("/knowledge")

        assert response.status_code == 401

        print("PASS: Authentication required")


        # ============================
        # USER A CREATES DOCUMENT
        # ============================

        login_as("user_A")


        response = client.post(

            "/knowledge",

            json={

                "title": "My Profile",

                "raw_text": "I specialize in AI."
            }
        )


        assert response.status_code == 201

        doc_a = response.json()

        print("PASS: Document created")


        # ============================
        # INVALID TENANT FIELD
        # ============================

        response = client.post(

            "/knowledge",

            json={

                "tenant_id": "user_B",

                "title": "Invalid document",

                "raw_text": "Unauthorized data"
            }
        )


        assert response.status_code == 422

        print("PASS: Client tenant ID rejected")


        # ============================
        # USER B CREATES DOCUMENT
        # ============================

        login_as("user_B")


        response = client.post(

            "/knowledge",

            json={

                "title": "Private Business",

                "raw_text": "Private business knowledge"
            }
        )


        assert response.status_code == 201

        doc_b = response.json()


        # ============================
        # SWITCH BACK TO USER A
        # ============================

        login_as("user_A")


        response = client.get("/knowledge")

        documents = response.json()["documents"]


        assert len(documents) == 1

        assert documents[0]["id"] == doc_a["id"]

        print("PASS: Tenant-specific listing")


        # ============================
        # CROSS-TENANT ACCESS
        # ============================

        path_b = f"/knowledge/{doc_b['id']}"


        response = client.get(path_b)

        assert response.status_code == 404

        print("PASS: Cross-tenant read blocked")


        response = client.patch(

            path_b,

            json={"title": "Unauthorized edit"}
        )

        assert response.status_code == 404

        print("PASS: Cross-tenant update blocked")


        response = client.delete(path_b)

        assert response.status_code == 404

        print("PASS: Cross-tenant delete blocked")


        # ============================
        # UPDATE OWN DOCUMENT
        # ============================

        path_a = f"/knowledge/{doc_a['id']}"


        response = client.patch(

            path_a,

            json={
                "raw_text":
                    "I specialize in AI and RAG."
            }
        )


        assert response.status_code == 200

        assert response.json()["raw_text"] == (
            "I specialize in AI and RAG."
        )


        assert response.json()["title"] == (
            "My Profile"
        )

        print("PASS: Own document updated")


        # ============================
        # DELETE OWN DOCUMENT
        # ============================

        response = client.delete(path_a)

        assert response.status_code == 204

        print("PASS: Own document deleted")


        response = client.get(path_a)

        assert response.status_code == 404


        # ============================
        # VERIFY USER B DATA
        # ============================

        login_as("user_B")

        response = client.get(path_b)

        assert response.status_code == 200

        assert response.json()["title"] == (
            "Private Business"
        )

        print("PASS: User B data remains intact")


    print("\nAll Knowledge API tests passed!")


if __name__ == "__main__":

    original_path = database.DB_PATH


    with TemporaryDirectory() as temp:

        database.DB_PATH = (
            Path(temp) / "test_api.db"
        )

        try:

            run_tests()

        finally:

            database.DB_PATH = original_path

            app.dependency_overrides.clear()
            