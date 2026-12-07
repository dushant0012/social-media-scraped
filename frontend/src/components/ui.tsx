import { ChevronLeft, ChevronRight, ExternalLink, Loader2, Play, X } from "lucide-react";
import { createContext, useCallback, useContext, useEffect, useRef, useState, type ReactNode } from "react";
import { api, ago, fmt, type Reel } from "../api";

/* ---------------- layout pieces ---------------- */

/** Puts the page title, its switchers and its buttons in the top header, on one line.
 *  The short description stays at the top of the page. */
export function PageTitle({ title, children, action, tools }: { title: string; children?: ReactNode; action?: ReactNode; tools?: ReactNode }) {
  // one title in the header at a time: written straight into the slot, cleared when the page leaves
  useEffect(() => {
    const el = document.getElementById("page-head");
    if (el) el.textContent = title;
    return () => { if (el && el.textContent === title) el.textContent = ""; };
  }, [title]);
  return (
    <>
      {children && (tools || !action) && <p className="mb-5 max-w-[90ch] text-[13.5px] leading-relaxed text-graphite">{children}</p>}
      {(tools || action) && (
        <div className="mb-8 flex flex-nowrap items-center gap-2 whitespace-nowrap [&>*]:shrink-0">
          {!tools && children && <p className="min-w-0 !shrink truncate text-[13.5px] text-graphite">{children}</p>}
          {tools}
          {action && <div className="ml-auto flex items-center gap-2 pl-2">{action}</div>}
        </div>
      )}
    </>
  );
}

export function Section({ title, link, children, className = "" }: { title: string; link?: ReactNode; children: ReactNode; className?: string }) {
  return (
    <section className={`mb-14 ${className}`}>
      <div className="mb-5 flex items-baseline justify-between gap-4">
        <h2 className="text-xl font-semibold">{title}</h2>
        {link}
      </div>
      {children}
    </section>
  );
}

export function Empty({ title, children, action }: { title: string; children: ReactNode; action?: ReactNode }) {
  return (
    <div className="rounded-[20px] bg-blush/60 px-8 py-12">
      <h3 className="text-xl font-semibold">{title}</h3>
      <p className="mt-1.5 max-w-[60ch] text-graphite">{children}</p>
      {action && <div className="mt-5">{action}</div>}
    </div>
  );
}

export function ErrorNote({ message }: { message: string }) {
  return <p className="border-l-2 border-bad bg-white px-4 py-3 text-sm text-bad">{message}</p>;
}

export function Loading() {
  return (
    <div aria-busy="true" aria-label="Loading">
      <div className="mb-6 flex gap-2"><div className="skel h-9 w-72" /><div className="skel h-9 w-40" /><div className="skel ml-auto h-9 w-28" /></div>
      <div className="grid grid-cols-2 gap-x-4 gap-y-6 sm:grid-cols-3 md:grid-cols-4 xl:grid-cols-5 2xl:grid-cols-6">
        {Array.from({ length: 10 }, (_, i) => (
          <div key={i}><div className="skel aspect-[9/16] w-full rounded-[14px]" /><div className="skel mt-2 h-3 w-2/3" /></div>
        ))}
      </div>
    </div>
  );
}

/** Segmented switcher: a soft track with the chosen option lifted onto white. */
export function Toggle<T extends string>({ value, options, onChange }: { value: T; options: [T, ReactNode][]; onChange: (v: T) => void }) {
  return (
    <div role="group" className="inline-flex shrink-0 gap-0.5 whitespace-nowrap rounded-[12px] bg-[#efeff2] p-[3px] text-sm">
      {options.map(([v, l]) => (
        <button key={v} onClick={() => onChange(v)} aria-pressed={value === v}
          className={`inline-flex h-8 items-center gap-1.5 rounded-[9px] px-2.5 font-medium transition-colors ${value === v ? "bg-white text-ink shadow-[0_1px_2px_rgba(36,20,43,.08)] ring-1 ring-rule" : "text-graphite hover:text-ink"}`}>{l}</button>
      ))}
    </div>
  );
}

