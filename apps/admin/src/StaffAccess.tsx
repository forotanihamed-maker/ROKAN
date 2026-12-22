import { useEffect, useRef, useState, type FormEvent } from "react";
import { accountLabels, reportLabels } from "../../../packages/ui/member";
import { Icon } from "../../../packages/ui/Icon";
import { numberFa } from "../../../packages/ui/format";
import {
	type DirectoryRow,
	type EventRow,
	type Role,
	type Scope,
	type StaffPage,
	canScope,
	roles,
	scopes,
	failure,
	staffCall,
} from "./staffApi";

const actions: Record<string, string> = {
	"staff.login": "ورود دومرحله‌ای",
	"staff.logout": "خروج از پنل",
	"staff.change": "تغییر دسترسی",
	"staff.revoke": "پایان نشست‌ها",
	"staff.provision": "ایجاد حساب",
	"staff.reset": "بازنشانی دسترسی",
	"account.status": "تغییر وضعیت ورزشکار",
	"report.resolve": "رسیدگی به تخلف",
};
const moment = new Intl.DateTimeFormat("fa-IR-u-ca-persian", {
	dateStyle: "medium",
	timeStyle: "medium",
	timeZone: "Asia/Tehran",
});

function describe(value: EventRow["before"]) {
	if (!value) return "—";
	if ("status" in value) {
		const labels: Record<string, string> = {
			...accountLabels,
			...reportLabels,
		};
		return (
			(labels[value.status] ?? "نامشخص") +
			(value.revision ? ` · نسخهٔ ${numberFa(value.revision)}` : "")
		);
	}
	if ("active" in value) return value.active ? "نشست فعال" : "نشست بسته";
	return `${roles[value.role]} · ${scopes[value.scope]} · نسخهٔ ${numberFa(value.revision)}`;
}

function Entry({ row }: { row: EventRow }) {
	return (
		<details className="staff-event">
			<summary>
				<span>{actions[row.action] ?? row.action}</span>
				<span>{row.actor_name ?? "اپراتور محلی"}</span>
				<time dateTime={row.occurred_at}>
					{moment.format(new Date(row.occurred_at))}
				</time>
			</summary>
			<dl>
				<dt>دلیل</dt>
				<dd>{row.reason}</dd>
				<dt>پیش از تغییر</dt>
				<dd>{describe(row.before)}</dd>
				<dt>پس از تغییر</dt>
				<dd>{describe(row.after)}</dd>
				<dt>شناسهٔ مدیر</dt>
				<dd>
					<bdi>{row.actor_id ?? "ترمینال محلی"}</bdi>
				</dd>
				<dt>{row.target_type === "report" ? "شناسهٔ گزارش" : "شناسهٔ حساب"}</dt>
				<dd>
					<bdi>{row.target_id}</bdi>
				</dd>
				<dt>شناسهٔ پیگیری</dt>
				<dd>
					<bdi>{row.request_id}</bdi>
				</dd>
				<dt>شناسهٔ رویداد</dt>
				<dd>
					<bdi>{row.id}</bdi>
				</dd>
			</dl>
		</details>
	);
}

type AccessProps = { token: string; expire: (message: string) => void };
function ChangeGrant({
	member,
	token,
	expire,
	done,
	cancel,
}: AccessProps & {
	member: DirectoryRow;
	done: (id: string) => void;
	cancel: () => void;
}) {
	const [role, setRole] = useState<Role>(member.role);
	const [scope, setScope] = useState<Scope>(member.scope);
	const [reason, setReason] = useState("");
	const [busy, setBusy] = useState(false);
	const [confirmed, confirm] = useState(false);
	const [message, setMessage] = useState("");
	const [stale, conflict] = useState(false);
	const retry = useRef({ key: "", id: "" });
	const changed = role !== member.role || scope !== member.scope;
	const action = changed ? "change" : "revoke";
	const label = changed ? "ثبت تغییر دسترسی" : "پایان همهٔ نشست‌ها";
	async function submit(e: FormEvent) {
		e.preventDefault();
		if (busy || stale) return;
		if (reason.trim().length < 3)
			return setMessage("دلیل این اقدام را در حداقل سه نویسه بنویسید.");
		if (!confirmed) {
			confirm(true);
			setMessage("");
			return;
		}
		setBusy(true);
		setMessage("");
		try {
			const payload = {
				action,
				role,
				scope,
				revision: member.revision,
				reason: reason.trim(),
			};
			const key = JSON.stringify(payload);
			if (retry.current.key !== key)
				retry.current = { key, id: crypto.randomUUID() };
			const result = await staffCall<{ request_id: string }>(
				`access/${member.id}`,
				token,
				payload,
				retry.current.id,
			);
			done(result.request_id);
		} catch (error) {
			const err = failure(error);
			if (err.status === 401) expire(err.message);
			else {
				setMessage(err.message);
				conflict(err.status === 409);
			}
		} finally {
			setBusy(false);
		}
	}
	return (
		<form className="staff-stack staff-panel" onSubmit={submit}>
			<h2>مدیریت دسترسی · {member.display_name}</h2>
			<p className="staff-muted">
				{roles[member.role]} · {scopes[member.scope]}
			</p>
			<fieldset className="staff-fields" disabled={busy || confirmed}>
				<label>
					نقش
					<select
						value={role}
						onChange={(e) => {
							const next = e.target.value as Role;
							setRole(next);
							if (!canScope(next)) setScope("all");
						}}
					>
						{Object.entries(roles)
							.filter(([id]) => id !== "system")
							.map(([id, title]) => (
								<option key={id} value={id}>
									{title}
								</option>
							))}
					</select>
				</label>
				<label>
					محدودهٔ دسترسی
					<select
						disabled={!canScope(role)}
						value={scope}
						onChange={(e) => setScope(e.target.value as Scope)}
					>
						{Object.entries(scopes).map(([id, title]) => (
							<option key={id} value={id}>
								{title}
							</option>
						))}
					</select>
				</label>
				<label>
					دلیل اقدام
					<input
						placeholder="دلیل را بدون اطلاعات محرمانه وارد کنید"
						maxLength={180}
						value={reason}
						onChange={(e) => setReason(e.target.value)}
					/>
				</label>
			</fieldset>
			{confirmed ? (
				<p role="status">
					با تأیید شما، نشست‌ها و کدهای ورود پیشین باطل می‌شوند. دسترسی بعدی ·{" "}
					{roles[role]}، {scopes[scope]}
				</p>
			) : (
				<p className="staff-muted">
					برای بستن نشست‌ها بدون تغییر نقش، گزینه‌های فعلی را نگه دارید.
				</p>
			)}
			{message && (
				<p className="staff-error" role="alert">
					{message}
				</p>
			)}
			<div className="staff-buttons">
				{!stale && (
					<button className="staff-primary" disabled={busy} type="submit">
						{busy ? "در حال ثبت…" : confirmed ? "تأیید نهایی" : label}
					</button>
				)}
				{confirmed && !stale && (
					<button
						type="button"
						className="staff-link"
						disabled={busy}
						onClick={() => confirm(false)}
					>
						ویرایش
					</button>
				)}
				<button
					type="button"
					className="staff-link"
					disabled={busy}
					onClick={cancel}
				>
					{stale ? "دریافت نسخهٔ جدید" : "انصراف"}
				</button>
			</div>
		</form>
	);
}

