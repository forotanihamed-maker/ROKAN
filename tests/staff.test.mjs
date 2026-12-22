import assert from "node:assert/strict";
import test from "node:test";
import {
	asDigits,
	canScope,
	staffCall,
	roles,
} from "../apps/admin/src/staffApi.ts";

test("staff user inputs and role boundaries", () => {
	assert.equal(asDigits(" ۰۹۰۰۰۰۰۰۰٨۰ "), "09000000080");
	assert.deepEqual(Object.keys(roles).filter(canScope), [
		"coach",
		"editor",
		"competition",
	]);
});

test("staff HTTP sends a retry key, omits cookies and propagates stale writes", async (t) => {
	t.mock.method(globalThis, "fetch", async (url, opts) => {
		assert.equal(url, "/api/v1/staff/access/fixture/");
		assert.equal(opts.headers.Authorization, "Bearer fixture");
		assert.equal(opts.headers["Idempotency-Key"], "retry-id");
		assert.equal(opts.headers["X-Request-ID"], undefined);
		assert.equal(opts.cache, "no-store");
		assert.equal(opts.redirect, "error");
		assert.equal(opts.credentials, "omit");
		assert.equal(opts.method, "POST");
		return Response.json(
			{ api_version: 1, error: { message: "تعارض" } },
			{ status: 409 },
		);
	});
	await assert.rejects(
		staffCall("access/fixture", "fixture", { revision: 1 }, "retry-id"),
		{ status: 409 },
	);
});

test("staff HTTP rejects partial identities, redirects and expired sessions", async (t) => {
	const mock = t.mock.method(globalThis, "fetch", async () =>
		Response.json({ api_version: 1, data: { member: { role: "unknown" } } }),
	);
	await assert.rejects(staffCall("verify", undefined, {}), { status: 0 });
	mock.mock.mockImplementation(async () => new Response(null, { status: 401 }));
	await assert.rejects(staffCall("me", "fixture"), { status: 401 });
	mock.mock.mockImplementation(async () => {
		throw new TypeError("network");
	});
	await assert.rejects(staffCall("me", "fixture"), { status: 0 });
});
