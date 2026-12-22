import { useEffect, useRef, useState, type FormEvent } from "react";
import { digits, numberFa } from "../../../packages/ui/format";
import { Icon } from "../../../packages/ui/Icon";
import {
	accountLabels,
	categories,
	localDate,
	reportLabels,
	type ReportReceipt,
} from "../../../packages/ui/member";
import { failure, staffCall, type StaffPage } from "./staffApi";
import "./members.css";

type Athlete = {
	id: string;
	display_name: string;
	public_code: string;
	phone_suffix: string | null;
	revision: number;
	status: keyof typeof accountLabels;
	created_at: string;
};
type Case = ReportReceipt & {
	subject: Athlete;
	description: string;
	reason: string;
	resolved_at: string | null;
};
type File = Athlete & {
	deletion: { id: string; closed_at: string; pending_files: number } | null;
	reports: { total: number; pending: number };
	sessions: { active: boolean; client: string; created_at: string }[];
	history: {
		at: string;
		status: Athlete["status"];
		reason: string | null;
		request_id: string;
	}[];
};
type Auth = { token: string; expire: (message: string) => void };
type Action = { user: Athlete; report?: Case };
const date = (value: string) => localDate.format(new Date(value));

function AthleteLabel({ user }: { user: Athlete }) {
	return (
		<div className="member-name">
			<strong>{user.display_name}</strong>
			<small>
				{user.phone_suffix && <>پایان شماره {digits(user.phone_suffix)} · </>}
				{accountLabels[user.status]}
			</small>
		</div>
	);
}

function Decision({
	action,
	token,
	expire,
	finish,
}: Auth & { action: Action; finish: (id?: string) => void }) {
	const { user, report } = action;
	const [reason, setReason] = useState("");
	const [outcome, setOutcome] = useState(
		report ? "" : user.status === "active" ? "suspended" : "active",
	);
	const [review, setReview] = useState(false);
	const [busy, setBusy] = useState(false);
	const [message, setMessage] = useState("");
	const [stale, setStale] = useState(false);
	const retry = useRef({ key: "", id: "" });
	const label = report
		? "ثبت نتیجهٔ بررسی"
		: outcome === "suspended"
			? "تعلیق حساب"
			: "فعال‌سازی حساب";
	async function submit(event: FormEvent) {
		event.preventDefault();
		if (busy || stale) return;
		if (!outcome || reason.trim().length < 3)
			return setMessage("نتیجه و دلیل اقدام را کامل کنید.");
		setMessage("");
		if (!review) return setReview(true);
		setBusy(true);
		try {
			const body = {
				status: outcome,
				reason: reason.trim(),
				...(!report && { revision: user.revision }),
			};
			const key = JSON.stringify(body);
			if (retry.current.key !== key)
				retry.current = { key, id: crypto.randomUUID() };
			const result = await staffCall<{ request_id: string }>(
				report
					? `admin/reports/${report.id}/resolve`
					: `admin/accounts/${user.id}/status`,
				token,
				body,
				retry.current.id,
			);
			finish(result.request_id);
		} catch (e) {
			const p = failure(e);
			if (p.status === 401) return expire(p.message);
			setMessage(p.message);
			setStale(p.status === 409 || p.status === 404);
		} finally {
			setBusy(false);
		}
	}
	return (
		<form className="staff-stack staff-panel member-decision" onSubmit={submit}>
			<h2>{label}</h2>
			<AthleteLabel user={user} />
			{report && (
				<p className="member-note">
					{categories[report.category]} · {report.description}
				</p>
			)}
			<fieldset disabled={busy || review} className="staff-stack">
				{report && (
					<label>
						نتیجهٔ بررسی
						<select
							value={outcome}
							onChange={(e) => setOutcome(e.target.value)}
						>
							<option value="">انتخاب کنید</option>
							<option value="confirmed">تأیید تخلف</option>
							<option value="dismissed">رد گزارش</option>
						</select>
					</label>
				)}
				<label>
					دلیل اقدام
					<input
						maxLength={180}
						placeholder="بدون درج اطلاعات شخصی"
						value={reason}
						onChange={(e) => setReason(e.target.value)}
					/>
				</label>
			</fieldset>
			<p className="staff-muted">
				{report
					? "تصمیم دربارهٔ گزارش، وضعیت حساب را تغییر نمی‌دهد."
					: outcome === "suspended"
						? "همهٔ نشست‌های ورزشکار بسته می‌شوند و تا رفع تعلیق امکان ورود ندارد."
						: "ورزشکار با درخواست کد جدید می‌تواند وارد شود."}
			</p>
			{message && (
				<p className="staff-error" role="alert">
					{message}
				</p>
			)}
			<div className="staff-buttons">
				{!stale && (
					<button className="staff-primary" type="submit" disabled={busy}>
						{busy ? "در حال ثبت…" : review ? "تأیید نهایی" : "بازبینی تصمیم"}
					</button>
				)}
				{review && !stale && (
					<button
						className="staff-link"
						type="button"
						disabled={busy}
						onClick={() => setReview(false)}
					>
						ویرایش
					</button>
				)}
				<button
					className="staff-link"
					type="button"
					disabled={busy}
					onClick={() => finish()}
				>
					{stale ? "دریافت وضعیت تازه" : "انصراف"}
				</button>
			</div>
		</form>
	);
}

