import { useEffect, useRef, useState, type FormEvent } from "react";
import {
	categories,
	reportLabels,
	localDate,
	type ReportReceipt,
} from "../../../packages/ui/member";
import { Icon } from "../../../packages/ui/Icon";
import { accountCall, ApiFailure, ascii } from "./fitness";
import { PrivacyPanel } from "./PrivacyPanel";
import "./settings.css";

const preferences = {
	show_name: "نمایش نام من به دیگران در پیگیری گزارش",
	allow_invites: "پذیرش دعوت به دوئل",
	motivation: "پیام انگیزشی روز",
	training: "یادآوری تمرین",
	challenges: "چالش روزانه",
	results: "نتیجهٔ مسابقات",
};
type Option = keyof typeof preferences;
type Snapshot = {
	display_name: string;
	public_code: string;
	revision: number;
	options: Record<Option, boolean>;
};
type Session = {
	id: string;
	client: string;
	current: boolean;
	created_at: string;
};
type Report = ReportReceipt & { name: string | null };
const options = Object.keys(preferences) as Option[];
const tabs = ["تنظیمات", "نشست‌ها", "گزارش تخلف", "تصویر و حذف حساب"];
const uuid = /^[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}$/;
function valid(value: Snapshot) {
	if (
		!Number.isSafeInteger(value.revision) ||
		value.revision < 0 ||
		!uuid.test(value.public_code) ||
		typeof value.display_name !== "string" ||
		!options.every((k) => typeof value.options?.[k] === "boolean")
	)
		throw new ApiFailure(0, "پاسخ تنظیمات کامل نیست.");
	return value;
}