export function AccessAndAudit({
	screen,
	token,
	expire,
}: AccessProps & { screen: "access" | "audit" }) {
	const history = screen === "audit";
	const [query, search] = useState("");
	const [filter, load] = useState({ query: "", page: 1 });
	const [message, setMessage] = useState("");
	const [receipt, setReceipt] = useState("");
	const [result, setResult] = useState<StaffPage<DirectoryRow | EventRow>>();
	const [editing, edit] = useState<DirectoryRow>();
	const [loading, setLoading] = useState(true);
	useEffect(() => {
		let active = true;
		setLoading(true);
		setResult(undefined);
		setMessage("");
		staffCall<StaffPage<DirectoryRow | EventRow>>(
			history ? "audit" : "directory",
			token,
			filter,
		)
			.then((data) => {
				if (active) setResult(data);
			})
			.catch((error) => {
				if (!active) return;
				const err = failure(error);
				if (err.status === 401) expire(err.message);
				else setMessage(err.message);
			})
			.finally(() => {
				if (active) setLoading(false);
			});
		return () => {
			active = false;
		};
	}, [history, filter, token, expire]);
	function reload(id = "") {
		edit(undefined);
		setReceipt(id);
		load({ ...filter });
	}
	if (editing)
		return (
			<ChangeGrant
				member={editing}
				token={token}
				expire={expire}
				done={reload}
				cancel={() => reload()}
			/>
		);
	return (
		<section className="staff-stack">
			<form
				className="staff-search"
				onSubmit={(e) => {
					e.preventDefault();
					load({ query: query.trim(), page: 1 });
				}}
			>
				<label>
					<Icon name="search" size={18} />
					<input
						aria-label="جست‌وجو"
						maxLength={80}
						placeholder={
							history ? "مدیر، دلیل یا شناسهٔ پیگیری" : "نام مدیر یا همکار"
						}
						value={query}
						onChange={(e) => search(e.target.value)}
					/>
				</label>
				<button type="submit" className="staff-primary" disabled={loading}>
					جست‌وجو
				</button>
				<button
					type="button"
					className="staff-link"
					aria-label="تازه‌سازی"
					disabled={loading}
					onClick={() => reload()}
				>
					<Icon name="refresh" size={19} />
				</button>
			</form>
			{receipt && (
				<p className="staff-success" role="status">
					تغییر ثبت شد. شناسهٔ پیگیری <bdi>{receipt}</bdi>
				</p>
			)}
			{loading && <p role="status">در حال دریافت اطلاعات…</p>}
			{message && (
				<p role="alert" className="staff-error">
					{message}
				</p>
			)}
			{result && (
				<>
					<div className="staff-panel staff-rows">
						{result.items.length === 0 && (
							<p className="staff-muted">موردی پیدا نشد.</p>
						)}
						{result.items.map((row) =>
							"action" in row ? (
								<Entry key={row.id} row={row} />
							) : (
								<article className="staff-person" key={row.id}>
									<div>
										<strong>{row.display_name}</strong>
										<small>{row.has_session ? "نشست فعال" : "بدون نشست"}</small>
									</div>
									<div>
										{roles[row.role]}
										<small>{scopes[row.scope]}</small>
									</div>
									{row.editable ? (
										<button
											className="staff-link"
											type="button"
											onClick={() => edit(row)}
										>
											مدیریت دسترسی
										</button>
									) : (
										<span className="staff-muted">محافظت‌شده</span>
									)}
								</article>
							),
						)}
					</div>
					<div className="staff-between">
						<button
							type="button"
							className="staff-link"
							disabled={result.page === 1}
							onClick={() => load({ ...filter, page: result.page - 1 })}
						>
							صفحهٔ قبل
						</button>
						<span>صفحهٔ {numberFa(result.page)}</span>
						<button
							type="button"
							className="staff-link"
							disabled={!result.has_more}
							onClick={() => load({ ...filter, page: result.page + 1 })}
						>
							صفحهٔ بعد
						</button>
					</div>
				</>
			)}
		</section>
	);
}