export type View = "cards" | "table";
/** Remembers the chosen layout per page. */
export function useView(key: string, initial: View = "cards") {
  const [v, setV] = useState<View>(() => (localStorage.getItem(`view:${key}`) as View) || initial);
  return [v, (x: View) => { localStorage.setItem(`view:${key}`, x); setV(x); }] as const;
}
export function ViewSwitch({ value, onChange }: { value: View; onChange: (v: View) => void }) {
  return <Toggle value={value} onChange={onChange} options={[
    ["cards", "Cards"],
    ["table", "Table"],
  ]} />;
}

/** Search box with its icon. */
export function SearchBox({ value, onChange, placeholder = "Search" }: { value: string; onChange: (v: string) => void; placeholder?: string }) {
  return (
    <input type="search" value={value} onChange={(e) => onChange(e.target.value)} placeholder={placeholder} aria-label={placeholder} className="field w-40" />
  );
}


/** Starts a backend job and polls until it finishes. */
export function SyncButton({ job, label, onDone, quiet = false }: { job: string; label: string; onDone?: () => void; quiet?: boolean }) {
  const [state, setState] = useState<"idle" | "running" | "done" | "failed">("idle");
  const [msg, setMsg] = useState("");
  const timer = useRef<number>();
  useEffect(() => () => window.clearInterval(timer.current), []);

  const run = async () => {
    setState("running"); setMsg("Starting");
    try {
      const { job_id } = await api<{ job_id: number }>(`/jobs/${job}`, { method: "POST" });
      timer.current = window.setInterval(async () => {
        const j = (await api<any[]>("/jobs")).find((x) => x.id === job_id);
        if (!j) return;
        setMsg(j.message);
        if (j.status !== "running") {
          window.clearInterval(timer.current);
          setState(j.status);
          if (j.status === "done") onDone?.();
        }
      }, 2000);
    } catch (e: any) { setState("failed"); setMsg(e.message); }
  };

  return (
    <div className="relative">
      <button onClick={run} disabled={state === "running"}
        className={`btn ${quiet ? "btn-quiet" : "btn-primary"}`}>
        {state === "running" && <Loader2 className="size-4 animate-spin" />}
        {state === "running" ? "Working" : label}
      </button>
      {msg && state !== "idle" && <p className={`absolute right-0 top-full z-10 mt-1.5 max-w-[320px] truncate rounded-[8px] bg-white px-2.5 py-1 text-xs shadow-[0_4px_12px_-4px_rgba(36,20,43,.18)] ring-1 ring-rule ${state === "failed" ? "text-bad" : "text-graphite"}`} title={msg}>{msg}</p>}
    </div>
  );
}

/* ---------------- reel frame (contact-sheet style) ---------------- */

