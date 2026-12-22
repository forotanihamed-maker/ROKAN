import assert from "node:assert/strict";
import test from "node:test";
import {
	ascii,
	metricErrors,
	readSnapshot,
	ApiFailure,
} from "../apps/web/src/fitness.ts";

test("Persian and Arabic measurement inputs accept only bounded decimals", () => {
	const values = {
		age: "۳۱",
		height_cm: "۱۷۷",
		weight_kg: "٧۲٫۵",
		experience_months: "۰",
	};
	assert.equal(ascii(values.weight_kg), "72.5");
	assert.deepEqual(metricErrors(values), {});
	for (const [field, value] of Object.entries({
		age: "0",
		height_cm: "251",
		weight_kg: "40.01",
		experience_months: "373",
	})) {
		assert.ok(metricErrors({ ...values, [field]: value })[field]);
	}
});

test("profile client uses a bearer and preserves conflict responses and field errors", async (t) => {
	const request = t.mock.method(globalThis, "fetch", async (url, opts) => {
		assert.equal(opts.headers.Authorization, "Bearer fixture");
		assert.equal(opts.cache, "no-store");
		assert.equal(opts.redirect, "error");
		if (url === "/api/v1/me/fitness/") {
			return Response.json({
				api_version: 1,
				data: { revision: 0, profile: null, photo_png: null },
			});
		}
		assert.equal(url, "/api/v1/me/fitness/save/");
		assert.equal(opts.method, "POST");
		return Response.json(
			{
				api_version: 1,
				error: { message: "تغییر هم‌زمان", fields: { age: "سن" } },
			},
			{ status: 409 },
		);
	});
	assert.equal((await readSnapshot("fixture")).revision, 0);
	await assert.rejects(
		readSnapshot("fixture", { revision: 0 }),
		(e) => e instanceof ApiFailure && e.status === 409 && e.fields.age === "سن",
	);
	request.mock.mockImplementation(async () =>
		Response.json({ api_version: 1, data: { revision: 2 } }),
	);
	await assert.rejects(readSnapshot("fixture"), ApiFailure);
	request.mock.mockImplementation(
		async () => new Response(null, { status: 401 }),
	);
	await assert.rejects(readSnapshot("fixture"), { status: 401 });
});
