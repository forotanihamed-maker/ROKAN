export const roles = {
	system: "مدیر سامانه",
	coach: "مربی",
	editor: "ویراستار",
	support: "پشتیبان",
	competition: "مدیر مسابقات",
	shop: "مدیر فروشگاه",
	finance: "مالی",
	disabled: "بدون دسترسی",
} as const;

export const scopes = {
	all: "همهٔ منابع مجاز",
	boxing: "بوکس",
	mma: "ام‌ام‌ای",
	bodybuilding: "بدنسازی",
};
export type Role = keyof typeof roles;
export type Scope = keyof typeof scopes;
export type Grant = { role: Role; scope: Scope; revision: number };
export type Member = Grant & { id: string; display_name: string };
export type Identity = {
	member: Member;
	permissions: string[];
	expires_at: string;
};
export type Login = Identity & { access_token: string };
export type DirectoryRow = Member & { editable: boolean; has_session: boolean };
type AuditValue =
	Grant | { active: boolean } | { status: string; revision?: number } | null;
export type EventRow = {
	id: string;
	actor_id: string | null;
	actor_name: string | null;
	target_id: string;
	target_type: string;
	occurred_at: string;
	request_id: string;
	action: string;
	reason: string;
	before: AuditValue;
	after: AuditValue;
};
export type StaffPage<T> = { items: T[]; page: number; has_more: boolean };

export const capabilities: Record<string, string> = {
	"staff.manage": "مدیریت دسترسی‌ها",
	"audit.read": "مشاهدهٔ سابقهٔ اقدامات",
	"user.read": "مشاهدهٔ حساب‌ها",
	"user.suspend": "تعلیق و فعال‌سازی حساب",
	"report.resolve": "رسیدگی به گزارش تخلف",
	"quota.change": "تنظیم سهمیه",
	"message.schedule": "زمان‌بندی پیام",
	"plan.manage": "مدیریت طرح‌ها",
	"report.read": "مشاهدهٔ گزارش",
	"lesson.read": "مشاهدهٔ درس",
	"lesson.review": "بازبینی درس",
	"food.review": "بازبینی غذا",
	"analysis.review": "ارزیابی تحلیل",
	"lesson.edit": "ویرایش درس",
	"lesson.publish": "انتشار درس",
	"food.edit": "ویرایش غذا",
	"ticket.handle": "رسیدگی به درخواست",
	"order.read": "مشاهدهٔ سفارش",
	"duel.read": "مشاهدهٔ دوئل",
	"duel.resolve": "بررسی اعتراض",
	"rank.adjust": "اصلاح رتبه",
	"reward.manage": "مدیریت جوایز",
	"product.edit": "ویرایش کالا",
	"stock.edit": "مدیریت موجودی",
	"order.fulfill": "ارسال سفارش",
	"payment.read": "مشاهدهٔ پرداخت",
	"payment.refund": "بازپرداخت",
	"wallet.reconcile": "تطبیق کیف پول",
	"report.finance": "گزارش مالی",
};

export function canScope(role: Role) {
	return ["coach", "editor", "competition"].includes(role);
}

export function asDigits(input: string) {
	return input
		.trim()
		.replace(/[۰-۹٠-٩]/g, (digit) => String(digit.charCodeAt(0) & 15));
}

export class StaffError extends Error {
	readonly status: number;
	constructor(message: string, status = 0) {
		super(message);
		this.status = status;
	}
}

export function failure(e: unknown) {
	return e instanceof StaffError
		? e
		: new StaffError("ارتباط با سرور برقرار نشد. دوباره تلاش کنید.");
}

export async function staffCall<T>(
	path: string,
	token?: string,
	body?: object,
	idempotencyKey?: string,
): Promise<T> {
	const invalid = new StaffError("پاسخ سرور معتبر نیست. دوباره تلاش کنید.");
	try {
		const route = path.startsWith("admin/") ? path : `staff/${path}`;
		const response = await fetch(`/api/v1/${route}/`, {
			method: body ? "POST" : "GET",
			cache: "no-store",
			credentials: "omit",
			redirect: "error",
			signal: AbortSignal.timeout(12000),
			headers: {
				...(body && { "Content-Type": "application/json" }),
				...(token && { Authorization: `Bearer ${token}` }),
				...(idempotencyKey && { "Idempotency-Key": idempotencyKey }),
			},
			body: body && JSON.stringify(body),
		});
		if (response.status === 401)
			throw new StaffError("نشست مدیریت پایان یافت. دوباره وارد شوید.", 401);
		if (!response.headers.get("content-type")?.startsWith("application/json"))
			throw invalid;
		const value = await response.json();
		if (value?.api_version !== 1) throw invalid;
		if (!response.ok) {
			if (typeof value.error?.message !== "string") throw invalid;
			throw new StaffError(value.error.message, response.status);
		}
		const data = value.data;
		if (!data || typeof data !== "object") throw invalid;
		if (path === "verify" || path === "me") {
			if (
				!data.member ||
				!Object.hasOwn(roles, data.member.role) ||
				data.member.role === "disabled" ||
				!Object.hasOwn(scopes, data.member.scope) ||
				!Array.isArray(data.permissions) ||
				typeof data.member.display_name !== "string" ||
				!Number.isFinite(Date.parse(data.expires_at)) ||
				(path === "verify" && !/^[\w-]{43}$/.test(data.access_token))
			)
				throw invalid;
		}
		if (
			["directory", "audit", "admin/accounts", "admin/reports"].includes(
				path,
			) &&
			(!Array.isArray(data.items) ||
				!Number.isInteger(data.page) ||
				typeof data.has_more !== "boolean")
		)
			throw invalid;
		if (path === "challenges" && !/^[a-f0-9-]{36}$/.test(data.challenge_id))
			throw invalid;
		return data;
	} catch (e) {
		throw failure(e);
	}
}
