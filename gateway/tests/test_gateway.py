"""Gateway tests against a stub analysis server (no backend needed).

Run from gateway/:  python -m unittest discover -s tests -v
"""

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import httpx
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import events  # noqa: E402
from app import create_app  # noqa: E402
from config import Settings  # noqa: E402

TOKEN = "test-token"
EDGE = {"X-Device-Token": TOKEN}
FEATURES = {"high_frequency_ratio": 0.004, "spectral_centroid_std": 966.0, "energy_variance": 0.019,
            "rms": 0.12, "device_liveness_score": 0.84}


class StubServer:
    """Records every request; answers like the real backend."""

    def __init__(self, down=False, risk_status=200, voice_score=0.82):
        self.down = down
        self.risk_status = risk_status
        self.voice_score = voice_score
        self.requests = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        if self.down:
            raise httpx.ConnectError("down", request=request)
        path = request.url.path
        if path == "/":
            return httpx.Response(200, json={"message": "ok"})
        if path in ("/voice-features", "/voice-check"):
            return httpx.Response(200, json={"voice_liveness_score": self.voice_score})
        if path == "/face-check":
            return httpx.Response(200, json={"face_liveness_score": 0.4})
        if path == "/document-check":
            return httpx.Response(200, json={"doc_authenticity_score": 0.9})
        if path == "/face-to-id-sync":
            return httpx.Response(200, json={"face_id_match_score": 0.2})
        if path == "/risk-score":
            if self.risk_status != 200:
                return httpx.Response(self.risk_status, json={"detail": "Missing or invalid API key"})
            body = json.loads(request.content)
            self.last_risk = body
            return httpx.Response(200, json={
                "verdict": "HIGH_RISK_IMPERSONATION", "recommended_action": "Do not act.",
                "fraud_risk_score": 0.61, "risk_level": "FRAUD", "scenario": body.get("scenario"),
                "threat_intel": {"matched": True, "threat_score": 1.0,
                                 "matches": [{"id": "T1", "type": "phone", "severity": "high", "note": "x"}]},
            })
        return httpx.Response(404, json={"detail": "Not Found"})

    def paths(self):
        return [r.url.path for r in self.requests]


def make_client(stub, dist=None, api_key="srv-key"):
    settings = Settings(server_url="http://server", server_api_key=api_key, device_token=TOKEN,
                        app_dist=Path(dist) if dist else Path(tempfile.gettempdir()) / "no-such-dist")
    app = create_app(settings, transport=httpx.MockTransport(stub), retry_delays=(0, 0), poll_server=False)
    return TestClient(app)


def cycle_parts(features=FEATURES, image=None, kind="face", id_doc=None, wav=None):
    parts = []
    if features is not None:
        parts.append(("voice_features", (None, json.dumps(features))))
    if image is not None:
        parts += [("image", ("f.jpg", image, "image/jpeg")), ("kind", (None, kind))]
    if id_doc is not None:
        parts.append(("id_document", ("id.jpg", id_doc, "image/jpeg")))
    if wav is not None:
        parts.append(("voice_audio", ("v.wav", wav, "audio/wav")))
    return parts


class EdgeAuthTests(unittest.TestCase):
    def test_token_required(self):
        with make_client(StubServer()) as c:
            self.assertEqual(c.get("/edge/ping").status_code, 401)
            self.assertEqual(c.get("/edge/ping", headers={"X-Device-Token": "wrong"}).status_code, 401)
            self.assertEqual(c.post("/edge/cycle", files=cycle_parts()).status_code, 401)
            self.assertFalse(c.get("/app/status").json()["glasses_connected"])
            self.assertEqual(c.get("/edge/ping", headers=EDGE).json(), {"ok": True, "scenario": None})
            self.assertTrue(c.get("/app/status").json()["glasses_connected"])

    def test_missing_token_refuses_to_start(self):
        with self.assertRaises(ValueError):
            create_app(Settings(device_token=""))