export function ReelFrame({ reel, onOpen, size = "md" }: { reel: Reel; onOpen: () => void; size?: "sm" | "md" }) {
  const breakout = reel.source !== "own" && reel.outlier >= 1.5;
  const ring = reel.tier === "top" ? "ring-2 ring-wine ring-offset-2 ring-offset-paper" : "";
  const video = !reel.media_type || reel.media_type === "video";
  return (
    <figure className={size === "sm" ? "w-[168px] shrink-0" : ""}>
      <button onClick={onOpen} className={`group relative block aspect-[9/16] w-full overflow-hidden rounded-[14px] bg-blush ${ring}`} aria-label={video ? `Play reel by @${reel.owner}` : `Open post by @${reel.owner}`}>
        {reel.thumbnail
          ? <img src={reel.thumbnail} alt="" loading="lazy" className="size-full object-cover" />
          : <span className="flex size-full items-center justify-center text-graphite">{video && <Play className="size-6" />}</span>}
        {video && <span className="absolute inset-0 flex items-center justify-center">
          <span className="flex size-12 items-center justify-center rounded-full bg-white/95 opacity-0 transition-opacity group-hover:opacity-100">
            <Play className="ml-0.5 size-5 fill-ink" />
          </span>
        </span>}
        {breakout && <span className="num absolute left-2 top-2 rounded-[10px] bg-wine px-2.5 py-1 text-xs font-semibold text-white" title="Views compared with this account's usual reel">{times(reel.outlier)} usual</span>}
        {(reel.platform === "tiktok" || reel.platform === "pinterest") && <span className="absolute right-2 top-2 rounded-[10px] bg-white/90 px-2.5 py-1 text-xs font-semibold">{reel.platform === "tiktok" ? "TikTok" : "Pinterest"}</span>}
        {reel.platform !== "pinterest" && reel.media_type && reel.media_type !== "video" && <span className="absolute right-2 top-2 rounded-full bg-white/90 px-2 py-0.5 text-[11px] font-semibold">{reel.media_type === "carousel" ? "Carousel" : "Photo"}</span>}
        <span className="absolute inset-x-0 bottom-0 bg-gradient-to-t from-ink/80 via-ink/30 to-transparent px-3 pb-2.5 pt-10 text-left text-white">
          <span className="num block font-[family-name:var(--font-display)] text-lg font-semibold leading-none">{fmt(reel.platform === "pinterest" ? reel.saves : reel.views)}<span className="ml-1 font-sans text-xs font-medium text-white/80">{reel.platform === "pinterest" ? (reel.saves === 1 ? "save" : "saves") : "views"}</span></span>
          <span className="mt-1 block truncate text-xs text-white/80">{ago(reel.posted_at)}</span>
        </span>
      </button>
      <figcaption className="mt-2 text-[13px] leading-snug">
        <p className="truncate font-semibold">@{reel.owner}</p>
        {reel.tier === "top" && <p className="font-semibold text-wine">One of our best</p>}
        {reel.tier === "bottom" && <p className="text-graphite">Didn't land</p>}
      </figcaption>
    </figure>
  );
}

/* ---------------- player (in-app, never opens Instagram) ---------------- */

type PlayerCtx = { open: (list: Reel[], index: number) => void };
const Ctx = createContext<PlayerCtx>({ open: () => {} });
export const usePlayer = () => useContext(Ctx);

export function PlayerProvider({ children }: { children: ReactNode }) {
  const [list, setList] = useState<Reel[]>([]);
  const [i, setI] = useState(-1);
  const open = useCallback((l: Reel[], idx: number) => { setList(l); setI(idx); }, []);
  return (
    <Ctx.Provider value={{ open }}>
      {children}
      {i >= 0 && list[i] && (
        <Player reel={list[i]} hasPrev={i > 0} hasNext={i < list.length - 1}
          onPrev={() => setI((x) => Math.max(0, x - 1))} onNext={() => setI((x) => Math.min(list.length - 1, x + 1))}
          onClose={() => setI(-1)} position={`${i + 1} of ${list.length}`} />
      )}
    </Ctx.Provider>
  );
}

function Player({ reel, onClose, onPrev, onNext, hasPrev, hasNext, position }:
  { reel: Reel; onClose: () => void; onPrev: () => void; onNext: () => void; hasPrev: boolean; hasNext: boolean; position: string }) {
  const [captionOpen, setCaptionOpen] = useState(false);
  const [failed, setFailed] = useState(false);
  useEffect(() => setFailed(false), [reel.id]);
  const isVideo = !reel.media_type || reel.media_type === "video";
  const tt = reel.platform === "tiktok";
  const pin = reel.platform === "pinterest";
  const site = tt ? "TikTok" : pin ? "Pinterest" : "Instagram";

  useEffect(() => {
    const k = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
      else if (e.key === "ArrowRight" && hasNext) onNext();
      else if (e.key === "ArrowLeft" && hasPrev) onPrev();
    };
    window.addEventListener("keydown", k);
    document.body.style.overflow = "hidden";
    return () => { window.removeEventListener("keydown", k); document.body.style.overflow = ""; };
  });

  const a = reel.analysis;
  const stats: [string, number][] = ([["Views", reel.views], ["Likes", reel.likes], ["Comments", reel.comments],
    ["Shares", reel.shares], ["Saves", reel.saves], ["Reach", reel.reach]] as [string, number][]).filter(([, v]) => v > 0);

  return (
    <div className="fixed inset-0 z-50 flex items-stretch justify-center bg-ink/60 sm:items-center sm:p-6" onClick={onClose} role="dialog" aria-modal="true" aria-label={`Reel by @${reel.owner}`}>
      <div onClick={(e) => e.stopPropagation()}
        className="player-in flex h-full w-full max-w-[980px] flex-col overflow-hidden bg-white sm:h-[min(88vh,860px)] sm:flex-row sm:rounded-[24px] sm:shadow-2xl">
        {/* media */}
        <div className="relative flex shrink-0 items-center justify-center bg-ink sm:w-[min(46%,440px)]" style={{ minHeight: "56vh" }}>
          {isVideo && !failed ? (
            // streamed through our backend straight from Instagram's CDN; nothing is saved
            <video key={reel.id} src={`/api/reels/${reel.id}/stream`} poster={reel.thumbnail ?? undefined}
              autoPlay controls playsInline loop onError={() => setFailed(true)}
              className="h-full max-h-full w-full bg-ink object-contain" />
          ) : (
            <div className="px-8 text-center text-white">
              {reel.thumbnail && <img src={reel.thumbnail} alt="" className="mx-auto mb-4 max-h-[50vh] rounded opacity-60" />}
              <p className="font-semibold">This reel can't be played right now</p>
              <p className="mt-1 text-sm text-white/70">Its video link expired and couldn't be refreshed. It may have been deleted.</p>
              {isVideo && <button onClick={() => setFailed(false)} className="btn btn-quiet mt-4">Try again</button>}
            </div>
          )}
        </div>

        {/* details */}
        <div className="flex min-h-0 flex-1 flex-col">
          <div className="flex items-center justify-between border-b border-rule px-5 py-3 text-sm">
            <div className="flex items-center gap-1">
              <button onClick={onPrev} disabled={!hasPrev} className="rounded-[8px] p-1.5 hover:bg-paper disabled:opacity-30" aria-label="Previous reel"><ChevronLeft className="size-5" /></button>
              <span className="num text-graphite">{position}</span>
              <button onClick={onNext} disabled={!hasNext} className="rounded-[8px] p-1.5 hover:bg-paper disabled:opacity-30" aria-label="Next reel"><ChevronRight className="size-5" /></button>
            </div>
            <button onClick={onClose} className="rounded-[8px] p-1.5 hover:bg-paper" aria-label="Close"><X className="size-5" /></button>
          </div>
          <div className="flex-1 overflow-y-auto px-6 py-5">
            {(tt || pin) && <span className="mb-2 inline-block rounded-full bg-paper px-2.5 py-0.5 text-xs font-semibold ring-1 ring-rule">{site}</span>}
            <h2 className="text-2xl font-semibold">
              <a href={tt ? `https://www.tiktok.com/@${reel.owner}` : pin ? `https://www.pinterest.com/${reel.owner}/` : `https://www.instagram.com/${reel.owner}/`} target="_blank" rel="noopener noreferrer"
                className="inline-flex items-center gap-2 hover:text-wine" title={`Open this account on ${site}`}>
                @{reel.owner}<ExternalLink className="size-4 text-graphite" />
              </a>
            </h2>
            {reel.url && (
              <a href={reel.url} target="_blank" rel="noopener noreferrer" className="mt-1 inline-flex items-center gap-1.5 text-sm font-semibold text-wine hover:underline">
                {tt ? "Open this video on TikTok" : pin ? "Open this pin on Pinterest" : "Open this reel on Instagram"} <ExternalLink className="size-3.5" />
              </a>
            )}
            <p className="text-sm text-graphite">
              {ago(reel.posted_at)}{reel.duration_s ? ` · ${Math.round(reel.duration_s)} seconds` : ""}
              {reel.source === "hashtag" && reel.hashtag ? ` · found in #${reel.hashtag}` : ""}
            </p>
            {reel.source !== "own" && reel.outlier >= 1.5 && <p className="num mt-3 text-lg font-semibold text-wine">{times(reel.outlier)} their usual views</p>}
            {reel.tier === "top" && <p className="mt-3 font-semibold text-good">One of our best reels</p>}
            {reel.tier === "bottom" && <p className="mt-3 font-semibold text-bad">One of our reels that didn't land</p>}

            <dl className="num mt-5 grid grid-cols-3 gap-y-3 rounded-[16px] bg-paper px-4 py-4">
              {stats.map(([k, v]) => <div key={k}><dt className="text-xs text-graphite">{k}</dt><dd className="font-[family-name:var(--font-display)] text-xl font-semibold">{fmt(v)}</dd></div>)}
              {reel.avg_watch_s ? <div><dt className="text-xs text-graphite">Avg. watch</dt><dd className="text-lg font-semibold">{reel.avg_watch_s}s</dd></div> : null}
            </dl>

            {reel.audio_title && (
              <p className="mt-4 text-sm"><span className="text-graphite">Sound: </span>{reel.audio_original ? "Original audio" : <b>{reel.audio_title}{reel.audio_artist ? `, ${reel.audio_artist}` : ""}</b>}</p>
            )}

            {a && (
              <div className="mt-6 space-y-3">
                {a.why_it_works && <Note label="Why it works">{a.why_it_works}</Note>}
                {a.hook && <Note label="Opening">{a.hook}</Note>}
                {a.improve && <Note label="What to do better">{a.improve}</Note>}
                <p className="text-xs text-graphite">{[a.format, a.hook_type && `${a.hook_type} hook`, a.dress_category].filter(Boolean).join(" · ")}</p>
              </div>
            )}

            {reel.caption && (
              <div className="mt-6 border-t border-rule pt-4">
                <button onClick={() => setCaptionOpen((o) => !o)} className="text-sm font-semibold">{captionOpen ? "Hide caption" : "Show caption"}</button>
                {captionOpen && <p className="mt-2 whitespace-pre-line text-sm text-graphite">{reel.caption}</p>}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}

function Note({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="rounded-[14px] bg-blush/60 px-4 py-3">
      <p className="text-xs font-semibold text-wine">{label}</p>
      <p className="text-[14px] leading-relaxed">{children}</p>
    </div>
  );
}

/** Grid / row of reels wired to the player. */
export function ReelSheet({ reels, row = false }: { reels: Reel[]; row?: boolean }) {
  const { open } = usePlayer();
  if (row) {
    return (
      <div className="scroll-row -mx-1 flex gap-4 overflow-x-auto px-1 pb-3">
        {reels.map((r, i) => <ReelFrame key={r.id} reel={r} size="sm" onOpen={() => open(reels, i)} />)}
      </div>
    );
  }
  return (
    <div className="grid grid-cols-2 gap-x-4 gap-y-6 sm:grid-cols-3 md:grid-cols-4 xl:grid-cols-5 2xl:grid-cols-6">
      {reels.map((r, i) => <ReelFrame key={r.id} reel={r} onOpen={() => open(reels, i)} />)}
    </div>
  );
}

/** "6.4×", or "100×+" for extreme outliers that would read as noise. */
export const times = (x: number) => (x >= 100 ? "100×+" : x >= 10 ? `${Math.round(x)}×` : `${x.toFixed(1)}×`);
