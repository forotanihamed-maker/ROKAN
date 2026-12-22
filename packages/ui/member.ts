export const categories = {
	abuse: "رفتار نامناسب",
	cheating: "تقلب",
	spam: "مزاحمت و هرزنامه",
	other: "سایر موارد",
};

export const reportLabels = {
	open: "در انتظار بررسی",
	confirmed: "تخلف تأیید شد",
	dismissed: "رد شد",
};
export const accountLabels = {
	active: "فعال",
	suspended: "تعلیق‌شده",
	closed: "بسته‌شده",
};
export const localDate = new Intl.DateTimeFormat("fa-IR-u-ca-persian", {
	dateStyle: "medium",
	timeStyle: "short",
	timeZone: "Asia/Tehran",
});
export type ReportReceipt = {
	id: string;
	status: keyof typeof reportLabels;
	category: keyof typeof categories;
	created_at: string;
};