class CycleTests(unittest.TestCase):
    def test_full_cycle(self):
        stub = StubServer()
        with make_client(stub) as c:
            c.post("/app/session", json={"scenario": "video_call", "caller_number": "+91 98765 43210",
                                         "caller_link": ""})
            r = c.post("/edge/cycle", headers=EDGE, files=cycle_parts(image=b"jpeg", id_doc=b"id"))
            self.assertEqual(r.status_code, 200, r.text)
            self.assertEqual(r.json()["verdict"], "HIGH_RISK_IMPERSONATION")
            self.assertEqual(r.json()["risk_level"], "FRAUD")
            self.assertIn("recommended_action", r.json())

            self.assertCountEqual(stub.paths(), ["/voice-features", "/face-check", "/face-to-id-sync",
                                                 "/risk-score"])
            for req in stub.requests:
                self.assertEqual(req.headers.get("x-api-key"), "srv-key")
            id_req = next(r for r in stub.requests if r.url.path == "/face-to-id-sync")
            self.assertIn(b"\r\n\r\nid\r\n", id_req.content)  # the ID card goes to face-to-ID only
            self.assertEqual(stub.last_risk, {
                "voice_liveness_score": 0.82, "face_liveness_score": 0.4,
                "face_id_match_score": 0.2, "scenario": "video_call", "caller_number": "+91 98765 43210"})

            event = c.get("/app/history").json()["verdicts"][0]
            self.assertEqual(event["risk_score"], 0.61)
            self.assertFalse(event["offline"])
            self.assertTrue(event["threat_intel"]["matched"])
            self.assertEqual(event["modules"]["voice"], {"checked": True, "score": 0.82, "status": "genuine",
                                                         "source": "glasses"})
            self.assertEqual(event["modules"]["face"]["status"], "suspicious")
            self.assertEqual(event["modules"]["face_id"]["status"], "fake")
            self.assertNotIn("caller_number", json.dumps(event))

    def test_document_and_raw_audio(self):
        stub = StubServer()
        with make_client(stub) as c:
            r = c.post("/edge/cycle", headers=EDGE,
                       files=cycle_parts(features=None, image=b"jpeg", kind="document", wav=b"RIFF"))
            self.assertEqual(r.status_code, 200, r.text)
            self.assertCountEqual(stub.paths(), ["/document-check", "/voice-check", "/risk-score"])
            self.assertEqual(stub.last_risk, {"doc_authenticity_score": 0.9, "voice_liveness_score": 0.82})
            event = c.get("/app/history").json()["verdicts"][0]
            self.assertEqual(event["modules"]["voice"]["source"], "server")

    def test_no_speech_leaves_voice_unchecked(self):
        stub = StubServer(voice_score=None)
        with make_client(stub) as c:
            r = c.post("/edge/cycle", headers=EDGE, files=cycle_parts())
            self.assertEqual(r.json()["verdict"], events.INSUFFICIENT)  # no scores, no session
            self.assertNotIn("/risk-score", stub.paths())

    def test_firmware_shaped_request(self):
        # Exactly what firmware/src/gateway.cpp sends: null device score when no speech,
        # image part named capture.jpg followed by kind / sharpness / brightness fields.
        stub = StubServer()
        features = '{"high_frequency_ratio":0.0043,"spectral_centroid_std":966,"energy_variance":0.019,' \
                   '"rms":0.12,"device_liveness_score":null}'
        parts = [("voice_features", (None, features)), ("image", ("capture.jpg", b"jpeg", "image/jpeg")),
                 ("kind", (None, "face")), ("sharpness", (None, "153.2")), ("brightness", (None, "0.47"))]
        with make_client(stub) as c:
            r = c.post("/edge/cycle", headers=EDGE, files=parts)
            self.assertEqual(r.status_code, 200, r.text)
            self.assertEqual(set(r.json()) >= {"verdict", "risk_level", "recommended_action"}, True)
            self.assertCountEqual(stub.paths(), ["/voice-features", "/face-check", "/risk-score"])
            self.assertNotIn("device_liveness_score", json.loads(stub.requests[0].content)
                             if stub.requests[0].url.path == "/voice-features" else {})

    def test_bad_features(self):
        with make_client(StubServer()) as c:
            r = c.post("/edge/cycle", headers=EDGE, files=[("voice_features", (None, '{"rms": 1}'))])
            self.assertEqual(r.status_code, 422)

    def test_server_error_is_not_offline(self):
        with make_client(StubServer(risk_status=401)) as c:
            r = c.post("/edge/cycle", headers=EDGE, files=cycle_parts())
            self.assertEqual(r.status_code, 502)
            self.assertEqual(c.get("/app/history").json()["verdicts"], [])

    def test_upload_stays_in_memory(self):
        big = b"\xff" * (3 * 1024 * 1024)  # over Starlette's default 1 MB spool limit
        with make_client(StubServer()) as c, \
                mock.patch.object(tempfile.SpooledTemporaryFile, "rollover",
                                  side_effect=AssertionError("upload spilled to disk")):
            r = c.post("/edge/cycle", headers=EDGE, files=cycle_parts(image=big))
            self.assertEqual(r.status_code, 200, r.text)

    def test_too_large_rejected(self):
        with make_client(StubServer()) as c:
            r = c.post("/edge/cycle", headers=EDGE, files=cycle_parts(image=b"x" * (9 * 1024 * 1024)))
            self.assertEqual(r.status_code, 413)


