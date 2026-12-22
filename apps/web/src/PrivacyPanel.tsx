import { useEffect, useState, type FormEvent } from "react";
import { accountCall, ApiFailure, ascii, type Challenge } from "./fitness";
import { localDate } from "../../../packages/ui/member";

const choices = {
	camera: [
		"دوربین تمرین",
		"شمارش حرکت و بررسی فرم روی گوشی. این اجازه به‌تنهایی تصویری ذخیره یا ارسال نمی‌کند.",
	],
	storage: [
		"ذخیرهٔ ویدئو",
		"نگهداری کلیپ خصوصی برای بازبینی، حداکثر ۲۴ ساعت از زمان ثبت.",
	],
	upload: [
		"ارسال به سرور",
		"تحلیل کلیپ در سرور خصوصی روکان، فقط با اجازهٔ ذخیره.",
	],
	reuse: [
		"استفادهٔ مجدد",
		"بهبود مدل تشخیص حرکت با همان کلیپ روی سرور، فقط با اجازهٔ ذخیره و ارسال.",
	],
};
type Choice = keyof typeof choices;
const keys = Object.keys(choices) as Choice[];
type Snapshot = {
	revision: number;
	policy: number;
	retention_hours: number;
	recorded_at: string | null;
	choices: Record<Choice, boolean>;
};
type Receipt = { id: string; pending_files: number | null };
const uuid = /^[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}$/;
function valid(state: Snapshot) {
	if (
		state.policy !== 1 ||
		state.retention_hours !== 24 ||
		!Number.isSafeInteger(state.revision) ||
		state.revision < 0 ||
		(state.recorded_at !== null &&
			!Number.isFinite(Date.parse(state.recorded_at))) ||
		!keys.every((key) => typeof state.choices?.[key] === "boolean")
	) {
		throw new ApiFailure(0, "نسخهٔ مجوزها معتبر نیست. برنامه را به‌روز کن.");
	}
	return state;
}

