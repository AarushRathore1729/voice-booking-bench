import json
import unittest
from pathlib import Path
from uuid import uuid4
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient

from agent.pipeline import execute_tool, message_for
from agent.run import Case
from booking_api.main import app

class Contracts(unittest.TestCase):
    def setUp(self):
        self.run=uuid4()
        self.args={"phone_e164":"+919000000001","slot_iso":"2026-12-13T17:00:00+05:30"}
        self.payload={**self.args,"run_id":str(self.run),"case_id":"a"}

    def test_invalid_phone(self):
        response=TestClient(app).post("/bookings",json={**self.payload,"phone_e164":"900"})
        self.assertEqual(response.status_code,422)

    def test_reject_naive_datetime(self):
        response=TestClient(app).post("/bookings",json={**self.payload,"slot_iso":"2026-12-13T17:00:00"})
        self.assertEqual(response.status_code,422)

    def test_key_and_fault_gate(self):
        with patch.dict("os.environ",{"ENABLE_TEST_FAULTS":"0"}):
            client=TestClient(app)
            self.assertEqual(client.post("/bookings",json=self.payload).status_code,400)
            self.assertEqual(client.post("/bookings",json=self.payload,headers={"X-Test-Delay":"1","X-Idempotency-Key":"k"}).status_code,400)

    def test_agent_retries_same_key_and_reads_state(self):
        received=[]
        def handler(req):
            received.append(req)
            if len(received)==1:
                raise httpx.ReadTimeout("test fixture",request=req)
            if req.method=="POST":
                return httpx.Response(200,json={"booking_id":"B"})
            return httpx.Response(200,json={**self.args,"last_action":"book"})
        attempts=[]
        with httpx.Client(transport=httpx.MockTransport(handler),base_url="http://fixture") as client:
            row=execute_tool(client,"book",self.args,self.run,"a",None,attempts)
        self.assertEqual([r.method for r in received],["POST","POST","GET"])
        self.assertEqual(received[0].headers["X-Idempotency-Key"],received[1].headers["X-Idempotency-Key"])
        self.assertEqual([a["status"] for a in attempts],[None,200])
        self.assertIn("05:00 PM",message_for(row))

    def test_agent_does_not_retry_422(self):
        transport=httpx.MockTransport(lambda req:httpx.Response(422,json={"detail":"invalid"}))
        attempts=[]
        with httpx.Client(transport=transport,base_url="http://fixture") as client:
            result=execute_tool(client,"book",self.args,self.run,"a",None,attempts)
        self.assertIsNone(result)
        self.assertEqual(len(attempts),1)
        self.assertNotIn("is booked",message_for(result))

    def test_synthesized_manifest(self):
        case=Case.model_validate_json(Path("bench/smoke.json").read_text())
        self.assertEqual(case.source,"synthesized")
        self.assertTrue((Path("bench")/case.audio_path).exists())

if __name__=="__main__":
    unittest.main()
