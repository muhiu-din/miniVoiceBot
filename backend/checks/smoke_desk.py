"""Run manually with the GPU free. All customer data lives in a temporary database."""
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from unittest.mock import patch

from scipy.io.wavfile import write

import database
import csr
import vector_store
import chromadb
from company_api import add_knowledge, process_company_document, DocumentCreate
from company_api import init_companies, new_company, CompanyCreate
from voice_service import process_audio, synthesize


def exercise():
    database.init_db()
    init_companies()
    csr.init_desk()
    company = new_company(CompanyCreate(name="Smoke"), {"user_id": "demo"})["id"]
    csr.save_record(csr.Record(ref="1002", status="Dispatched"), company)
    result = csr.respond(company, "demo", None, "Where is order 1002?")
    print(result)
    assert "Dispatched" in result["answer"]
    doc = add_knowledge(DocumentCreate(title="Returns", raw_text=
        "How many days do I have for returns? We accept returns within 14 days."), company)
    process_company_document(doc["id"], company)
    reply = csr.respond(company, "demo", None, "How many days do I have for returns?")
    print(reply)
    assert "14" in reply["answer"]
    audio, rate = synthesize("Hello, how are you today?", "en")
    buffer = BytesIO()
    write(buffer, rate, audio)
    events = list(process_audio(buffer.getvalue(), Event(), "demo", "en", company, {}))
    print([(e["type"], e.get("text")) for e in events])
    assert any(e.get("audio") for e in events)
    assert csr.dashboard(company)["metrics"]["calls"] == 3


if __name__ == "__main__":
    with TemporaryDirectory() as tmp, patch.object(database, "DB_PATH", Path(tmp)/"smoke.db"):
        with patch.object(vector_store, "get_vector_client", return_value=chromadb.EphemeralClient()):
            exercise()
