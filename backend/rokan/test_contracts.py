import json
from datetime import datetime, timedelta, timezone
from importlib.resources import files
from uuid import UUID, uuid4

from django.test import SimpleTestCase
from django.urls import reverse

from contracts.samples import EXAMPLES

SPEC = json.loads(files("contracts").joinpath("v1/openapi.json").read_text(encoding="utf-8"))


class AccountContractTests(SimpleTestCase):
    def test_account_operations_are_versioned_and_scoped(self):
        for name, method, private in (
            ("auth-challenge", "post", False), ("auth-verify", "post", False),
            ("account-me", "get", True), ("auth-sessions", "get", True),
            ("auth-revoke", "post", True), ("auth-logout", "post", True),
        ):
            with self.subTest(name=name):
                key = uuid4()
                path = reverse(name, args=[key] if name == "auth-revoke" else []).replace(str(key), "{session_id}")
                endpoint = SPEC["paths"][path][method]
                self.assertEqual(endpoint.get("security", []), [{"SessionBearer": []}] if private else [])
                self.assertIn("401" if private else "429", endpoint["responses"])
                self.assertIn("503", endpoint["responses"])
                if method == "post":
                    schema = endpoint["requestBody"]["content"]["application/json"]["schema"]["$ref"]
                    body = SPEC["components"]["schemas"][schema.rsplit("/", 1)[1]]
                    self.assertFalse(body["additionalProperties"])
                    self.assertFalse({"role", "account_id", "user_id"}.intersection(body["properties"]))


class LessonContractTests(SimpleTestCase):
    def setUp(self):
        self.path = reverse("sample-lessons")

    def envelope(self, response, status):
        self.assertEqual(response.status_code, status)
        self.assertIn("no-store", response.headers["Cache-Control"])
        body = response.json()
        self.assertEqual(body["api_version"], 1)
        self.assertEqual(str(UUID(body["request_id"])), response.headers["X-Request-ID"])
        instant = datetime.fromisoformat(body["server_time"])
        self.assertEqual(instant.utcoffset(), timedelta(0))
        self.assertLess(abs(datetime.now(timezone.utc) - instant), timedelta(minutes=1))
        self.assertEqual("error" in body, status >= 400)
        self.assertEqual("data" in body, status == 200)
        return body

    def test_published_contract_matches_route_and_shared_page(self):
        self.assertIn(self.path, SPEC["paths"])
        request_id = str(uuid4())
        body = self.envelope(self.client.get(self.path, HTTP_X_REQUEST_ID=request_id), 200)
        self.assertEqual(body["request_id"], request_id)
        self.assertRegex(request_id, SPEC["components"]["schemas"]["Id"]["pattern"])
        for key in ("data", "page"):
            self.assertEqual(body[key], EXAMPLES["lessons"][key])
        self.assertEqual({row["sport"] for row in body["data"]}, {"boxing", "bodybuilding", "mma"})
        self.assertNotIn("domain", body)
        self.assertEqual(self.client.head(self.path).content, b"")

    def test_pagination_is_stable_and_terminates(self):
        query = {"limit": 1}
        rows = []
        for _ in range(len(EXAMPLES["lessons"]["data"])):
            result = self.envelope(self.client.get(self.path, query), 200)
            self.assertEqual(len(result["data"]), 1)
            rows.extend(result["data"])
            cursor = result["page"]["next_cursor"]
            if cursor is None:
                break
            query["cursor"] = cursor
        self.assertIsNone(cursor)
        self.assertEqual(rows, EXAMPLES["lessons"]["data"])
        self.assertEqual(self.client.get(self.path, {"limit": 50}).json()["page"]["limit"], 50)

    def test_errors_are_structured_and_do_not_reflect_untrusted_values(self):
        for query, code in (
            ("cursor=private-value", "invalid_cursor"), ("cursor=", "invalid_cursor"),
            ("limit=2&limit=3", "invalid_query"), ("owner=private-value", "invalid_query"),
            ("limit=0", "invalid_limit"), ("limit=51", "invalid_limit"),
            ("limit=-1", "invalid_limit"), ("limit=1.5", "invalid_limit"),
            ("limit=۲", "invalid_limit"), ("limit=" + "9" * 100, "invalid_limit"),
        ):
            with self.subTest(query=query):
                response = self.client.get(self.path + "?" + query)
                error = self.envelope(response, 400)["error"]
                self.assertEqual(error["code"], code)
                self.assertNotIn(b"private-value", response.content)
                if code == "invalid_cursor":
                    self.assertEqual(error, EXAMPLES["error"]["error"])
        response = self.client.get(self.path, HTTP_X_REQUEST_ID="private-value")
        self.assertEqual(self.envelope(response, 400)["error"]["code"], "invalid_request_id")
        self.assertNotIn(b"private-value", response.content)

    def test_only_read_methods_and_no_unimplemented_routes(self):
        response = self.client.post(self.path)
        self.assertEqual(response["Allow"], "GET, HEAD")
        self.assertEqual(self.envelope(response, 405)["error"]["code"], "method_not_allowed")
        for path in ("/api/v2/samples/lessons/", "/api/v1/accounts/", "/api/v1/ledger/"):
            self.assertEqual(self.client.get(path).status_code, 404)