export function MemberSettings({
	token,
	expire,
	onName,
	working,
}: {
	token: string;
	expire: (message: string) => void;
	onName: (name: string) => void;
	working: (busy: boolean) => void;
}) {
	const [tab, choose] = useState(0);
	const [snapshot, update] = useState<Snapshot>();
	const [sessions, setSessions] = useState<Session[]>([]);
	const [reports, setReports] = useState<Report[]>([]);
	const [reason, describe] = useState("");
	const [category, select] = useState("abuse");
	const [code, setCode] = useState("");
	const [refresh, reload] = useState(0);
	const [busy, setBusy] = useState(false);
	const [loading, setLoading] = useState(true);
	const [notice, say] = useState("");
	const [error, fail] = useState("");
	const [conflict, setConflict] = useState(false);
	const [revoke, confirm] = useState("");
	const retry = useRef({ key: "", id: "" });
	useEffect(() => {
		let active = true;
		if (refresh) update(undefined);
		setLoading(true);
		fail("");
		say("");
		setConflict(false);
		accountCall<Snapshot>("me/settings", token)
			.then(valid)
			.then((data) => {
				if (active) update(data);
			})
			.catch((e) => {
				if (!active) return;
				if (e instanceof ApiFailure && e.status === 401) expire(e.message);
				else fail("دریافت تنظیمات ممکن نشد. دوباره تلاش کن.");
			})
			.finally(() => {
				if (active) setLoading(false);
			});
		return () => {
			active = false;
		};
	}, [token, expire, refresh]);

	async function run(task: () => Promise<void>, saving = false) {
		if (busy) return;
		working(true);
		setBusy(true);
		say("");
		fail("");
		try {
			await task();
		} catch (e) {
			if (e instanceof ApiFailure && e.status === 401) return expire(e.message);
			if (saving && e instanceof ApiFailure && e.status === 409)
				setConflict(true);
			fail(e instanceof ApiFailure ? e.message : "دریافت پاسخ معتبر ممکن نشد.");
		} finally {
			working(false);
			setBusy(false);
		}
	}
	async function fetchTab(next: number) {
		choose(next);
		confirm("");
		say("");
		fail("");
		if (next === 0 || next === 3) return;
		await run(async () => {
			if (next === 1) {
				setSessions([]);
				const items = await accountCall<Session[]>("auth/sessions", token);
				if (
					!Array.isArray(items) ||
					items.some(
						(s) =>
							!uuid.test(s.id) || !Number.isFinite(Date.parse(s.created_at)),
					)
				)
					throw Error();
				setSessions(items);
			} else {
				setReports([]);
				const data = await accountCall<{ items: Report[] }>(
					"me/reports",
					token,
				);
				if (
					!Array.isArray(data.items) ||
					data.items.some(
						(item) =>
							!uuid.test(item.id) ||
							!Object.hasOwn(reportLabels, item.status) ||
							!Object.hasOwn(categories, item.category) ||
							(item.name !== null && typeof item.name !== "string"),
					)
				)
					throw Error();
				setReports(data.items);
			}
		});
	}
	function save(e: FormEvent) {
		e.preventDefault();
		if (!snapshot || conflict) return;
		if (snapshot.display_name.trim().length < 2)
			return fail("نام نمایشی را کامل کن.");
		const { revision, display_name, options } = snapshot;
		run(async () => {
			const next = valid(
				await accountCall<Snapshot>("me/settings/save", token, {
					revision,
					display_name,
					options,
				}),
			);
			update(next);
			onName(next.display_name);
			say("تنظیمات ذخیره شد.");
		}, true);
	}
	function submit(e: FormEvent) {
		e.preventDefault();
		const public_code = ascii(code).toLowerCase();
		if (!uuid.test(public_code) || public_code === snapshot?.public_code)
			return fail("شناسهٔ ورزشکار دیگری را وارد کن.");
		if (reason.trim().length < 5)
			return fail("شرح گزارش باید دست‌کم پنج نویسه باشد.");
		run(async () => {
			const body = { public_code, category, description: reason.trim() };
			const key = JSON.stringify(body);
			if (retry.current.key !== key)
				retry.current = { key, id: crypto.randomUUID() };
			const result = await accountCall<{ id: string }>(
				"me/reports/create",
				token,
				body,
				retry.current.id,
			);
			if (!uuid.test(result.id)) throw Error();
			retry.current = { key: "", id: "" };
			setCode("");
			describe("");
			say(`گزارش ثبت شد. شناسهٔ پیگیری ${result.id}`);
			const latest = await accountCall<{ items: Report[] }>(
				"me/reports",
				token,
			);
			if (!Array.isArray(latest.items)) throw Error();
			setReports(latest.items);
		});
	}
	if (loading) return <p role="status">در حال دریافت تنظیمات…</p>;
	if (!snapshot)
		return (
			<div className="fit-card">
				<p role="alert" className="fit-error">
					{error}
				</p>
				<button
					className="primary"
					type="button"
					onClick={() => reload((v) => v + 1)}
				>
					تلاش دوباره
				</button>
			</div>
		);
	const toggle = (id: Option) => (
		<label className="pref-switch" key={id}>
			{preferences[id]}
			<input
				type="checkbox"
				checked={snapshot.options[id]}
				onChange={(e) => {
					say("");
					update({
						...snapshot,
						options: { ...snapshot.options, [id]: e.target.checked },
					});
				}}
			/>
		</label>
	);
	return (
		<section className="fit-card preference-box">
			<h2>حریم خصوصی و حساب</h2>
			<fieldset className="fit-tabs" disabled={busy} aria-label="تنظیمات حساب">
				{tabs.map((label, i) => (
					<button
						type="button"
						key={label}
						aria-pressed={tab === i}
						onClick={() => fetchTab(i)}
					>
						{label}
					</button>
				))}
			</fieldset>
			<div className="pref-code">
				<span className="fit-help">شناسهٔ ورزشکار برای پیگیری و گزارش</span>
				<bdi dir="ltr">{snapshot.public_code}</bdi>
				<button
					type="button"
					disabled={busy}
					onClick={() =>
						run(async () => {
							await navigator.clipboard.writeText(snapshot.public_code);
							say("شناسه کپی شد.");
						})
					}
				>
					کپی شناسه
				</button>
			</div>
			{notice && (
				<p className="fit-ok" role="status">
					{notice}
				</p>
			)}
			{error && (
				<p className="fit-error" role="alert">
					{error}
				</p>
			)}
			{busy && (
				<p className="fit-help" role="status">
					در حال دریافت پاسخ…
				</p>
			)}
			{tab === 3 && (
				<PrivacyPanel
					token={token}
					expire={expire}
					busy={busy}
					working={(value) => {
						setBusy(value);
						working(value);
					}}
				/>
			)}
			{tab === 0 && (
				<form onSubmit={save}>
					<fieldset className="pref-group" disabled={busy}>
						<label className="fit-input">
							نام نمایشی
							<input
								value={snapshot.display_name}
								maxLength={60}
								onChange={(e) => {
									say("");
									update({ ...snapshot, display_name: e.target.value });
								}}
							/>
						</label>
						<h3>حریم خصوصی</h3>
						{options.slice(0, 2).map(toggle)}
						<h3>اعلان‌ها</h3>
						<p className="fit-help">
							انتخاب‌ها روی حساب ذخیره می‌شوند. ارسال اعلان و دعوت دوئل هنوز فعال
							نیست.
						</p>
						{options.slice(2).map(toggle)}
						{conflict ? (
							<button
								className="primary"
								type="button"
								onClick={() => reload((v) => v + 1)}
							>
								کنار گذاشتن تغییرات و دریافت نسخهٔ جدید
							</button>
						) : (
							<button className="primary" type="submit">
								<Icon name="check" size={18} />
								ذخیرهٔ تنظیمات
							</button>
						)}
					</fieldset>
				</form>
			)}
			{tab === 1 && (
				<div className="pref-group">
					<div className="pref-line">
						<h3>دستگاه‌های فعال</h3>
						<button type="button" disabled={busy} onClick={() => fetchTab(1)}>
							به‌روزرسانی
						</button>
					</div>
					{sessions.map((item) => (
						<div className="pref-line" key={item.id}>
							<div>
								{item.client === "android" ? "اندروید" : "وب"}
								<small className="fit-help">
									{localDate.format(new Date(item.created_at))}
								</small>
							</div>
							{item.current ? (
								<strong>همین دستگاه</strong>
							) : revoke === item.id ? (
								<div className="fit-actions">
									<button
										type="button"
										disabled={busy}
										onClick={() =>
											run(async () => {
												await accountCall(
													`auth/sessions/${item.id}/revoke`,
													token,
													{},
												);
												setSessions((s) => s.filter((x) => x.id !== item.id));
												confirm("");
												say("نشست بسته شد.");
											})
										}
									>
										تأیید خروج
									</button>
									<button
										type="button"
										disabled={busy}
										onClick={() => confirm("")}
									>
										انصراف
									</button>
								</div>
							) : (
								<button
									type="button"
									disabled={busy}
									onClick={() => confirm(item.id)}
								>
									بستن نشست
								</button>
							)}
						</div>
					))}
				</div>
			)}
			{tab === 2 && (
				<>
					<form onSubmit={submit}>
						<fieldset disabled={busy} className="pref-group">
							<label className="fit-input">
								شناسهٔ ورزشکار دیگر
								<input
									dir="ltr"
									value={code}
									maxLength={36}
									onChange={(e) => setCode(e.target.value)}
								/>
							</label>
							<label className="fit-input">
								موضوع گزارش
								<select
									value={category}
									onChange={(e) => select(e.target.value)}
								>
									{Object.entries(categories).map(([v, label]) => (
										<option key={v} value={v}>
											{label}
										</option>
									))}
								</select>
							</label>
							<label className="fit-input">
								شرح گزارش
								<input
									placeholder="بدون اطلاعات شخصی"
									value={reason}
									maxLength={500}
									onChange={(e) => describe(e.target.value)}
								/>
							</label>
							<button type="submit" className="primary">
								ثبت گزارش
							</button>
						</fieldset>
					</form>
					<div className="pref-line">
						<h3>گزارش‌های اخیر من</h3>
						<button type="button" disabled={busy} onClick={() => fetchTab(2)}>
							به‌روزرسانی
						</button>
					</div>
					{!error && !busy && !reports.length && (
						<p className="fit-help">هنوز گزارشی ثبت نکرده‌ای.</p>
					)}
					{reports.map((row) => (
						<div className="pref-group" key={row.id}>
							<div className="pref-line">
								<span>
									{categories[row.category]}
									{row.name && ` · ${row.name}`}
								</span>
								<strong>{reportLabels[row.status]}</strong>
							</div>
							<bdi dir="ltr">{row.id}</bdi>
						</div>
					))}
				</>
			)}
		</section>
	);
}
