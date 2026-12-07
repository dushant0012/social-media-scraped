import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ExternalLink } from "lucide-react";
import { ago, fmt, useApi, type Reel } from "../api";
import { ErrorNote, Loading, PageTitle, ReelSheet, Section, Toggle } from "../components/ui";

type Sort = "views" | "engagement" | "recent";

export default function CompetitorPage() {
  const { id } = useParams();
  const { data: c, error, loading } = useApi<any>(`/competitors/${id}`);
  const [range, setRange] = useState<"30" | "90">("30");
  const [sort, setSort] = useState<Sort>("recent");
  const [plat, setPlat] = useState<"instagram" | "tiktok">("instagram");
  if (loading && !c) return <Loading />;
  if (error) return <ErrorNote message={error} />;

  const best: Reel[] = (range === "30" ? c.best_30 : c.best_90).filter((r: Reel) => (r.platform ?? "instagram") === plat);
  const all: Reel[] = c.reels.filter((r: Reel) => (r.platform ?? "instagram") === plat).sort((a: Reel, b: Reel) =>
    sort === "views" ? b.views - a.views
      : sort === "engagement" ? (b.likes + b.comments) - (a.likes + a.comments)
        : +new Date(b.posted_at ?? 0) - +new Date(a.posted_at ?? 0));
  const st = plat === "tiktok" ? { ...c.tiktok, followers: c.tt_followers } : c;
  const growth = (g: number | null) => g == null ? "–" : `${g > 0 ? "+" : ""}${fmt(g)}`;

  return (
    <>
      <PageTitle title={c.name} action={<Link to="/competitors" className="btn btn-quiet">All competitors</Link>} />

      {/* profile */}
      <section className="mb-10 flex flex-wrap items-start gap-6 rounded-[16px] bg-white p-6 ring-1 ring-rule">
        {c.profile_pic
          ? <img src={c.profile_pic} alt="" className="size-20 rounded-full object-cover ring-1 ring-rule" />
          : <span className="flex size-20 items-center justify-center rounded-full bg-blush text-2xl font-semibold text-graphite">{c.name[0]}</span>}
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-sm">
            {c.ig_handle && <a href={`https://www.instagram.com/${c.ig_handle}/`} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-1 font-semibold hover:underline">Instagram @{c.ig_handle}<ExternalLink className="size-3.5 text-graphite" /></a>}
            {c.tt_handle && <a href={`https://www.tiktok.com/@${c.tt_handle}`} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-1 font-semibold hover:underline">TikTok @{c.tt_handle}<ExternalLink className="size-3.5 text-graphite" /></a>}
            {c.website && <a href={c.website} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 text-graphite hover:text-ink">Website<ExternalLink className="size-3.5" /></a>}
            <span className="text-graphite capitalize">{c.segment}</span>
          </div>
          {c.bio && <p className="mt-2 max-w-[70ch] whitespace-pre-line text-sm text-graphite">{c.bio}</p>}
        </div>
      </section>

      <div className="mb-4"><Toggle value={plat} onChange={setPlat} options={[["instagram", "Instagram"], ["tiktok", c.tt_handle ? "TikTok" : "TikTok (not found)"]]} /></div>

      {/* numbers */}
      <dl className="num mb-12 grid grid-cols-2 gap-3 sm:grid-cols-4 xl:grid-cols-8">
        {[
          ["Followers", st.followers ? fmt(st.followers) : "–"],
          ["Last 7 days", growth(st.growth_7d)],
          ["Last 30 days", growth(st.growth_30d)],
          ["Posts a week", st.posts_per_week ?? "–"],
          ["Median views", st.reel_count ? fmt(st.median_views) : "–"],
          ["Engagement", st.engagement_rate != null ? `${st.engagement_rate}%` : "–"],
          ["Best day", st.best_day ?? "–"],
          ["Best format", st.best_format ? st.best_format.replace(/-/g, " ") : "–"],
        ].map(([k, v]) => (
          <div key={k} className="flex flex-col-reverse rounded-[12px] bg-white px-4 py-3 ring-1 ring-rule">
            <dt className="text-xs text-graphite">{k}</dt>
            <dd className="truncate text-lg font-semibold capitalize" title={String(v)}>{v}</dd>
          </div>
        ))}
      </dl>

      <Section title="Followers over time">
        <FollowerChart history={st.history ?? []} />
      </Section>

      <Section title="Best posts" link={<Toggle value={range} onChange={setRange} options={[["30", "Last 30 days"], ["90", "Last 90 days"]]} />}>
        {best.length ? <ReelSheet reels={best} /> : <p className="text-graphite">No posts in this period.</p>}
      </Section>

      <Section title={`All posts (${all.length})`} link={
        <select value={sort} onChange={(e) => setSort(e.target.value as Sort)} className="field" aria-label="Sort posts">
          <option value="recent">Newest</option><option value="views">Most views</option><option value="engagement">Most likes and comments</option>
        </select>}>
        {all.length ? <ReelSheet reels={all} /> : <p className="text-graphite">No posts scraped yet. Run the scrape on Trending.</p>}
        {c.last_synced && <p className="mt-4 text-xs text-graphite">Posts last scraped {ago(c.last_synced)}.</p>}
      </Section>
    </>
  );
}

/** Single-series line: followers per day, with a hover readout. */
function FollowerChart({ history }: { history: { day: string; followers: number | null }[] }) {
  const pts = history.filter((h) => h.followers != null) as { day: string; followers: number }[];
  const [hover, setHover] = useState<number | null>(null);
  if (pts.length < 2) {
    return <p className="rounded-[12px] bg-white px-5 py-6 text-sm text-graphite ring-1 ring-rule">
      {pts.length ? `${fmt(pts[0].followers)} followers on ${pts[0].day}. ` : ""}The chart fills in as daily profile readings build up (it runs with every full sync).
    </p>;
  }
  const W = 960, H = 220, L = 56, R = 16, T = 16, B = 28;
  const ys = pts.map((p) => p.followers);
  let lo = Math.min(...ys), hi = Math.max(...ys);
  if (lo === hi) { lo -= 1; hi += 1; }
  const pad = (hi - lo) * 0.1; lo -= pad; hi += pad;
  const x = (i: number) => L + (i / (pts.length - 1)) * (W - L - R);
  const y = (v: number) => T + (1 - (v - lo) / (hi - lo)) * (H - T - B);
  const ticks = [lo + (hi - lo) * 0.15, (lo + hi) / 2, hi - (hi - lo) * 0.15];
  const line = pts.map((p, i) => `${i ? "L" : "M"}${x(i).toFixed(1)},${y(p.followers).toFixed(1)}`).join(" ");
  const h = hover != null ? pts[hover] : null;

  return (
    <div className="relative rounded-[12px] bg-white p-4 ring-1 ring-rule">
      <svg viewBox={`0 0 ${W} ${H}`} className="w-full" role="img" aria-label="Followers per day"
        onMouseLeave={() => setHover(null)}
        onMouseMove={(e) => {
          const r = (e.currentTarget as SVGSVGElement).getBoundingClientRect();
          const px = ((e.clientX - r.left) / r.width) * W;
          setHover(Math.max(0, Math.min(pts.length - 1, Math.round(((px - L) / (W - L - R)) * (pts.length - 1)))));
        }}>
        {ticks.map((t) => (
          <g key={t}>
            <line x1={L} x2={W - R} y1={y(t)} y2={y(t)} stroke="#ececef" />
            <text x={L - 8} y={y(t) + 4} textAnchor="end" fontSize="11" fill="#6b6b74">{fmt(Math.round(t))}</text>
          </g>
        ))}
        <text x={L} y={H - 6} fontSize="11" fill="#6b6b74">{pts[0].day}</text>
        <text x={W - R} y={H - 6} fontSize="11" fill="#6b6b74" textAnchor="end">{pts[pts.length - 1].day}</text>
        <path d={line} fill="none" stroke="#18181b" strokeWidth="2" strokeLinejoin="round" strokeLinecap="round" />
        {hover != null && h && (
          <>
            <line x1={x(hover)} x2={x(hover)} y1={T} y2={H - B} stroke="#d4d4d8" />
            <circle cx={x(hover)} cy={y(h.followers)} r="5" fill="#18181b" stroke="#fff" strokeWidth="2" />
          </>
        )}
      </svg>
      {h && (
        <div className="num pointer-events-none absolute right-4 top-4 rounded-[8px] bg-white px-3 py-1.5 text-xs shadow-[0_4px_12px_-4px_rgba(24,24,27,.18)] ring-1 ring-rule">
          <b>{fmt(h.followers)}</b> followers <span className="text-graphite">on {h.day}</span>
        </div>
      )}
    </div>
  );
}
