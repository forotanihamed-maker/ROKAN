import {
	type ComponentType,
	type FormEvent,
	useCallback,
	useEffect,
	useState,
} from "react";
import { Brand, Icon, type IconName } from "../../../packages/ui/Icon";
import { Service, SkipLink } from "../../../packages/ui/Feedback";
import {
	dateFa,
	digits,
	numberFa,
	normalize,
} from "../../../packages/ui/format";
import { fontLicense } from "../../../packages/ui/assets";
import type { Lesson } from "../../../packages/ui/lessons";
import { usePages } from "../../../packages/ui/usePages";
import {
	asDigits,
	capabilities,
	failure,
	roles,
	scopes,
	staffCall,
	type Login,
	type Identity,
} from "./staffApi";
import { AccessAndAudit } from "./StaffAccess";
import { MemberDesk } from "./MemberDesk";
import "./staff.css";

type Library = {
	List: ComponentType<{ items: Lesson[]; view: (id: string) => void }>;
	Detail: ComponentType<{ lesson: Lesson }>;
};

const navigation: Record<
	string,
	{ title: string; icon: IconName; permission?: string }
> = {
	overview: { title: "پیشخوان", icon: "grid" },
	users: { title: "کاربران", icon: "user", permission: "user.read" },
	reports: { title: "گزارش تخلف", icon: "alert", permission: "report.resolve" },
	access: { title: "دسترسی‌ها", icon: "shield", permission: "staff.manage" },
	audit: { title: "سابقهٔ اقدامات", icon: "activity", permission: "audit.read" },
	library: { title: "درس‌ها", icon: "book", permission: "lesson.read" },
	service: { title: "اتصال", icon: "server" },
};

function SignIn({
	enter,
	notice,
}: {
	enter: (v: Login) => void;
	notice: string;
}) {
	const [phone, setPhone] = useState("");
	const [password, setPassword] = useState("");
	const [code, setCode] = useState("");
	const [receipt, setReceipt] = useState("");
	const [busy, setBusy] = useState(false);
	const [message, setMessage] = useState(notice);
	const [until, setUntil] = useState(0);
	const [now, tick] = useState(Date.now);
	const remaining = Math.max(0, Math.ceil((until - now) / 1000));
	useEffect(() => {
		if (remaining === 0) return;
		const id = setTimeout(() => tick(Date.now()), 1000);
		return () => clearTimeout(id);
	}, [remaining]);
	function reset() {
		setMessage("");
		setCode("");
		setReceipt("");
		setPassword("");
	}
	async function submit(event: FormEvent) {
		event.preventDefault();
		if (busy) return;
		const number = asDigits(phone);
		if (!/^(?:0|\+98|0098)9\d{9}$/.test(number))
			return setMessage("شمارهٔ همراه مدیر را کامل وارد کنید.");
		if (receipt && !/^\d{6}$/.test(asDigits(code)))
			return setMessage("کد شش‌رقمی را کامل وارد کنید.");
		if (!receipt && !password)
			return setMessage("گذرواژهٔ مدیریت را وارد کنید.");
		setBusy(true);
		setMessage("");
		try {
			if (receipt) {
				const result = await staffCall<Login>("verify", undefined, {
					phone: number,
					challenge_id: receipt,
					code: asDigits(code),
				});
				enter(result);
			} else {
				const result = await staffCall<{
					challenge_id: string;
					resend_after: number;
				}>("challenges", undefined, { phone: number, password });
				setReceipt(result.challenge_id);
				tick(Date.now());
				setUntil(Date.now() + result.resend_after * 1000);
			}
		} catch (e) {
			setMessage(failure(e).message);
			setCode("");
		} finally {
			setPassword("");
			setBusy(false);
		}
	}
	return (
		<main className="staff-login">
			<div className="staff-panel">
				<div className="staff-between">
					<Brand />
					<span className="staff-muted">پنل مدیریت</span>
				</div>
				<div
					className="staff-steps"
					role="progressbar"
					aria-valuemin={0}
					aria-valuemax={2}
					aria-valuenow={receipt ? 2 : 1}
					aria-label={receipt ? "مرحلهٔ دوم از دو" : "مرحلهٔ اول از دو"}
				>
					<span className="is-done" />
					<span className={receipt ? "is-done" : ""} />
				</div>
				<h1>{receipt ? "تأیید ورود" : "ورود مدیران"}</h1>
				<p className="staff-muted">
					{receipt
						? "کد یک‌بارمصرف صندوق محلی را وارد کنید. کد دو دقیقه اعتبار دارد."
						: "با شماره و گذرواژهٔ حساب مدیریت وارد شوید."}
				</p>
				<form className="staff-stack" onSubmit={submit}>
					{receipt ? (
						<>
							<label>
								کد شش‌رقمی
								<input
									key="code"
									dir="ltr"
									inputMode="numeric"
									autoComplete="one-time-code"
									maxLength={6}
									disabled={busy}
									value={code}
									onChange={(e) => setCode(digits(e.target.value))}
								/>
							</label>
							<div className="staff-receipt">
								شناسهٔ صندوق محلی<bdi dir="ltr">{receipt}</bdi>
							</div>
						</>
					) : (
						<>
							<label>
								شمارهٔ همراه
								<input
									key="phone"
									dir="ltr"
									autoComplete="username"
									inputMode="tel"
									maxLength={14}
									disabled={busy}
									value={phone}
									onChange={(e) => setPhone(digits(e.target.value))}
								/>
							</label>
							<label>
								گذرواژه
								<input
									dir="ltr"
									type="password"
									autoComplete="current-password"
									maxLength={128}
									disabled={busy}
									value={password}
									onChange={(e) => setPassword(e.target.value)}
								/>
							</label>
						</>
					)}
					{message && (
						<p className="staff-error" role="alert">
							{message}
						</p>
					)}
					<button
						className="staff-primary"
						type="submit"
						disabled={busy || (!receipt && remaining > 0)}
					>
						{busy
							? "در حال بررسی…"
							: receipt
								? "تأیید و ورود"
								: remaining
									? `تلاش دوباره تا ${numberFa(remaining)} ثانیه`
									: "دریافت کد تأیید"}
						<Icon name="arrowLeft" size={18} />
					</button>
					{receipt && (
						<button
							className="staff-link"
							type="button"
							disabled={busy}
							onClick={reset}
						>
							بازگشت و درخواست کد جدید
						</button>
					)}
				</form>
				<small className="staff-muted">
					<Icon name="shield" size={16} /> ورود دومرحله‌ای · محیط آزمایشی محلی
				</small>
			</div>
		</main>
	);
}