function CaseFile({
	file,
	canSuspend,
	decide,
}: {
	file: File;
	canSuspend: boolean;
	decide: (a: Action) => void;
}) {
	return (
		<article className="staff-stack">
			<div className="staff-panel staff-stack">
				<div className="staff-between">
					<AthleteLabel user={file} />
					{canSuspend && file.status !== "closed" && (
						<button
							type="button"
							className="staff-link"
							onClick={() => decide({ user: file })}
						>
							{file.status === "active" ? "تعلیق حساب" : "فعال‌سازی حساب"}
						</button>
					)}
				</div>
				{file.deletion ? (
					<section className="staff-stack">
						<strong>ابطال دسترسی در {date(file.deletion.closed_at)}</strong>
						<span>
							رسید حذف <bdi>{file.deletion.id}</bdi>
						</span>
						<span>
							{file.deletion.pending_files
								? `${numberFa(file.deletion.pending_files)} فایل در انتظار پاک‌سازی`
								: "پاک‌سازی فایل‌ها کامل شد"}
						</span>
					</section>
				) : (
					<p className="staff-muted">
						عضویت از {date(file.created_at)} · شناسهٔ ورزشکار{" "}
						<bdi>{file.public_code}</bdi>
					</p>
				)}
				<p>
					{numberFa(file.reports.total)} گزارش دریافتی ·{" "}
					{numberFa(file.reports.pending)} در انتظار بررسی
				</p>
			</div>
			<div className="member-columns">
				<section className="staff-panel">
					<h2>نشست‌های اخیر</h2>
					{!file.sessions.length && (
						<p className="staff-muted">نشستی ثبت نشده است.</p>
					)}
					{file.sessions.map((session, i) => (
						<div key={session.created_at + String(i)} className="member-line">
							<span>
								{session.client === "android" ? "اندروید" : "وب"} ·{" "}
								{session.active ? "فعال" : "پایان‌یافته"}
							</span>
							<time dateTime={session.created_at}>
								{date(session.created_at)}
							</time>
						</div>
					))}
				</section>
				<section className="staff-panel">
					<h2>سابقهٔ وضعیت</h2>
					{!file.history.length && (
						<p className="staff-muted">وضعیت حساب تغییری نکرده است.</p>
					)}
					{file.history.map((event) => (
						<div key={event.request_id + event.at} className="member-line">
							<strong>{accountLabels[event.status]}</strong>
							<time dateTime={event.at}>{date(event.at)}</time>
							{event.reason && <p>{event.reason}</p>}
							<bdi>{event.request_id}</bdi>
						</div>
					))}
				</section>
			</div>
		</article>
	);
}

