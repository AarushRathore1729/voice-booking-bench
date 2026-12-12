"""Opt-in integration checks against the actual compose API and PostgreSQL."""
import os
from concurrent.futures import ThreadPoolExecutor
import unittest
from uuid import uuid4
import httpx

from booking_api.db import connect

@unittest.skipUnless(os.environ.get("TEST_POSTGRES")=="1","requires running Compose stack")
class PostgresAPI(unittest.TestCase):
    def setUp(self):
        self.run=uuid4()
        self.case="integration-"+self.run.hex
        self.key=str(self.run)+":1:1"
        self.payload={"run_id":str(self.run),"case_id":self.case,"phone_e164":"+919000000001",
                      "slot_iso":"2026-12-13T17:00:00+05:30"}
        with connect() as db:
            db.execute("""INSERT INTO test_cases(case_id,audio_path,lang,expected_action,expected_phone,expected_slot_iso,
              reference_time,audio_sha256) VALUES(%s,'fixture','en-IN','book',%s,%s,now(),'fixture')""",
              (self.case,self.payload["phone_e164"],self.payload["slot_iso"]))
            db.execute("INSERT INTO runs(run_id,pipeline_version,is_synthetic) VALUES(%s,'integration',true)",(self.run,))
        self.client=httpx.Client(trust_env=False,base_url=os.getenv("BOOKING_API","http://127.0.0.1:8000"),timeout=5)
        self.addCleanup(self.client.close)

    def request(self,verb,url,key,**overrides):
        return self.client.request(verb,url,headers={"X-Idempotency-Key":key},json={**self.payload,**overrides})

    def test_concurrent_create_and_conflicting_key(self):
        with ThreadPoolExecutor(max_workers=4) as pool:
            results=list(pool.map(lambda _:self.request("POST","/bookings",self.key),range(4)))
        self.assertEqual(sorted(r.status_code for r in results),[200,200,200,201])
        self.assertEqual(len({r.json()["booking_id"] for r in results}),1)
        self.assertEqual(self.request("POST","/bookings",self.key,slot_iso="2026-12-13T18:00:00+05:30").status_code,409)
        with connect() as db:
            self.assertEqual(db.execute("SELECT count(*) AS n FROM bookings WHERE run_id=%s",(self.run,)).fetchone()["n"],1)

    def test_patch_identity_replay_and_scope(self):
        bid=self.request("POST","/bookings",self.key).json()["booking_id"]
        path="/bookings/"+bid
        for _ in range(2):
            result=self.request("PATCH",path,self.key+"-move",slot_iso="2026-12-14T12:00:00+05:30")
            self.assertEqual(result.status_code,200)
            self.assertEqual(result.json()["booking_id"],bid)
        saved=self.client.get(path,params={"run_id":str(self.run),"case_id":self.case}).json()
        self.assertEqual(saved["last_action"],"reschedule")
        self.assertEqual(self.request("PATCH",path,self.key+"-wrong",phone_e164="+919000000002").status_code,404)

    def select_calendar(self, calendar):
        with connect() as db:
            db.execute("UPDATE runs SET config=jsonb_build_object('calendar_id', %s::text) WHERE run_id=%s",
                       (str(calendar), self.run))

    def test_distinct_keys_contend_and_winner_replays(self):
        self.select_calendar(uuid4())
        keys = [self.key + str(index) for index in range(8)]
        with ThreadPoolExecutor(max_workers=8) as pool:
            responses = list(pool.map(lambda key: self.request("POST", "/bookings", key), keys))
        self.assertEqual(sorted(r.status_code for r in responses), [201] + [409] * 7)
        winner = next(i for i, r in enumerate(responses) if r.status_code == 201)
        replay = self.request("POST", "/bookings", keys[winner])
        self.assertEqual(replay.status_code, 200)
        self.assertEqual(replay.json(), responses[winner].json())
        equivalent = self.request("POST", "/bookings", self.key + "-utc", slot_iso="2026-12-13T11:30:00Z")
        self.assertEqual(equivalent.status_code, 409)

    def test_move_to_occupied_time_preserves_old_slot(self):
        self.select_calendar(uuid4())
        old = self.request("POST", "/bookings", self.key).json()["booking_id"]
        taken = "2026-12-14T11:00:00+05:30"
        occupied = self.request("POST", "/bookings", self.key + "-taken", slot_iso=taken)
        self.assertEqual(occupied.status_code, 201)
        move = self.request("PATCH", "/bookings/" + old, self.key + "-move", slot_iso=taken)
        self.assertEqual(move.status_code, 409)
        self.assertEqual(move.json()["detail"], "slot already occupied")
        self.assertEqual(self.request("POST", "/bookings", self.key + "-check").status_code, 409)
        with connect() as db:
            row = db.execute("SELECT last_action,slot_iso=%s::timestamptz AS unchanged FROM bookings WHERE booking_id=%s",
                             (self.payload["slot_iso"], old)).fetchone()
            self.assertEqual(row, {"last_action": "book", "unchanged": True})

    def test_independent_calendars_can_share_instant(self):
        self.select_calendar(uuid4())
        self.assertEqual(self.request("POST", "/bookings", self.key).status_code, 201)
        second = uuid4()
        with connect() as db:
            db.execute("""INSERT INTO runs(run_id,pipeline_version,is_synthetic,config)
                          VALUES(%s,'integration',true,jsonb_build_object('calendar_id',%s::text))""",
                       (second, str(uuid4())))
        other = self.request("POST", "/bookings", self.key + "-other", run_id=str(second))
        self.assertEqual(other.status_code, 201)