function Lessons({
	List,
	Detail,
	token,
	expire,
	selected,
	go,
}: Library & {
	token: string;
	expire: (s: string) => void;
	selected?: string;
	go: (v: string) => void;
}) {
	const [items, setItems] = useState<Lesson[]>();
	const [query, search] = useState("");
	const [message, setMessage] = useState("");
	useEffect(() => {
		let active = true;
		const data = selected
			? staffCall<Lesson>(`lessons/${selected}`, token).then((row) => [row])
			: staffCall<Lesson[]>("lessons", token);
		data
			.then((list) => {
				if (active) setItems(list);
			})
			.catch((e) => {
				if (!active) return;
				if (failure(e).status === 401) expire(failure(e).message);
				else setMessage(failure(e).message);
			});
		return () => {
			active = false;
		};
	}, [selected, token, expire]);
	const filtered = items?.filter((row) =>
		normalize(`${row.title} ${row.movement.title}`).includes(normalize(query)),
	);
	return (
		<>
			{selected && (
				<button
					type="button"
					className="staff-link"
					onClick={() => go("library")}
				>
					بازگشت به درس‌ها
				</button>
			)}
			{message ? (
				<p role="alert" className="staff-error">
					{message}
				</p>
			) : !items ? (
				<p role="status">در حال دریافت درس‌ها…</p>
			) : selected ? (
				<Detail lesson={items[0]} />
			) : (
				<section className="admin-library">
					<div className="admin-head">
						<h2>درس‌های نمونه</h2>
						<label className="admin-search">
							<Icon name="search" size={18} />
							<input
								aria-label="جست‌وجوی درس"
								placeholder="نام درس یا حرکت"
								value={query}
								onChange={(e) => search(e.target.value)}
							/>
						</label>
					</div>
					{filtered?.length ? (
						<List items={filtered} view={(id) => go(`library/${id}`)} />
					) : (
						<p className="staff-muted">درسی با این مشخصات وجود ندارد.</p>
					)}
				</section>
			)}
		</>
	);
}

