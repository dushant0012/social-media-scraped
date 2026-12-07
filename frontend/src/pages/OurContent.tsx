import { useEffect, useState } from "react";
import { fmt, useApi, type Reel } from "../api";
import { Empty, ErrorNote, Loading, PageTitle, ReelFrame, ReelSheet, Section, SyncButton, Toggle, useView, ViewSwitch, usePlayer } from "../components/ui";

type Tab = "reels" | "ads" | "side";

export default function OurContent() {
  const [tab, setTab] = useState<Tab>("reels");
  const [f, setF] = useState<"all" | "top" | "bottom">("all");
  const [acct, setAcct] = useState("");
  const accts = useApi<any[]>("/own/accounts");
  const [view, setView] = useView("ads");
  const [rev, setRev] = useState(0);
  const bump = () => setRev((x) => x + 1);
  return (
    <>
      <PageTitle title="Our content"
        tools={<>
          <Toggle value={tab} onChange={setTab} options={[["reels", "Reels"], ["ads", "Ads"], ["side", "Ours next to theirs"]]} />
          {tab === "reels" && <><span className="mx-1 h-5 w-px bg-rule" /><select value={acct} onChange={(e) => setAcct(e.target.value)} className="field" aria-label="Account">
            <option value="">All our accounts</option>
            {(accts.data ?? []).map((a) => <option key={a.platform + a.handle} value={a.handle}>{a.platform === "instagram" ? "Instagram" : a.platform === "tiktok" ? "TikTok" : "Pinterest"} @{a.handle} ({a.recent})</option>)}
          </select></>}
          {tab === "reels" && <><span className="mx-1 h-5 w-px bg-rule" /><Toggle value={f} onChange={setF} options={[["all", "All"], ["top", "Our best"], ["bottom", "Didn't land"]]} /></>}
          {tab === "ads" && <><span className="mx-1 h-5 w-px bg-rule" /><ViewSwitch value={view} onChange={setView} /></>}
        </>}
        action={tab === "reels" ? <div className="flex gap-3"><SyncButton job="own_reels" label="Sync @thedressoutletla" quiet onDone={bump} /><SyncButton job="ours" label="Sync our other accounts" quiet onDone={bump} /><SyncButton job="pinterest" label="Sync Pinterest" quiet onDone={bump} /></div>
          : tab === "ads" ? <SyncButton job="own_ads" label="Sync ads" quiet onDone={bump} /> : undefined}>
        How our own reels and ads perform, and how they compare with what's working in the niche.
      </PageTitle>
      {tab === "reels" && <Reels f={f} rev={rev} acct={acct} />}
      {tab === "ads" && <Ads view={view} rev={rev} />}
      {tab === "side" && <SideBySide />}
    </>
  );
}

function Reels({ f, rev, acct }: { f: "all" | "top" | "bottom"; rev: number; acct: string }) {
  const { data, error, loading, reload } = useApi<Reel[]>(`/own/reels${acct ? `?account=${encodeURIComponent(acct)}` : ""}`);
  useEffect(() => { if (rev) reload(); }, [rev]);
  if (loading && !data) return <Loading />;
  if (error) return <ErrorNote message={error} />;
  if (!data?.length) return <Empty title="No reels yet" action={<SyncButton job="own_reels" label="Sync our reels" onDone={reload} />}>Pulls every reel with reach, saves, shares and watch time from Instagram.</Empty>;
  const shown = f === "all" ? data : data.filter((r) => r.tier === f);
  return (
    <>
      <p className="num mb-4 text-sm text-graphite">{shown.length} of {data.length} posts from the last 15 days, dresses only. @thedressoutletla has full Meta numbers; our other accounts show public views, likes and comments.</p>
      <ReelSheet reels={shown} />
    </>
  );
}

