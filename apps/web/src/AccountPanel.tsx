import { useCallback, useEffect, useState, type FormEvent } from "react";
import options from "../../mobile/assets/fitness.fa.json";
import { digits, numberFa } from "../../../packages/ui/format";
import { Icon } from "../../../packages/ui/Icon";
import {
	ApiFailure,
	accountCall,
	ascii,
	cropPhoto,
	metricErrors,
	readSnapshot,
	type Challenge,
	type Credentials,
	type Issues,
	type Metrics,
	type Purpose,
	type Snapshot,
} from "./fitness";
import { MemberSettings } from "./MemberSettings";
import "./fitness.css";

const purposes = { login: "ورود", register: "ثبت‌نام", recovery: "بازیابی" };
const labels = {
	age: ["سن", "سال"],
	height_cm: ["قد", "سانتی‌متر"],
	weight_kg: ["وزن", "کیلوگرم"],
	experience_months: ["سابقهٔ تمرین", "ماه"],
};
const groups = {
	goal: "هدف تمرین",
	level: "سطح تمرین",
	days: "روزهای تمرین",
	location: "محل تمرین",
	equipment: "تجهیزات در دسترس",
};
const describe = (e: unknown) =>
	e instanceof ApiFailure
		? e
		: new ApiFailure(0, "پاسخ کامل نبود. دوباره تلاش کن.");

function SignIn({
	enter,
	notice,
}: {
	enter: (next: Credentials) => void;
	notice: string;
}) {
	const [purpose, choose] = useState<Purpose>("login");
	const [phone, setPhone] = useState("");
	const [code, setCode] = useState("");
	const [receipt, setReceipt] = useState<Challenge>();
	const [busy, setBusy] = useState(false);
	const [message, setMessage] = useState(notice);
	const [wait, setWait] = useState(0);
	useEffect(() => {
		if (!wait) return;
		const id = setTimeout(() => setWait((n) => Math.max(n - 1, 0)), 1000);
		return () => clearTimeout(id);
	}, [wait]);
	function reset() {
		setReceipt(undefined);
		setCode("");
		setMessage("");
	}
	async function submit(event?: FormEvent) {
		event?.preventDefault();
		if (busy) return;
		const number = ascii(phone);
		if (!/^(?:0|\+98|0098)9\d{9}$/.test(number))
			return setMessage("شمارهٔ همراه را کامل وارد کن.");
		const verifying = !!receipt && !!event;
		if (verifying && !/^\d{6}$/.test(ascii(code)))
			return setMessage("کد شش‌رقمی را وارد کن.");
		setBusy(true);
		setMessage("");
		try {
			if (verifying) {
				const result = await accountCall<{
					access_token: string;
					account: { display_name: string };
				}>("auth/verify", undefined, {
					phone: number,
					challenge_id: receipt.challenge_id,
					code: ascii(code),
					client: "web",
				});
				if (
					!/^[\w-]{43}$/.test(result.access_token) ||
					typeof result.account?.display_name !== "string"
				) {
					throw new Error();
				}
				enter({
					token: result.access_token,
					name: result.account.display_name,
				});
			} else {
				const result = await accountCall<Challenge>(
					"auth/challenges",
					undefined,
					{ phone: number, purpose },
				);
				if (!/^[\da-f-]{36}$/.test(result.challenge_id)) throw new Error();
				setReceipt(result);
				setWait(result.resend_after);
				setCode("");
			}
		} catch (e) {
			const problem = describe(e);
			if (problem.wait > 0) setWait(problem.wait);
			setMessage(problem.message);
		} finally {
			setBusy(false);
		}
	}
	return (
		<form className="fit-card fit-login" onSubmit={submit}>
			<span className="fit-eyebrow">
				<Icon name="shield" size={19} />
				حساب ورزشکار
			</span>
			<h2>{receipt ? "تأیید شمارهٔ همراه" : "تمرین‌هایت را همراهت داشته باش"}</h2>
			<p className="fit-help">
				{receipt ? (
					<>
						کد یک‌بارمصرف برای <bdi dir="ltr">{phone}</bdi> تا دو دقیقه معتبر
						است.
					</>
				) : (
					"با یک شماره در گوشی و وب، پروفایل ورزشی‌ات را به‌روز کن."
				)}
			</p>
			{!receipt && (
				<fieldset className="fit-tabs" aria-label="نوع ورود" disabled={busy}>
					{(Object.keys(purposes) as Purpose[]).map((key) => (
						<button
							type="button"
							key={key}
							aria-pressed={key === purpose}
							onClick={() => {
								choose(key);
								setMessage("");
							}}
						>
							{purposes[key]}
						</button>
					))}
				</fieldset>
			)}
			{purpose === "recovery" && (
				<p className="fit-help">پس از بازیابی، از دستگاه‌های دیگر خارج می‌شوی.</p>
			)}
			<label className="fit-input">
				{receipt ? "کد شش‌رقمی" : "شمارهٔ همراه"}
				<input
					key={receipt ? "code" : "phone"}
					type="text"
					dir="ltr"
					inputMode={receipt ? "numeric" : "tel"}
					autoComplete={receipt ? "one-time-code" : "tel"}
					disabled={busy}
					value={receipt ? code : phone}
					maxLength={receipt ? 6 : 14}
					placeholder={receipt ? "– – – – – –" : "۰۹۰۰۰۰۰۰۰۰۱"}
					onChange={(e) => {
						(receipt ? setCode : setPhone)(digits(e.target.value));
						setMessage("");
					}}
				/>
			</label>
			{message && (
				<p
					className={
						message.startsWith("حساب حذف شد")
							? "receipt-confirmed"
							: "fit-error"
					}
					role="alert"
				>
					{message}
				</p>
			)}
			<button
				className="primary"
				type="submit"
				disabled={busy || (!receipt && wait > 0)}
			>
				{busy
					? "لطفاً صبر کن…"
					: receipt
						? "تأیید و ادامه"
						: wait
							? `تلاش دوباره در ${numberFa(wait)} ثانیه`
							: "دریافت کد"}
				<Icon name="arrowLeft" size={19} />
			</button>
			{receipt && (
				<div className="fit-actions">
					<button
						type="button"
						className="text-link"
						disabled={busy}
						onClick={reset}
					>
						تغییر شماره
					</button>
					<button
						type="button"
						disabled={busy || wait > 0}
						onClick={() => submit()}
					>
						{wait ? `ارسال مجدد تا ${numberFa(wait)} ثانیه` : "ارسال مجدد کد"}
					</button>
				</div>
			)}
			<div className="fit-simulator">
				{receipt ? (
					<>
						شناسهٔ صندوق محلی برای دریافت کد{" "}
						<bdi dir="ltr">{receipt.challenge_id}</bdi>
					</>
				) : (
					"محیط آزمایشی است. برای اولین بار «ثبت‌نام» را با شمارهٔ نمونهٔ ۰۹۰۰۰۰۰۰۰۰۱ امتحان کن. کد در صندوق محلی است."
				)}
			</div>
		</form>
	);
}

