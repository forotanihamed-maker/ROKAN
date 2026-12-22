from io import StringIO
import json
import logging
from unittest.mock import Mock, patch
from uuid import UUID, uuid4

from django.test import RequestFactory, SimpleTestCase

from contracts.http import write_response
from jobs.operations import IdempotencyConflict, Outcome
from rokan.tracing import RequestTraceMiddleware, SafeFormatter, trace


class TraceTests(SimpleTestCase):
    def test_bad_request_keeps_its_id_but_no_private_fields_in_server_logs(self):
        correlation = str(uuid4())
        target = StringIO()
        handler = logging.getLogger("rokan").handlers[0]
        with patch.object(handler, "stream", target):
            response = self.client.get(
                "/api/v1/samples/lessons/?cursor=private-query",
                HTTP_AUTHORIZATION="Bearer private-auth",
                HTTP_COOKIE="session=private-cookie",
                HTTP_X_REQUEST_ID=correlation,
            )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response["X-Request-ID"], correlation)
        self.assertEqual(response.json()["request_id"], correlation)
        self.assertNotIn("private-", target.getvalue())
        record = json.loads(target.getvalue())
        self.assertEqual(record["request_id"], correlation)
        self.assertEqual(record["event"], "http.failure")
        self.assertEqual(record["status"], 400)

    def test_unknown_messages_exceptions_and_trace_context_are_isolated(self):
        formatter = SafeFormatter()
        record = logging.LogRecord(
            "jobs", logging.ERROR, "private-file", 7, "private-%s", ("token",),
            (RuntimeError, RuntimeError("private-error"), None),
        )
        record.password = "private-password"
        record.trace_id = "private-trace"
        line = formatter.format(record)
        self.assertNotIn("private-", line)
        self.assertEqual(json.loads(line)["event"], "framework")
        del record.trace_id
        outer, inner = uuid4(), uuid4()
        with trace(outer):
            with self.assertRaises(RuntimeError), trace(inner):
                self.assertEqual(json.loads(formatter.format(record))["request_id"], str(inner))
                raise RuntimeError("private")
            self.assertEqual(json.loads(formatter.format(record))["request_id"], str(outer))
        self.assertNotIn(UUID(json.loads(formatter.format(record))["request_id"]), {outer, inner})

    def test_health_and_missing_paths_have_safe_fresh_ids(self):
        for path in ("/api/health/", "/api/v1/private-path/"):
            first = self.client.get(path, HTTP_X_REQUEST_ID="bad")
            second = self.client.get(path)
            self.assertNotEqual(UUID(first["X-Request-ID"]), UUID(second["X-Request-ID"]))


class WriteBoundaryTests(SimpleTestCase):
    def respond(self, submit, **headers):
        request = RequestFactory().post("/internal-test/", **headers)
        return RequestTraceMiddleware(lambda req: write_response(req, submit))(request)

    def test_rejects_malformed_keys_before_executing(self):
        submit = Mock()
        for value in (None, "", "invalid", str(uuid4()).replace("-", ""), str(uuid4()) + ",extra"):
            headers = {} if value is None else {"HTTP_IDEMPOTENCY_KEY": value}
            response = self.respond(submit, **headers)
            self.assertEqual(response.status_code, 400)
            self.assertEqual(json.loads(response.content)["error"]["code"], "invalid_idempotency_key")
        response = self.respond(submit, HTTP_X_REQUEST_ID="bad", HTTP_IDEMPOTENCY_KEY=str(uuid4()))
        self.assertEqual(response.status_code, 400)
        submit.assert_not_called()

    def test_replay_key_is_separate_from_request_correlation(self):
        key, request_id = uuid4(), uuid4()
        submit = Mock(return_value=Outcome(202, {"accepted": True}))
        response = self.respond(submit, HTTP_IDEMPOTENCY_KEY=str(key), HTTP_X_REQUEST_ID=str(request_id))
        submit.assert_called_once_with(key=key, request_id=request_id)
        self.assertEqual(response.status_code, 202)
        self.assertNotIn(str(key), response.content.decode())
        self.assertIn("no-store", response.headers["Cache-Control"])

    def test_conflict_never_discloses_the_original_input(self):
        submit = Mock(side_effect=IdempotencyConflict("private-number"))
        response = self.respond(submit, HTTP_IDEMPOTENCY_KEY=str(uuid4()))
        self.assertEqual(response.status_code, 409)
        self.assertNotIn(b"private-number", response.content)
        self.assertNotIn("data", json.loads(response.content))