class OfflineTests(unittest.TestCase):
    def test_offline_with_device_score(self):
        stub = StubServer(down=True)
        with make_client(stub) as c:
            r = c.post("/edge/cycle", headers=EDGE, files=cycle_parts())
            self.assertEqual(r.status_code, 200, r.text)
            self.assertTrue(r.json()["offline"])
            self.assertEqual(r.json()["verdict"], "TRUSTED")  # 0.84 -> risk 0.16
            self.assertEqual(stub.paths().count("/voice-features"), 3)  # first try + 2 retries
            event = c.get("/app/history").json()["verdicts"][0]
            self.assertTrue(event["offline"])
            self.assertEqual(event["modules"]["voice"]["source"], "glasses")
            self.assertFalse(c.get("/app/status").json()["server_reachable"])

    def test_offline_without_device_score(self):
        features = {k: v for k, v in FEATURES.items() if k != "device_liveness_score"}
        with make_client(StubServer(down=True)) as c:
            r = c.post("/edge/cycle", headers=EDGE, files=cycle_parts(features=features))
            self.assertEqual(r.status_code, 503)

    def test_hanging_server_still_answers_within_budget(self):
        import asyncio
        import time as _time

        async def hang(request):
            await asyncio.sleep(5)
            return httpx.Response(200, json={})

        settings = Settings(server_url="http://server", device_token=TOKEN)
        app = create_app(settings, transport=httpx.MockTransport(hang), retry_delays=(0, 0),
                         poll_server=False, cycle_budget=0.3)
        with TestClient(app) as c:
            app.state.gateway.server_reachable = True
            start = _time.monotonic()
            r = c.post("/edge/cycle", headers=EDGE, files=cycle_parts())
            self.assertLess(_time.monotonic() - start, 2.0)
            self.assertEqual(r.status_code, 200, r.text)
            self.assertTrue(r.json()["offline"])  # nothing came back at all: fall back to the glasses
            # Slow is not unreachable: the status flag is left to the health poll.
            self.assertTrue(c.get("/app/status").json()["server_reachable"])

    def test_slow_check_is_left_out_not_offline(self):
        import asyncio
        stub = StubServer()

        async def face_hangs(request):
            if request.url.path == "/face-check":
                await asyncio.sleep(5)
            return stub(request)

        settings = Settings(server_url="http://server", device_token=TOKEN)
        app = create_app(settings, transport=httpx.MockTransport(face_hangs), retry_delays=(0, 0),
                         poll_server=False, cycle_budget=0.4)
        with TestClient(app) as c:
            app.state.gateway.server_reachable = True
            r = c.post("/edge/cycle", headers=EDGE, files=cycle_parts(image=b"jpeg"))
            self.assertEqual(r.status_code, 200, r.text)
            self.assertFalse(r.json()["offline"])  # the server's verdict, from the checks that finished
            self.assertEqual(stub.last_risk, {"voice_liveness_score": 0.82})
            event = c.get("/app/history").json()["verdicts"][0]
            self.assertFalse(event["modules"]["face"]["checked"])
            self.assertTrue(event["modules"]["voice"]["checked"])
            self.assertTrue(c.get("/app/status").json()["server_reachable"])

    def test_offline_verdict_mirrors_fusion(self):
        cases = {0.95: "TRUSTED", 0.79: "TRUSTED", 0.77: "NEEDS_SECONDARY_VERIFICATION",
                 0.70: "NEEDS_SECONDARY_VERIFICATION", 0.5: "NEEDS_SECONDARY_VERIFICATION",
                 0.34: "HIGH_RISK_IMPERSONATION", 0.05: "HIGH_RISK_IMPERSONATION"}
        for score, verdict in cases.items():
            self.assertEqual(events.offline_verdict(score)[0], verdict, score)