function Editor({
	credentials,
	snapshot,
	save,
	reload,
	busy,
	working,
	setWorking,
	onEdit,
	expire,
}: {
	credentials: Credentials;
	snapshot: Snapshot;
	save: (v: Snapshot) => void;
	reload: () => void;
	busy: boolean;
	working: boolean;
	setWorking: (value: boolean) => void;
	onEdit: () => void;
	expire: () => void;
}) {
	const profile = snapshot.profile;
	const [metrics, setMetrics] = useState<Metrics>({
		age: digits(String(profile?.age ?? "")),
		height_cm: digits(String(profile?.height_cm ?? "")),
		weight_kg: digits(profile?.weight_kg?.replace(".", "٫") ?? ""),
		experience_months: digits(String(profile?.experience_months ?? "")),
	});
	const [choices, setChoices] = useState({
		goal: profile?.goal ?? "",
		level: profile?.level ?? "",
		location: profile?.location ?? "",
		equipment: profile?.equipment ?? [],
		days: profile?.days ?? [],
	});
	const [photo, setPhoto] = useState<string | null>("keep");
	const [picture, preview] = useState(
		snapshot.photo_png ? `data:image/png;base64,${snapshot.photo_png}` : "",
	);
	const [issues, flag] = useState<Issues>({});
	const [conflict, setConflict] = useState(false);
	const locked = working || busy;
	function clear(field: string) {
		onEdit();
		flag((old) => ({ ...old, [field]: "", form: "" }));
	}
	async function choosePhoto(file?: File) {
		if (!file) return;
		setWorking(true);
		clear("photo");
		try {
			const change = await cropPhoto(file);
			preview(change.preview);
			setPhoto(change.pixels);
		} catch {
			flag((old) => ({
				...old,
				photo: "عکس سالم با حجم حداکثر ۶ مگابایت انتخاب کن.",
			}));
		} finally {
			setWorking(false);
		}
	}
	async function commit(event: FormEvent) {
		event.preventDefault();
		if (locked || conflict) return;
		const errors = metricErrors(metrics);
		for (const field of ["goal", "level", "location", "days"] as const) {
			if (!choices[field].length) errors[field] = "یک گزینه انتخاب کن.";
		}
		flag(errors);
		if (Object.keys(errors).length) {
			document.getElementById(`fit-${Object.keys(errors)[0]}`)?.focus();
			return;
		}
		setWorking(true);
		try {
			const latest = await readSnapshot(credentials.token, {
				revision: snapshot.revision,
				photo,
				profile: {
					...choices,
					age: Number(ascii(metrics.age)),
					height_cm: Number(ascii(metrics.height_cm)),
					weight_kg: ascii(metrics.weight_kg),
					experience_months: Number(ascii(metrics.experience_months)),
				},
			});
			save(latest);
		} catch (e) {
			const failure = describe(e);
			if (failure.status === 401) return expire();
			setConflict(failure.status === 409);
			flag({ ...failure.fields, form: failure.message });
		} finally {
			setWorking(false);
		}
	}

	return (
		<form className="fit-card fit-edit" onSubmit={commit}>
			<fieldset disabled={locked}>
				<div className="fit-avatar">
					{picture ? (
						<img alt="عکس پروفایل" src={picture} />
					) : (
						<span>
							<Icon name="user" size={36} />
						</span>
					)}
					<div>
						<h2>مشخصات ورزشی</h2>
						<div className="fit-actions">
							<label className="fit-file">
								<input
									type="file"
									aria-label="انتخاب عکس"
									accept="image/jpeg,image/png,image/webp"
									onChange={(e) => {
										void choosePhoto(e.target.files?.[0]);
										e.target.value = "";
									}}
								/>
								{picture ? "تغییر عکس" : "انتخاب عکس"}
							</label>
							{picture && (
								<button
									type="button"
									onClick={() => {
										setPhoto(null);
										preview("");
										clear("photo");
									}}
								>
									حذف عکس
								</button>
							)}
						</div>
					</div>
				</div>
				{issues.photo && (
					<p role="alert" className="fit-error">
						{issues.photo}
					</p>
				)}
				<div className="fit-metrics">
					{(Object.keys(labels) as (keyof Metrics)[]).map((field) => (
						<label key={field} className="fit-input">
							{labels[field][0]}
							<span>
								<input
									id={`fit-${field}`}
									type="text"
									inputMode={field === "weight_kg" ? "decimal" : "numeric"}
									value={metrics[field]}
									aria-invalid={!!issues[field]}
									aria-label={labels[field][0]}
									dir="ltr"
									maxLength={6}
									onChange={(e) => {
										setMetrics({ ...metrics, [field]: digits(e.target.value) });
										clear(field);
									}}
								/>
								<small>{labels[field][1]}</small>
							</span>
							{issues[field] && (
								<small className="fit-error" role="alert">
									{issues[field]}
								</small>
							)}
						</label>
					))}
				</div>
				{(Object.keys(groups) as (keyof typeof groups)[]).map((name) => {
					const selected = choices[name];
					return (
						<fieldset
							key={name}
							className="fit-pick"
							id={`fit-${name}`}
							tabIndex={-1}
						>
							<legend>{groups[name]}</legend>
							<div>
								{Object.entries(options[name]).map(([value, label]) => {
									const active = Array.isArray(selected)
										? selected.includes(value)
										: selected === value;
									return (
										<button
											key={value}
											type="button"
											aria-pressed={active}
											onClick={() => {
												const next = Array.isArray(selected)
													? active
														? selected.filter((item) => item !== value)
														: [...selected, value]
													: value;
												setChoices({ ...choices, [name]: next });
												clear(name);
											}}
										>
											{label}
										</button>
									);
								})}
							</div>
							{name === "equipment" && (
								<small className="fit-help">
									برای تمرین بدون وسیله هیچ گزینه‌ای را انتخاب نکن.
								</small>
							)}
							{issues[name] && (
								<p className="fit-error" role="alert">
									{issues[name]}
								</p>
							)}
						</fieldset>
					);
				})}
				{issues.form && (
					<p className="fit-error" role="alert">
						{issues.form}
					</p>
				)}
				{conflict ? (
					<button className="primary" onClick={reload} type="button">
						کنار گذاشتن تغییرات و دریافت نسخهٔ جدید
					</button>
				) : (
					<button className="primary" type="submit">
						<Icon name="check" size={19} />
						{working ? "در حال پردازش…" : "ذخیرهٔ پروفایل"}
					</button>
				)}
			</fieldset>
		</form>
	);
}