export function PrivacyPanel({
	token,
	expire,
	busy,
	working,
}: {
	token: string;
	expire: (message: string) => void;
	busy: boolean;
	working: (saving: boolean) => void;
}) {
	const [state, update] = useState<Snapshot>();
	const [error, fail] = useState("");
	const [notice, say] = useState("");
	const [refresh, reload] = useState(0);
	const [deleting, review] = useState(false);
	const [challenge, setChallenge] = useState("");
	const [code, setCode] = useState("");
	useEffect(() => {
		let active = true;
		update(undefined);
		fail("");
		say(refresh ? "در حال بازخوانی مجوزها…" : "");
		accountCall<Snapshot>("me/privacy", token)
			.then(valid)
			.then((value) => {
				if (active) {
					update(value);
					say("");
				}
			})
			.catch((e) => {
				if (!active) return;
				if (e instanceof ApiFailure && e.status === 401)
					return expire(e.message);
				say("");
				fail("مجوزها دریافت نشدند. برای بازخوانی دوباره تلاش کن.");
			});
		return () => {
			active = false;
		};
	}, [token, expire, refresh]);

	async function run(task: () => Promise<void>) {
		if (busy) return;
		working(true);
		fail("");
		say("");
		try {
			await task();
		} catch (e) {
			if (e instanceof ApiFailure && e.status === 401) return expire(e.message);
			if (!deleting) update(undefined);
			fail(e instanceof ApiFailure ? e.message : "دریافت پاسخ معتبر ممکن نشد.");
		} finally {
			working(false);
		}
	}
	function change(choice: Choice, enabled: boolean) {
		if (!state) return;
		const { policy, revision } = state;
		run(async () => {
			update(
				valid(
					await accountCall<Snapshot>("me/privacy/save", token, {
						choice,
						enabled,
						policy,
						revision,
					}),
				),
			);
			say(
				!enabled && (choice === "storage" || choice === "upload")
					? "دسترسی به کلیپ‌ها قطع شد. فایل‌ها برای پاک‌سازی ثبت شدند."
					: "انتخابت در حساب ذخیره شد.",
			);
		});
	}
	function toggle() {
		review(!deleting);
		setChallenge("");
		setCode("");
		fail("");
		say("");
	}
	function ask() {
		run(async () => {
			const next = await accountCall<Challenge>(
				"me/deletion/challenge",
				token,
				{},
			);
			if (!uuid.test(next.challenge_id)) throw Error();
			setChallenge(next.challenge_id);
			setCode("");
		});
	}
	function remove(e: FormEvent) {
		e.preventDefault();
		if (!challenge || !/^[0-9]{6}$/.test(ascii(code)))
			return fail("کد شش‌رقمی حذف را وارد کن.");
		run(async () => {
			const result = await accountCall<Receipt>("me/deletion/confirm", token, {
				challenge_id: challenge,
				code: ascii(code),
				confirm: true,
			});
			const status =
				result.pending_files === 0
					? "پاک‌سازی فایل‌ها کامل شد."
					: "پاک‌سازی فایل‌ها در صف است.";
			expire(
				uuid.test(result.id)
					? `حساب حذف شد. ${status} کد پیگیری ${result.id}`
					: "حساب بسته شد. برای پیگیری پاک‌سازی با پشتیبانی تماس بگیر.",
			);
		});
	}

	return (
		<section className="pref-group media-consent" aria-busy={busy}>
			{deleting ? (
				<form onSubmit={remove}>
					<fieldset className="pref-group" disabled={busy}>
						<h3>حذف دائمی حساب</h3>
						<p className="fit-help">
							همهٔ نشست‌ها بسته می‌شوند. شماره، مشخصات ورزشی، عکس و کلیپ‌ها حذف
							می‌شوند. سابقهٔ تصمیم‌های مدیریتی و رسید حذف برای پیگیری می‌ماند. نسخهٔ
							پشتیبان پیش از حذف قابل بازیابی نیست.
						</p>
						{challenge && (
							<>
								<div className="pref-code">
									<span className="fit-help">شناسهٔ پیامک آزمایشی</span>
									<bdi dir="ltr">{challenge}</bdi>
								</div>
								<label className="fit-input">
									کد شش‌رقمی حذف
									<input
										dir="ltr"
										type="password"
										autoComplete="one-time-code"
										inputMode="numeric"
										maxLength={6}
										value={code}
										onChange={(e) => setCode(e.target.value)}
									/>
								</label>
								<button type="submit" className="primary erase-confirm">
									تأیید حذف دائمی
								</button>
							</>
						)}
						<div className="pref-line">
							<button type="button" onClick={ask}>
								{challenge ? "ارسال دوبارهٔ کد حذف" : "دریافت کد حذف"}
							</button>
							<button type="button" onClick={toggle}>
								انصراف از حذف
							</button>
						</div>
					</fieldset>
				</form>
			) : (
				<>
					<div>
						<h3>آموزش بدون دوربین</h3>
						<p className="fit-help">
							این مجوزها اختیاری‌اند و هر تغییر جداگانه ذخیره می‌شود. در این نسخه
							ضبط و ارسال ویدئو فعال نیست. عکس پروفایل جداست.
						</p>
					</div>
					{state && (
						<fieldset
							className="pref-group"
							disabled={busy}
							aria-label="مجوزهای تصویر"
						>
							{keys.map((key) => (
								<label className="pref-switch" key={key}>
									<span>
										{choices[key][0]}
										<small className="fit-help">{choices[key][1]}</small>
									</span>
									<input
										type="checkbox"
										aria-label={choices[key][0]}
										checked={state.choices[key]}
										onChange={(event) => change(key, event.target.checked)}
									/>
								</label>
							))}
							<p className="fit-help">
								با لغو ذخیره یا ارسال، دسترسی به کلیپ‌های سرور فوراً قطع می‌شود و
								پاک‌سازی شروع می‌شود. لغو استفادهٔ مجدد، پردازش بعدی برای آموزش مدل
								را می‌بندد.
							</p>
							{state.recorded_at && (
								<small className="fit-help">
									آخرین تغییر · {localDate.format(new Date(state.recorded_at))}
								</small>
							)}
						</fieldset>
					)}
					<div className="pref-line">
						<button
							type="button"
							disabled={busy}
							onClick={() => reload((v) => v + 1)}
						>
							بازخوانی مجوزها
						</button>
						<button
							type="button"
							className="erase-start"
							disabled={busy}
							onClick={toggle}
						>
							حذف حساب
						</button>
					</div>
				</>
			)}
			{error && (
				<p className="fit-error" role="alert">
					{error}
				</p>
			)}
			{notice && (
				<p className="fit-ok" role="status">
					{notice}
				</p>
			)}
		</section>
	);
}