export function MemberDesk({
	reports,
	token,
	expire,
	canSuspend,
}: Auth & { reports: boolean; canSuspend: boolean }) {
	const [term, setTerm] = useState("");
	const [filter, setFilter] = useState({
		page: 1,
		query: "",
		status: reports ? "open" : "all",
	});
	const [selected, select] = useState("");
	const [action, decide] = useState<Action>();
	const [receipt, setReceipt] = useState("");
	const [message, setMessage] = useState("");
	const [list, setList] = useState<StaffPage<Athlete | Case>>();
	const [file, setFile] = useState<File>();
	const labels = reports ? reportLabels : accountLabels;
	useEffect(() => {
		let active = true;
		setList(undefined);
		setFile(undefined);
		setMessage("");
		const handler = (e: unknown) => {
			if (!active) return;
			const p = failure(e);
			if (p.status === 401) expire(p.message);
			else setMessage(p.message);
		};
		if (selected) {
			staffCall<File>(`admin/accounts/${selected}`, token)
				.then((row) => {
					if (active) setFile(row);
				})
				.catch(handler);
		} else {
			staffCall<StaffPage<Athlete | Case>>(
				reports ? "admin/reports" : "admin/accounts",
				token,
				filter,
			)
				.then((data) => {
					if (active) setList(data);
				})
				.catch(handler);
		}
		return () => {
			active = false;
		};
	}, [selected, filter, token, expire, reports]);
	function reload(id = "") {
		decide(undefined);
		setReceipt(id);
		setFilter((current) => ({ ...current }));
	}
	function open(id: string) {
		setReceipt("");
		setFile(undefined);
		setList(undefined);
		select(id);
	}
	if (action)
		return (
			<Decision action={action} finish={reload} token={token} expire={expire} />
		);
	return (
		<div className="member-desk staff-stack">
			{selected ? (
				<div className="staff-between">
					<button type="button" className="staff-link" onClick={() => open("")}>
						بازگشت به {reports ? "گزارش‌ها" : "کاربران"}
					</button>
					<button className="staff-link" type="button" onClick={() => reload()}>
						تازه‌سازی پرونده
					</button>
				</div>
			) : (
				<form
					className="staff-search member-search"
					onSubmit={(e) => {
						e.preventDefault();
						setReceipt("");
						setFilter({ ...filter, page: 1, query: term.trim() });
					}}
				>
					<label>
						<Icon name="search" size={18} />
						<input
							aria-label="جست‌وجوی پرونده"
							maxLength={80}
							placeholder={
								reports
									? "شناسهٔ گزارش یا نام ورزشکار"
									: "نام، شماره، شناسه یا رسید حذف"
							}
							value={term}
							onChange={(e) => setTerm(e.target.value)}
						/>
					</label>
					<select
						aria-label="فیلتر وضعیت"
						value={filter.status}
						onChange={(e) => {
							setReceipt("");
							setFilter({
								page: 1,
								status: e.target.value,
								query: term.trim(),
							});
						}}
					>
						<option value="all">همهٔ وضعیت‌ها</option>
						{Object.entries(labels).map(([v, label]) => (
							<option key={v} value={v}>
								{label}
							</option>
						))}
					</select>
					<button type="submit" className="staff-primary">
						جست‌وجو
					</button>
					<button
						type="button"
						className="staff-link"
						aria-label="تازه‌سازی"
						onClick={() => reload()}
					>
						<Icon name="refresh" size={18} />
					</button>
				</form>
			)}
			{receipt && (
				<p role="status" className="staff-success">
					تصمیم ثبت شد. شناسهٔ پیگیری <bdi>{receipt}</bdi>
				</p>
			)}
			{message ? (
				<p className="staff-error" role="alert">
					{message}
				</p>
			) : (
				!file && !list && <p role="status">در حال دریافت اطلاعات…</p>
			)}
			{selected && file && (
				<CaseFile file={file} canSuspend={canSuspend} decide={decide} />
			)}
			{!selected && list && (
				<>
					<div className="staff-panel staff-rows">
						{!list.items.length && (
							<p className="staff-muted">پرونده‌ای با این مشخصات پیدا نشد.</p>
						)}
						{list.items.map((row) =>
							"subject" in row ? (
								<article className="member-case" key={row.id}>
									<div className="staff-between">
										<strong>
											{categories[row.category]} · {reportLabels[row.status]}
										</strong>
										<time dateTime={row.created_at}>
											{date(row.created_at)}
										</time>
									</div>
									<p className="member-note">{row.description}</p>
									<bdi>{row.id}</bdi>
									{row.resolved_at && (
										<p>
											نتیجه در {date(row.resolved_at)} · {row.reason}
										</p>
									)}
									<div className="staff-between">
										<AthleteLabel user={row.subject} />
										<div className="staff-buttons">
											<button
												className="staff-link"
												type="button"
												onClick={() => open(row.subject.id)}
											>
												پروندهٔ ورزشکار
											</button>
											{row.status === "open" && (
												<button
													className="staff-primary"
													type="button"
													onClick={() =>
														decide({ report: row, user: row.subject })
													}
												>
													بررسی گزارش
												</button>
											)}
										</div>
									</div>
								</article>
							) : (
								<article key={row.id} className="staff-person">
									<AthleteLabel user={row} />
									<div>
										عضویت <small>{date(row.created_at)}</small>
									</div>
									<button
										type="button"
										className="staff-link"
										onClick={() => open(row.id)}
									>
										مشاهدهٔ پرونده
									</button>
								</article>
							),
						)}
					</div>
					<div className="staff-between">
						<button
							className="staff-link"
							type="button"
							disabled={list.page <= 1}
							onClick={() => setFilter({ ...filter, page: list.page - 1 })}
						>
							صفحهٔ قبل
						</button>
						<span>صفحهٔ {numberFa(list.page)}</span>
						<button
							className="staff-link"
							type="button"
							disabled={!list.has_more}
							onClick={() => setFilter({ ...filter, page: list.page + 1 })}
						>
							صفحهٔ بعد
						</button>
					</div>
				</>
			)}
		</div>
	);
}