function Ads({ view, rev }: { view: "cards" | "table"; rev: number }) {
  const { data, error, loading, reload } = useApi<any[]>("/own/ads");
  useEffect(() => { if (rev) reload(); }, [rev]);
  if (loading && !data) return <Loading />;
  if (error) return <ErrorNote message={error} />;
  if (!data?.length) return <Empty title="No ads yet" action={<SyncButton job="own_ads" label="Sync our ads" onDone={reload} />}>Reads the last 90 days from our Meta ad account.</Empty>;
  return (
    <>
      {view === "cards" ? (
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3 2xl:grid-cols-4">
          {data.map((a) => (
            <article key={a.ad_id} className={`overflow-hidden rounded-[16px] bg-white ring-1 ${a.tier === "top" ? "ring-2 ring-wine" : "ring-rule"}`}>
              <div className="relative aspect-[4/3] bg-blush">
                {a.thumbnail && <img src={a.thumbnail} alt="" loading="lazy" className="size-full object-cover" />}
                {a.tier === "top" && <span className="absolute left-3 top-3 rounded-[6px] bg-wine px-2 py-0.5 text-xs font-semibold text-white">Winner</span>}
                {a.tier === "bottom" && <span className="absolute left-3 top-3 rounded-[6px] bg-white/90 px-2 py-0.5 text-xs font-semibold text-bad">Weak</span>}
              </div>
              <div className="p-4">
                <p className="truncate font-semibold">{a.name}</p>
                <p className="line-clamp-2 min-h-[2.5rem] text-sm text-graphite">{a.body}</p>
                <dl className="num mt-3 grid grid-cols-3 gap-2 text-center">
                  {[["Spend", `$${fmt(a.spend)}`], ["Return", a.roas ? `${a.roas}×` : "–"], ["Purchases", fmt(a.purchases)]].map(([k, v]) => (
                    <div key={k} className="flex flex-col-reverse rounded-[10px] bg-paper py-2"><dt className="text-[11px] text-graphite">{k}</dt><dd className="font-semibold">{v}</dd></div>
                  ))}
                </dl>
                <p className="num mt-3 text-xs text-graphite">Click rate {a.ctr}%{a.is_video && a.hook_rate ? `, stopped scrolling ${a.hook_rate}%` : ""}</p>
              </div>
            </article>
          ))}
        </div>
      ) : (
      <div className="overflow-x-auto rounded-[20px] bg-white px-2 ring-1 ring-rule">
        <table className="num w-full min-w-[860px] text-sm">
          <thead><tr className="border-b border-rule text-left text-graphite">
            {["Ad", "Spend", "Return", "Purchases", "Stopped scrolling", "Watched to end", "Click rate", ""].map((h) => <th key={h} className="px-3 py-3 text-xs font-medium">{h}</th>)}
          </tr></thead>
          <tbody>
            {data.map((a) => (
              <tr key={a.ad_id} className="border-b border-rule transition-colors last:border-0 hover:bg-paper">
                <td className="px-3 py-2.5">
                  <div className="flex items-center gap-3">
                    <div className="size-11 shrink-0 overflow-hidden rounded-[10px] bg-blush">{a.thumbnail && <img src={a.thumbnail} alt="" className="size-full object-cover" />}</div>
                    <div className="min-w-0"><p className="max-w-[280px] truncate font-semibold">{a.name}</p><p className="max-w-[280px] truncate text-xs text-graphite">{a.body}</p></div>
                  </div>
                </td>
                <td className="px-3">${fmt(a.spend)}</td>
                <td className="px-3 font-semibold">{a.roas ? `${a.roas}×` : "–"}</td>
                <td className="px-3">{fmt(a.purchases)}</td>
                <td className="px-3">{a.is_video && a.hook_rate ? `${a.hook_rate}%` : "–"}</td>
                <td className="px-3">{a.is_video && a.hold_rate ? `${a.hold_rate}%` : "–"}</td>
                <td className="px-3">{a.ctr}%</td>
                <td className="px-3 font-semibold">{a.tier === "top" ? <span className="text-good">Winner</span> : a.tier === "bottom" ? <span className="text-bad">Weak</span> : null}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      )}
      <p className="mt-4 max-w-[80ch] text-xs text-graphite">Stopped scrolling is the share of impressions watched for at least 3 seconds. Watched to end is the share of those viewers who reached the end. Winner and Weak only rank ads with at least $50 spend.</p>
    </>
  );
}

function SideBySide() {
  const own = useApi<Reel[]>("/own/reels");
  const trend = useApi<Reel[]>("/trends/reels?sort=outlier&days=15");
  const cmp = useApi<any>("/compare");
  const { open } = usePlayer();
  if ((own.loading && !own.data) || (trend.loading && !trend.data)) return <Loading />;
  const weak = (own.data ?? []).filter((r) => r.tier === "bottom");
  const strong = trend.data ?? [];
  if (!weak.length || !strong.length) return <Empty title="Nothing to compare yet">Sync our reels and the trending reels first.</Empty>;

  const cat = (r: Reel) => r.analysis?.dress_category;
  const pairs = weak.slice(0, 6).map((w) => [w, strong.find((s) => cat(s) && cat(s) === cat(w)) ?? strong[0]] as [Reel, Reel]);
  const flat = pairs.flat();
  const c = cmp.data;

  return (
    <>
      {c?.trending?.count > 0 && (
        <p className="mb-8 max-w-[70ch] text-[17px] leading-relaxed">
          Our reels get a median of <b className="num">{fmt(c.our_all?.median_views)}</b> views. Breakout dress reels get <b className="num">{fmt(c.trending.median_views)}</b>.
          {" "}{c.trending.trending_audio_pct}% of breakouts use a trending sound, and their most common format is <b>{c.trending.top_formats?.[0]?.name}</b>.
        </p>
      )}
      <div className="space-y-10">
        {pairs.map(([w, s], i) => (
          <Section key={w.id} title={cat(w) ? `${cat(w)} dresses` : "Same niche"}>
            <div className="grid gap-6 sm:grid-cols-[150px_150px_1fr]">
              <div><p className="mb-2 text-xs font-semibold text-bad">Ours</p><ReelFrame reel={w} onOpen={() => open(flat, i * 2)} /></div>
              <div><p className="mb-2 text-xs font-semibold text-good">Breakout</p><ReelFrame reel={s} onOpen={() => open(flat, i * 2 + 1)} /></div>
              <div className="max-w-[60ch] space-y-3 text-sm">
                {s.analysis?.why_it_works && <p><b>Why theirs works:</b> {s.analysis.why_it_works}</p>}
                {w.analysis?.improve && <p><b>What to change in ours:</b> {w.analysis.improve}</p>}
                {s.analysis?.hook && <p className="text-graphite"><b className="text-ink">Their opening:</b> {s.analysis.hook}</p>}
                {!s.analysis && !w.analysis && <p className="text-graphite">Run AI analysis in Setup to see what's different.</p>}
              </div>
            </div>
          </Section>
        ))}
      </div>
    </>
  );
}