class AppInterfaceTests(unittest.TestCase):
    def test_glasses_learn_the_scenario(self):
        # The glasses read the scenario from /edge/ping and every cycle reply, so in person
        # they can capture the face and then the ID card in the same cycle.
        with make_client(StubServer()) as c:
            c.post("/app/session", json={"scenario": "in_person"})
            self.assertEqual(c.get("/edge/ping", headers=EDGE).json()["scenario"], "in_person")
            r = c.post("/edge/cycle", headers=EDGE, files=cycle_parts())
            self.assertEqual(r.json()["scenario"], "in_person")

    def test_session_and_stream(self):
        with make_client(StubServer()) as c:
            s = c.post("/app/session", json={"scenario": "voice_call"}).json()
            self.assertEqual(set(s), {"session_id", "scenario", "started_at"})
            self.assertEqual(c.post("/app/session", json={"scenario": "nope"}).status_code, 422)
            with c.websocket_connect("/app/stream") as ws:
                self.assertEqual(ws.receive_json()["type"], "status")
                c.post("/edge/cycle", headers=EDGE, files=cycle_parts())
                # status changes (glasses connected, server reachable) arrive first, then the verdict
                for _ in range(4):
                    msg = ws.receive_json()
                    if msg["type"] == "verdict":
                        break
                self.assertEqual(msg["type"], "verdict")
                self.assertEqual(msg["data"]["session_id"], s["session_id"])
            self.assertEqual(c.get("/app/history?limit=51").status_code, 422)

    def test_serves_app_with_fallback(self):
        with tempfile.TemporaryDirectory() as root:
            d = Path(root, "dist")
            d.mkdir()
            Path(d, "index.html").write_text("<html>app</html>")
            Path(d, "sw.js").write_text("// sw")
            Path(root, "secret.txt").write_text("secret")
            with make_client(StubServer(), dist=d) as c:
                self.assertIn("app", c.get("/").text)
                self.assertEqual(c.get("/sw.js").text, "// sw")
                self.assertIn("app", c.get("/history/anything").text)
                self.assertEqual(c.get("/app/nope").status_code, 404)
                self.assertNotIn("secret", c.get("/..%2Fsecret.txt").text)


class DevFeatTests(unittest.TestCase):
    """DEV ONLY verdict injector (DEV_FEAT=1)."""

    def client(self, stub, enabled=True):
        settings = Settings(server_url="http://server", device_token=TOKEN, dev_feat=enabled,
                            app_dist=Path(tempfile.gettempdir()) / "no-such-dist")
        app = create_app(settings, transport=httpx.MockTransport(stub), retry_delays=(0, 0), poll_server=False)
        return TestClient(app)

    def test_off_by_default(self):
        with make_client(StubServer()) as c:
            self.assertEqual(c.get("/dev").status_code, 404)
            # 405: only the GET catch-all for the app's files matches; there is no POST route.
            self.assertIn(c.post("/dev/inject", json={"verdict": "TRUSTED"}).status_code, (404, 405))

    def test_inject_pushes_a_normal_event_and_never_calls_server(self):
        stub = StubServer()
        with self.client(stub) as c, c.websocket_connect("/app/stream") as ws:
            ws.receive_json()  # initial status
            r = c.post("/dev/inject", json={"verdict": "HIGH_RISK_IMPERSONATION", "scenario": "in_person",
                                            "risk_score": 0.9, "face": 0.2, "threat_match": True})
            self.assertEqual(r.status_code, 200)
            msg = ws.receive_json()
            self.assertEqual(msg["type"], "verdict")
            ev = msg["data"]
            self.assertNotIn("simulated", ev)
            self.assertEqual(ev["risk_level"], "FRAUD")
            self.assertIn("visitor", ev["recommended_action"])
            self.assertEqual(ev["modules"]["face"]["status"], "fake")
            self.assertFalse(ev["modules"]["voice"]["checked"])
            self.assertTrue(ev["threat_intel"]["matched"])
        self.assertEqual(stub.requests, [])

    def test_history_feed_has_only_injected(self):
        with self.client(StubServer()) as c:
            c.post("/edge/cycle", headers=EDGE, files=cycle_parts())
            c.post("/dev/inject", json={"verdict": "HIGH_RISK_IMPERSONATION", "threat_match": True})
            feed = c.get("/dev/history").json()["verdicts"]
            self.assertEqual(len(feed), 1)
            self.assertNotIn("simulated", feed[0])
            self.assertEqual(feed[0]["threat_intel"]["matches"][0]["id"], "ti-001")

    def test_bad_values_rejected(self):
        with self.client(StubServer()) as c:
            self.assertEqual(c.post("/dev/inject", json={"verdict": "MAYBE"}).status_code, 422)
            self.assertEqual(c.post("/dev/inject", json={"verdict": "TRUSTED", "voice": 1.5}).status_code, 422)

    def test_clear_removes_only_injected(self):
        with self.client(StubServer()) as c, c.websocket_connect("/app/stream") as ws:
            real = c.post("/edge/cycle", headers=EDGE, files=cycle_parts()).json()["id"]
            made = c.post("/dev/inject", json={"verdict": "TRUSTED"}).json()["id"]
            self.assertEqual(len(c.get("/app/history").json()["verdicts"]), 2)
            self.assertEqual(c.post("/dev/clear").json()["removed"], 1)
            msg = ws.receive_json()
            while msg["type"] != "dev_cleared":  # skip the status and verdict messages sent before it
                msg = ws.receive_json()
            self.assertEqual(msg["data"], {"ids": [made]})
            left = c.get("/app/history").json()["verdicts"]
            self.assertEqual([v["id"] for v in left], [real])
            self.assertEqual(c.get("/dev/history").json()["verdicts"], [])


if __name__ == "__main__":
    unittest.main()