export function StaffPanel(library: Library) {
	const { path, go } = usePages("overview");
	const [login, setLogin] = useState<Login>();
	const [notice, setNotice] = useState("");
	const [exiting, setExiting] = useState(false);
	const close = useCallback((message: string) => {
		setLogin(undefined);
		setNotice(message);
	}, []);
	const token = login?.access_token;
	const expires = login?.expires_at;
	useEffect(() => {
		if (!expires || !token) return;
		const end = () => close("نشست مدیریت پایان یافت. دوباره وارد شوید.");
		const id = setTimeout(end, Math.max(0, Date.parse(expires) - Date.now()));
		let active = true;
		function recheck() {
			if (document.hidden) return;
			staffCall<Identity>("me", token).catch((e) => {
				if (active && failure(e).status === 401) end();
			});
		}
		document.addEventListener("visibilitychange", recheck);
		const interval = setInterval(recheck, 60000);
		return () => {
			active = false;
			clearTimeout(id);
			clearInterval(interval);
			document.removeEventListener("visibilitychange", recheck);
		};
	}, [token, expires, close]);
	async function logout() {
		if (!token || exiting) return;
		setExiting(true);
		try {
			await staffCall("logout", token, {});
			close("از پنل خارج شدید.");
		} catch (e) {
			close(
				failure(e).status === 401
					? "نشست پایان یافت."
					: "اطلاعات از این صفحه پاک شد. خروج در سرور تأیید نشد.",
			);
		} finally {
			setExiting(false);
		}
	}
	if (!login || !token)
		return (
			<SignIn
				notice={notice}
				enter={(value) => {
					setLogin(value);
					setNotice("");
				}}
			/>
		);
	const { member, permissions } = login;
	const tabs = Object.entries(navigation).filter(
		([, v]) => !v.permission || permissions.includes(v.permission),
	);
	const [route, detail] = path.replace(/^\/?admin\/?/, "").split("/");
	const page = tabs.some(([id]) => id === route) ? route : "overview";
	const selected =
		detail && /^[a-f0-9-]{36}$/.test(detail) ? detail : undefined;
	return (
		<div className="admin-app staff-app">
			<SkipLink />
			<aside>
				<div className="admin-brand">
					<Brand />
					<span>پنل مدیریت</span>
				</div>
				<nav aria-label="منوی مدیریت">
					{tabs.map(([id, item]) => (
						<button
							type="button"
							key={id}
							onClick={() => go(id)}
							aria-current={page === id ? "page" : undefined}
						>
							<Icon name={item.icon} size={19} />
							{item.title}
						</button>
					))}
				</nav>
				<div className="admin-foot">
					<p>
						<Icon name="shield" size={17} />
						ورود دومرحله‌ای
					</p>
					<a href={fontLicense}>مجوز قلم</a>
				</div>
			</aside>
			<main className="admin" tabIndex={-1} id="content">
				<header className="admin-top">
					<div>
						<h1>{navigation[page].title}</h1>
						<span className="admin-badge">{roles[member.role]}</span>
					</div>
					<div>
						<span className="admin-date">{dateFa()}</span>
						<button
							type="button"
							className="staff-link"
							disabled={exiting}
							onClick={logout}
						>
							خروج از پنل
						</button>
					</div>
				</header>
				{page === "overview" && (
					<>
						{route && route !== "overview" && (
							<p className="staff-error" role="alert">
								این بخش برای نقش شما در دسترس نیست.
							</p>
						)}
						<section className="staff-panel staff-welcome">
							<div>
								<span className="staff-muted">حساب مدیریت</span>
								<h2>{member.display_name}</h2>
								<p>
									{roles[member.role]} · {scopes[member.scope]}
								</p>
							</div>
							<div className="staff-expiry">
								<Icon name="clock" size={19} /> پایان نشست ساعت{" "}
								{new Intl.DateTimeFormat("fa-IR", {
									hour: "2-digit",
									minute: "2-digit",
									timeZone: "Asia/Tehran",
								}).format(new Date(login.expires_at))}
							</div>
						</section>
						<div className="staff-shortcuts">
							{tabs.slice(1).map(([id, item]) => (
								<button type="button" key={id} onClick={() => go(id)}>
									<Icon name={item.icon} />
									{item.title}
									<Icon name="chevronLeft" size={16} />
								</button>
							))}
						</div>
						<section className="staff-panel">
							<h2>مجوزهای نقش شما</h2>
							<ul className="staff-tags">
								{permissions.map((p) => (
									<li key={p}>{capabilities[p] ?? "مجوز اختصاصی"}</li>
								))}
							</ul>
							<p className="staff-muted">
								در این نسخه، بخش‌های قابل استفاده در منوی پنل نمایش داده می‌شوند.
							</p>
						</section>
					</>
				)}
				{(page === "users" || page === "reports") && (
					<MemberDesk
						key={page}
						reports={page === "reports"}
						token={token}
						canSuspend={permissions.includes("user.suspend")}
						expire={close}
					/>
				)}
				{(page === "access" || page === "audit") && (
					<AccessAndAudit
						key={page}
						screen={page}
						token={token}
						expire={close}
					/>
				)}
				{page === "library" && (
					<Lessons
						key={selected ?? "list"}
						{...library}
						selected={selected}
						go={go}
						token={token}
						expire={close}
					/>
				)}
				{page === "service" && <Service area="admin" />}
			</main>
		</div>
	);
}
