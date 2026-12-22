import assert from "node:assert/strict";
import test from "node:test";
import { staffCall } from "../apps/admin/src/staffApi.ts";
import { accountCall } from "../apps/web/src/fitness.ts";

test("athletes send the report key without using cookies or a staff endpoint", async (t) => {
	t.mock.method(globalThis, "fetch", async (url, params) => {
		assert.equal(url, "/api/v1/me/reports/create/");
		assert.equal(params.headers["Idempotency-Key"], "retry");
		assert.equal(params.headers.Authorization, "Bearer athlete");
		assert.equal(params.credentials, "omit");
		assert.equal(params.cache, "no-store");
		return Response.json({ api_version: 1, data: { id: "receipt" } });
	});
	assert.equal(
		(
			await accountCall(
				"me/reports/create",
				"athlete",
				{ category: "spam" },
				"retry",
			)
		).id,
		"receipt",
	);
});

test("account moderation uses its own paths, keeps searches out of URLs and rejects malformed pages", async (t) => {
	const fetcher = t.mock.method(globalThis, "fetch", async (url, opts) => {
		assert.equal(url, "/api/v1/admin/accounts/");
		assert.equal(opts.headers.Authorization, "Bearer staff");
		assert.equal(JSON.parse(opts.body).query, "ورزشکار");
		return Response.json({ api_version: 1, data: { items: [], page: 1 } });
	});
	await assert.rejects(
		staffCall("admin/accounts", "staff", { query: "ورزشکار" }),
		{ status: 0 },
	);
	fetcher.mock.mockImplementation(async (url, opts) => {
		assert.equal(url, "/api/v1/admin/reports/sample/resolve/");
		assert.equal(opts.headers["Idempotency-Key"], "case-retry");
		return Response.json(
			{ api_version: 1, error: { message: "مجاز نیست" } },
			{ status: 403 },
		);
	});
	await assert.rejects(
		staffCall(
			"admin/reports/sample/resolve",
			"staff",
			{ status: "confirmed" },
			"case-retry",
		),
		{ status: 403 },
	);
});
