import { useEffect, useRef, useState } from "react";

import {
  generateProject,
  getProject,
  listProjects,
  projectZipUrl,
  type Project,
  type ProjectSummary,
} from "../api/builder";
import { composePreview } from "./compose-preview";

const STYLES = [
  "مینیمال و تمیز",
  "شیشه‌ای (گلس‌مورفیسم)",
  "نئون روی زمینه تیره",
  "رنگارنگ و پرانرژی",
  "کلاسیک و رسمی",
];

const EXAMPLES = [
  "یک لندینگ برای کافه‌ای دنج در تهران، با منو، ساعت کاری و فرم رزرو",
  "وب‌سایت رزومه شخصی برای یک توسعه‌دهنده فرانت‌اند، همراه با نمونه‌کارها",
  "فروشگاه کوچک گیاهان آپارتمانی با دسته‌بندی محصول و سبد خرید ساده",
];

const PROGRESS_MESSAGES = [
  "در حال بررسی درخواست شما…",
  "در حال طراحی ساختار صفحه…",
  "در حال نوشتن استایل‌ها…",
  "در حال افزودن تعامل‌ها…",
  "در حال نهایی‌سازی خروجی…",
];

type Tab = "preview" | "index.html" | "style.css" | "script.js";

const formatDate = (iso: string): string => {
  try {
    return new Date(iso).toLocaleDateString("fa-IR");
  } catch {
    return iso.slice(0, 10);
  }
};

const progressMessage = (index: number): string =>
  PROGRESS_MESSAGES[index] ?? PROGRESS_MESSAGES[0] ?? "";

const Spinner = () => (
  <span className="inline-block h-5 w-5 animate-spin rounded-full border-2 border-white/30 border-t-white" />
);