class DomainExamplesTests(SimpleTestCase):
    def test_resource_references_and_separate_ownership(self):
        domain = EXAMPLES["domain"]
        for key in ("session", "ledger_entry", "entitlement"):
            self.assertEqual(domain[key]["account_id"], domain["account"]["id"])
        session = domain["session"]
        lessons = {row["id"]: row for row in EXAMPLES["lessons"]["data"]}
        movement = lessons[session["lesson_version_id"]]["movement"]["id"]
        self.assertEqual(session["sets"][0]["movement_id"], movement)
        self.assertEqual(domain["room"]["movement_id"], movement)
        self.assertNotIn("room_id", session)
        self.assertNotIn("session_id", domain["result"])
        self.assertNotIn("account_id", domain["media_right"])
        ledger = domain["ledger_entry"]
        self.assertEqual(ledger["currency"], "IRR")
        self.assertIs(type(ledger["amount"]), int)
        self.assertGreater(ledger["amount"], 0)

    def test_live_example_is_ordered_and_finishes_with_the_persisted_result(self):
        events = EXAMPLES["events"]
        room = EXAMPLES["domain"]["room"]
        ids = {player["id"] for player in room["players"]}
        self.assertEqual(len(ids), 2)
        self.assertEqual(len({event["event_id"] for event in events}), len(events))
        self.assertEqual([event["seq"] for event in events], [1, 2, 3])
        self.assertEqual([event["type"] for event in events], ["room.snapshot", "room.score", "room.finished"])
        for event in events:
            self.assertEqual(event["room_id"], room["id"])
            self.assertEqual({score["player_id"] for score in event["payload"]["scores"]}, ids)
        resume, observation = EXAMPLES["commands"]
        self.assertEqual(events[0]["request_id"], resume["request_id"])
        self.assertEqual(events[1]["request_id"], observation["request_id"])
        self.assertIn(observation["payload"]["player_id"], ids)
        self.assertEqual(observation["payload"]["rule_version"], room["rule_version"])
        self.assertEqual(events[-1]["payload"], EXAMPLES["domain"]["result"])
        self.assertNotIn("seq", EXAMPLES["event_error"])

    def test_every_example_has_the_required_contract_fields(self):
        schemas = SPEC["components"]["schemas"]
        cases = {
            "LessonPage": EXAMPLES["lessons"], "ErrorResponse": EXAMPLES["error"],
            "RoomError": EXAMPLES["event_error"],
            "Resume": EXAMPLES["commands"][0], "Observation": EXAMPLES["commands"][1],
            "Snapshot": EXAMPLES["events"][0], "ScoreUpdated": EXAMPLES["events"][1],
            "RoomFinished": EXAMPLES["events"][2],
        }
        for key, name in (
            ("account", "Account"), ("session", "TrainingSession"), ("room", "Room"),
            ("result", "Result"), ("entitlement", "Entitlement"),
            ("ledger_entry", "LedgerEntry"), ("media_right", "MediaRight"),
        ):
            cases[name] = EXAMPLES["domain"][key]
        for name, value in cases.items():
            with self.subTest(name=name):
                self.assertEqual(set(value), set(schemas[name]["required"]))
                if "type" in value:
                    self.assertEqual(value["type"], schemas[name]["properties"]["type"]["const"])