export function AccountPanel({
	credentials,
	enter,
	leave,
}: {
	credentials: Credentials | null;
	enter: (v: Credentials) => void;
	leave: () => void;
}) {
	const [snapshot, setSnapshot] = useState<Snapshot>();
	const [notice, setNotice] = useState("");
	const [busy, setBusy] = useState(false);
	const [version, refresh] = useState(0);
	const [working, setWorking] = useState(false);
	const [saved, setSaved] = useState(false);
	const [loadedVersion, setLoadedVersion] = useState(0);
	const [settings, setSettings] = useState(false);
	const token = credentials?.token;
	const close = useCallback(
		(message: string) => {
			setSettings(false);
			setSnapshot(undefined);
			setSaved(false);
			leave();
			setNotice(message);
		},
		[leave],
	);
	const sessionEnded = "نشستت پایان یافت. دوباره وارد شو.";
	useEffect(() => {
		if (!token) return;
		let active = true;
		setBusy(true);
		setNotice("");
		setSaved(false);
		readSnapshot(token)
			.then((value) => {
				if (active) {
					setSnapshot(value);
					setLoadedVersion(version);
				}
			})
			.catch((e) => {
				if (!active) return;
				if (describe(e).status === 401) close(sessionEnded);
				else setNotice(describe(e).message);
			})
			.finally(() => {
				if (active) setBusy(false);
			});
		return () => {
			active = false;
		};
	}, [token, version, close]);
	async function logout() {
		if (!credentials || busy || working) return;
		setBusy(true);
		try {
			await accountCall("auth/logout", credentials.token, {});
			close("از حساب خارج شدی.");
		} catch (e) {
			if (describe(e).status === 401) close(sessionEnded);
			else setNotice("خروج در سرور تأیید نشد. دوباره تلاش کن.");
		} finally {
			setBusy(false);
		}
	}
	if (!credentials) return <SignIn enter={enter} notice={notice} />;
	return (
		<div className="fit-space">
			<div className="fit-card fit-sync">
				<span className="fit-eyebrow">
					<Icon name="shield" size={18} />
					حساب ورزشکار
				</span>
				<h2>{credentials.name}</h2>
				<p className="fit-help">
					اطلاعات با همین حساب در وب و گوشی قابل مشاهده است.
				</p>
				<button
					type="button"
					disabled={busy || working}
					hidden={settings}
					onClick={() => refresh(version + 1)}
				>
					<Icon name="refresh" size={17} />
					{busy ? "در حال دریافت…" : "دریافت از سرور"}
				</button>
				<button
					type="button"
					aria-expanded={settings}
					disabled={busy || working}
					onClick={() => setSettings(!settings)}
				>
					<Icon name="shield" size={17} />
					{settings ? "بازگشت به مشخصات ورزشی" : "تنظیمات و گزارش تخلف"}
				</button>
				<button type="button" disabled={busy || working} onClick={logout}>
					خروج از حساب
				</button>
			</div>
			<div>
				{notice && (
					<p role="alert" className="fit-error">
						{notice}
					</p>
				)}
				{settings && (
					<MemberSettings
						token={credentials.token}
						expire={close}
						working={setWorking}
						onName={(name) => enter({ ...credentials, name })}
					/>
				)}
				<div hidden={settings}>
					{saved && (
						<p role="status" className="fit-ok">
							<Icon name="check" size={18} />
							پروفایل ذخیره شد.
						</p>
					)}
					{snapshot && (
						<Editor
							key={`${snapshot.revision}:${loadedVersion}`}
							credentials={credentials}
							snapshot={snapshot}
							busy={busy}
							working={working}
							setWorking={setWorking}
							onEdit={() => setSaved(false)}
							reload={() => refresh(version + 1)}
							save={(next) => {
								setSnapshot(next);
								setSaved(true);
								setNotice("");
							}}
							expire={() => close(sessionEnded)}
						/>
					)}
				</div>
			</div>
		</div>
	);
}
