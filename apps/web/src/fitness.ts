export type Fitness = {
	age: number;
	height_cm: number;
	weight_kg: string;
	experience_months: number;
	days: string[];
	equipment: string[];
	goal: string;
	level: string;
	location: string;
};

export type Snapshot = {
	revision: number;
	profile: Fitness | null;
	photo_png: string | null;
};
export type Credentials = { token: string; name: string };
export type Challenge = {
	challenge_id: string;
	resend_after: number;
	expires_at: string;
};
export type Purpose = "register" | "login" | "recovery";
export type Metrics = Record<
	"age" | "height_cm" | "weight_kg" | "experience_months",
	string
>;
export type Issues = Record<string, string>;

export function ascii(text: string) {
	return text
		.trim()
		.replace(/[۰-۹٠-٩]/g, (digit) => String(digit.charCodeAt(0) & 15))
		.replace("٫", ".");
}

export function metricErrors(values: Metrics) {
	const valid = (
		field: keyof Metrics,
		min: number,
		max: number,
		decimal = false,
	) => {
		const n = ascii(values[field]);
		return (
			(decimal ? /^\d{1,3}(\.\d)?$/ : /^\d{1,4}$/).test(n) &&
			Number(n) >= min &&
			Number(n) <= max
		);
	};
	const errors: Issues = {};
	if (!valid("age", 1, 120)) errors.age = "سن را بین ۱ تا ۱۲۰ سال وارد کن.";
	if (!valid("height_cm", 50, 250))
		errors.height_cm = "قد را بین ۵۰ تا ۲۵۰ سانتی‌متر وارد کن.";
	if (!valid("weight_kg", 10, 400, true))
		errors.weight_kg = "وزن بین ۱۰ تا ۴۰۰ کیلوگرم با حداکثر یک رقم اعشار.";
	if (
		!valid("experience_months", 0, 1440) ||
		(!errors.age &&
			Number(ascii(values.experience_months)) > Number(ascii(values.age)) * 12)
	) {
		errors.experience_months = "سابقه را متناسب با سن و به ماه بنویس.";
	}
	return errors;
}

export class ApiFailure extends Error {
	readonly status: number;
	readonly fields: Issues;
	readonly wait: number;
	constructor(status: number, message: string, fields: Issues = {}, wait = 0) {
		super(message);
		this.status = status;
		this.fields = fields;
		this.wait = wait;
	}
}

export async function accountCall<T>(
	path: string,
	token?: string,
	body?: object,
	idempotencyKey?: string,
): Promise<T> {
	const unavailable = new ApiFailure(
		0,
		"اتصال به سرور برقرار نشد. دوباره تلاش کن.",
	);
	try {
		const response = await fetch(`/api/v1/${path}/`, {
			method: body ? "POST" : "GET",
			cache: "no-store",
			credentials: "omit",
			redirect: "error",
			signal: AbortSignal.timeout(10000),
			headers: {
				...(body && { "Content-Type": "application/json" }),
				...(token && { Authorization: `Bearer ${token}` }),
				...(idempotencyKey && { "Idempotency-Key": idempotencyKey }),
			},
			body: body && JSON.stringify(body),
		});
		if (response.status === 401)
			throw new ApiFailure(401, "نشستت پایان یافت. دوباره وارد شو.");
		if (!response.headers.get("content-type")?.startsWith("application/json"))
			throw unavailable;
		const result = await response.json();
		if (result?.api_version !== 1) throw unavailable;
		if (!response.ok) {
			const error = result.error;
			if (typeof error?.message !== "string") throw unavailable;
			throw new ApiFailure(
				response.status,
				error.message,
				error.fields,
				Number(response.headers.get("Retry-After")),
			);
		}
		if (!result.data || typeof result.data !== "object") throw unavailable;
		return result.data;
	} catch (problem) {
		throw problem instanceof ApiFailure ? problem : unavailable;
	}
}

export function readSnapshot(token: string, change?: object) {
	return accountCall<Snapshot>(
		change ? "me/fitness/save" : "me/fitness",
		token,
		change,
	).then((value) => {
		if (
			!Number.isSafeInteger(value.revision) ||
			value.revision < 0 ||
			(value.revision === 0
				? value.profile !== null
				: !value.profile ||
					!Array.isArray(value.profile.days) ||
					!Array.isArray(value.profile.equipment) ||
					typeof value.profile.weight_kg !== "string" ||
					typeof value.profile.age !== "number" ||
					typeof value.profile.height_cm !== "number" ||
					typeof value.profile.experience_months !== "number") ||
			(value.photo_png !== null &&
				(typeof value.photo_png !== "string" ||
					!value.photo_png.startsWith("iVBOR") ||
					value.photo_png.length > 150000))
		) {
			throw new ApiFailure(0, "پاسخ پروفایل کامل نیست. دوباره تلاش کن.");
		}
		return value;
	});
}

export async function cropPhoto(file: File) {
	if (
		!["image/jpeg", "image/png", "image/webp"].includes(file.type) ||
		file.size > 6 * 1024 * 1024
	) {
		throw new Error();
	}
	const image = await createImageBitmap(file);
	try {
		const edge = Math.min(image.width, image.height);
		if (!edge || image.width * image.height > 32_000_000) throw new Error();
		const canvas = document.createElement("canvas");
		canvas.width = canvas.height = 160;
		const context = canvas.getContext("2d");
		if (!context) throw new Error();
		context.drawImage(
			image,
			(image.width - edge) / 2,
			(image.height - edge) / 2,
			edge,
			edge,
			0,
			0,
			160,
			160,
		);
		const bytes = context.getImageData(0, 0, 160, 160).data;
		let raw = "";
		for (let i = 0; i < bytes.length; i += 4096)
			raw += String.fromCharCode(...bytes.subarray(i, i + 4096));
		return { pixels: btoa(raw), preview: canvas.toDataURL("image/png") };
	} finally {
		image.close();
	}
}
