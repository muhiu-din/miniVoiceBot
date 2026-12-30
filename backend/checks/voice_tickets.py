"""Offline GPU integration check. Run from backend with the API stopped."""
import base64
import time
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import numpy as np
import torch
from fastapi.testclient import TestClient
from scipy.io.wavfile import read, write

import api
import csr
import database
import ws_auth
from company_api import init_companies, new_company, CompanyCreate
from speaker import synthesize


def speak(ws, sentence, lang="en"):
    torch.manual_seed(42)
    samples, rate = synthesize(sentence, lang) if sentence else (np.zeros(16000), 16000)
    buf = BytesIO()
    write(buf, rate, (np.clip(np.pad(samples, (4800, 12000)), -1, 1)*32767).astype(np.int16))
    ws.send_bytes(buf.getvalue())
    events = {}
    while True:
        event = ws.receive_json()
        kind = event["type"]
        assert kind != "error", event
        events.setdefault(kind, []).append(event)
        if kind in ("done", "no_speech"):
            break
    if not sentence:
        assert "no_speech" in events and "text" not in events
        return
    heard = events["transcript"][0]["text"]
    reply = events["text"][0]
    print("RESULT", heard, "=>", reply["text"], event.get("latency"))
    for chunk in events["audio"]:
        rate, pcm = read(BytesIO(base64.b64decode(chunk["audio"])))
        assert rate > 0 and np.isfinite(pcm).all() and np.max(abs(pcm)) > 0.001
    return reply


def run():
    database.init_db()
    init_companies()
    csr.init_desk()
    org = new_company(CompanyCreate(name="Voice test"), {"user_id":"demo"})["id"]
    csr.activate(org, {"user_id":"demo"})
    visitor = {"user_id":"customer"}
    csr.enroll(csr.Enrollment(role="customer"), visitor)
    csr.choose_provider(org, visitor)
    call = csr.start_call(org, visitor)["call_id"]
    code = csr.access(visitor)["code"]
    csr.save_record(csr.Record(ref="1002",status="Dispatched", customer=code),org)
    token = {"sub":"customer","sid":"test","exp":time.time()+600}
    with patch.object(ws_auth, "AUTHORIZED_PARTIES", ["http://test"]), patch.object(ws_auth, "verify_token", return_value=token):
        with TestClient(api.app).websocket_connect("/ws?company="+org+"&call="+call, headers={"origin":"http://test"}) as ws:
            ws.send_json({"type":"auth","token":"test"})
            assert ws.receive_json()["type"] == "authenticated"
            assert ws.receive_json()["status"] == "ready"
            speak(ws, "")
            assert speak(ws, "Please create a ticket for my damaged phone.")["pending"]
            assert "screen" in speak(ws, "Change it to my screen is broken.")["pending"].lower()
            assert "TKT-" in speak(ws, "Yes please.")["text"]
            status = speak(ws, "Check my ticket.")
            if "screen" not in status["text"].lower():
                status = speak(ws, "Can you check my ticket status?")
            assert "screen" in status["text"].lower()
            assert speak(ws, "Please open a ticket for a missing package.")["pending"]
            assert "cancel" in speak(ws, "No thank you.")["text"].lower()
            assert "Dispatched" in speak(ws, "Where is my order number one zero zero two?")["text"]
    rows = [r for r in csr.dashboard(org)["records"] if r["ref"].startswith("TKT-")]
    assert len(rows) == 1 and "screen" in rows[0]["detail"].lower()
    print("PASS voice ticket integration")


if __name__ == "__main__":
    with TemporaryDirectory() as tmp, patch.object(database, "DB_PATH", Path(tmp)/"voice.db"):
        run()