export const BuilderPage = () => {
  const [prompt, setPrompt] = useState("");
  const [style, setStyle] = useState<string>(STYLES[0] ?? "");
  const [project, setProject] = useState<Project | null>(null);
  const [tab, setTab] = useState<Tab>("preview");
  const [generating, setGenerating] = useState(false);
  const [progressIndex, setProgressIndex] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [history, setHistory] = useState<ProjectSummary[]>([]);
  const previewRef = useRef<HTMLIFrameElement | null>(null);

  const refreshHistory = () => {
    listProjects().then(setHistory).catch(() => setHistory([]));
  };

  useEffect(refreshHistory, []);

  useEffect(() => {
    if (!generating) {
      return undefined;
    }
    setProgressIndex(0);
    const timer = setInterval(
      () => setProgressIndex((index) => (index + 1) % PROGRESS_MESSAGES.length),
      2500,
    );
    return () => clearInterval(timer);
  }, [generating]);

  const generate = async () => {
    if (generating || prompt.trim().length < 10) {
      return;
    }
    setGenerating(true);
    setError(null);
    setTab("preview");
    try {
      const built = await generateProject(prompt.trim(), style);
      setProject(built);
      refreshHistory();
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : "خطای ناشناخته");
    } finally {
      setGenerating(false);
    }
  };

  const open = async (id: string) => {
    setError(null);
    setTab("preview");
    try {
      setProject(await getProject(id));
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : "خطای ناشناخته");
    }
  };

  const codeFile = (name: string): string =>
    project?.files.find((file) => file.path === name)?.content ?? "";

  return (
    <div dir="rtl" lang="fa" className="builder-page min-h-full bg-slate-950 text-slate-100">
      <div className="pointer-events-none fixed inset-0 overflow-hidden" aria-hidden="true">
        <div className="builder-blob -top-32 right-[-10%] h-96 w-96 rounded-full bg-fuchsia-500/30" />
        <div className="builder-blob builder-blob-slow top-1/3 left-[-10%] h-[28rem] w-[28rem] rounded-full bg-cyan-400/25" />
        <div className="builder-blob builder-blob-slower bottom-[-15%] right-1/4 h-80 w-80 rounded-full bg-violet-500/25" />
      </div>

      <main className="relative mx-auto flex max-w-6xl flex-col gap-8 px-4 py-10 sm:px-8">
        <header className="text-center">
          <p className="text-sm font-medium text-cyan-300">ساخته‌شده با هوش مصنوعی میسترال</p>
          <h1 className="builder-gradient-text mt-2 text-4xl font-extrabold tracking-tight sm:text-5xl">
            وب‌سایت‌ساز هوشمند
          </h1>
          <p className="mx-auto mt-4 max-w-2xl text-lg text-slate-300">
            توضیح دهید چه وب‌سایتی می‌خواهید؛ کد واقعی HTML، CSS و JavaScript تحویل بگیرید، زنده
            ببینید و دانلود کنید.
          </p>
        </header>

        <section className="builder-glass rounded-3xl p-6 sm:p-8">
          <label htmlFor="builder-prompt" className="block text-base font-semibold">
            چه وب‌سایتی می‌خواهید؟
          </label>
          <textarea
            id="builder-prompt"
            value={prompt}
            onChange={(event) => setPrompt(event.target.value)}
            rows={4}
            maxLength={4000}
            placeholder="مثلاً: یک وب‌سایت معرفی برای استودیو عکاسی، با گالری نمونه‌کارها، تعرفه‌ها و فرم تماس…"
            className="mt-3 w-full resize-y rounded-2xl border border-white/10 bg-white/5 px-4 py-3 text-base text-slate-100 outline-none transition focus:border-cyan-400/60 focus:ring-2 focus:ring-cyan-400/30"
          />

          <div className="mt-2 flex justify-between text-xs text-slate-400">
            <span>{EXAMPLES.length} نمونه آماده در پایین صفحه</span>
            <span>{prompt.length.toLocaleString("fa-IR")} / ۴٬۰۰۰</span>
          </div>

          <p className="mt-5 text-sm font-semibold text-slate-200">سبک ظاهری</p>
          <div className="mt-2 flex flex-wrap gap-2">
            {STYLES.map((candidate) => (
              <button
                key={candidate}
                type="button"
                onClick={() => setStyle(candidate)}
                className={`rounded-full border px-4 py-1.5 text-sm transition ${
                  style === candidate
                    ? "border-transparent bg-gradient-to-l from-cyan-400 to-fuchsia-500 font-semibold text-slate-950"
                    : "border-white/15 bg-white/5 text-slate-200 hover:border-cyan-300/50 hover:bg-white/10"
                }`}
              >
                {candidate}
              </button>
            ))}
          </div>

          <div className="mt-6 flex flex-wrap items-center gap-4">
            <button
              type="button"
              onClick={generate}
              disabled={generating || prompt.trim().length < 10}
              className="builder-cta inline-flex items-center gap-3 rounded-2xl px-8 py-3 text-lg font-bold text-white shadow-lg transition disabled:cursor-not-allowed disabled:opacity-50"
            >
              {generating ? <Spinner /> : null}
              {generating ? progressMessage(progressIndex) : "ساخت وب‌سایت"}
            </button>
            {project ? (
              <a
                href={projectZipUrl(project.id)}
                download
                className="rounded-2xl border border-cyan-300/40 bg-white/5 px-6 py-3 font-semibold text-cyan-200 transition hover:bg-white/10"
              >
                دانلود ZIP پروژه
              </a>
            ) : null}
          </div>

          {error ? (
            <p role="alert" className="mt-4 rounded-2xl border border-rose-400/40 bg-rose-500/10 px-4 py-3 text-rose-200">
              {error}
            </p>
          ) : null}

          <div className="mt-6 border-t border-white/10 pt-4">
            <p className="text-sm text-slate-400">نمونه‌های آماده:</p>
            <div className="mt-2 flex flex-wrap gap-2">
              {EXAMPLES.map((example) => (
                <button
                  key={example}
                  type="button"
                  onClick={() => setPrompt(example)}
                  className="rounded-xl border border-white/10 bg-white/5 px-3 py-1.5 text-xs text-slate-300 transition hover:border-fuchsia-300/50 hover:text-white"
                >
                  {example}
                </button>
              ))}
            </div>
          </div>
        </section>

        {generating ? (
          <section className="builder-glass rounded-3xl p-8 text-center">
            <div className="mx-auto flex max-w-md flex-col items-center gap-4">
              <span className="builder-shimmer h-2 w-full rounded-full" />
              <p className="text-lg font-medium text-cyan-200">{progressMessage(progressIndex)}</p>
              <p className="text-sm text-slate-400">
                ساخت یک سایت کامل معمولاً چند ده ثانیه طول می‌کشد؛ صفحه را نبندید.
              </p>
            </div>
          </section>
        ) : null}

        {project ? (
          <section className="builder-glass overflow-hidden rounded-3xl">
            <div className="flex flex-wrap items-center justify-between gap-3 border-b border-white/10 px-4 py-3 sm:px-6">
              <div className="flex flex-wrap gap-2" role="tablist" aria-label="نمای خروجی">
                {(["preview", "index.html", "style.css", "script.js"] as const).map((candidate) => (
                  <button
                    key={candidate}
                    type="button"
                    role="tab"
                    aria-selected={tab === candidate}
                    onClick={() => setTab(candidate)}
                    className={`rounded-xl px-4 py-2 text-sm font-medium transition ${
                      tab === candidate
                        ? "bg-white/15 text-white"
                        : "text-slate-300 hover:bg-white/5 hover:text-white"
                    }`}
                  >
                    {candidate === "preview" ? "پیش‌نمایش زنده" : candidate}
                  </button>
                ))}
              </div>
              <p className="text-sm font-semibold text-slate-200">{project.title}</p>
            </div>

            {tab === "preview" ? (
              <iframe
                ref={previewRef}
                title={`پیش‌نمایش ${project.title}`}
                sandbox="allow-scripts"
                srcDoc={composePreview(project)}
                className="h-[32rem] w-full bg-white"
              />
            ) : (
              <pre
                dir="ltr"
                className="max-h-[32rem] overflow-auto bg-slate-950/80 p-6 text-left text-xs leading-relaxed text-slate-200"
              >
                <code>{codeFile(tab)}</code>
              </pre>
            )}
          </section>
        ) : null}

        {history.length > 0 ? (
          <section>
            <h2 className="mb-3 text-xl font-bold">پروژه‌های ساخته‌شده</h2>
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {history.map((entry) => (
                <button
                  key={entry.id}
                  type="button"
                  onClick={() => open(entry.id)}
                  className="builder-glass rounded-2xl p-5 text-right transition hover:-translate-y-0.5 hover:border-cyan-300/40"
                >
                  <p className="font-bold text-white">{entry.title}</p>
                  <p className="mt-1 line-clamp-2 text-sm text-slate-400">{entry.prompt}</p>
                  <p className="mt-3 text-xs text-cyan-300">
                    {formatDate(entry.created_at)} · {entry.paths.length.toLocaleString("fa-IR")} فایل
                  </p>
                </button>
              ))}
            </div>
          </section>
        ) : null}

        <footer className="pb-6 text-center text-sm text-slate-500">
          خروجی هر پروژه کد استاتیک واقعی است؛ فایل‌ها را دانلود کنید و هر جا خواستید میزبانی کنید.
        </footer>
      </main>
    </div>
  );
};
