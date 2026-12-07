import { useState } from "react";
import { Link } from "react-router-dom";
import { Check, ExternalLink } from "lucide-react";
import { api, ago, fmt, useApi } from "../api";
import { ErrorNote, Loading, PageTitle, SyncButton, Toggle, useView, ViewSwitch } from "../components/ui";

export default function Competitors() {
  const { data, error, loading, reload } = useApi<any[]>("/competitors");
  const [seg, setSeg] = useState<"retail" | "wholesale" | "iran" | "arab">("retail");
  const [adding, setAdding] = useState({ name: "", ig_handle: "" });
  const [view, setView] = useView("competitors");
  const [sortBy, setSortBy] = useState<string>("followers");
  const patch = async (id: number, body: object) => { await api(`/competitors/${id}`, { method: "PATCH", body: JSON.stringify(body) }); reload(); };
  const add = async () => {
    if (!adding.ig_handle) return;
    await api("/competitors", { method: "POST", body: JSON.stringify({ ...adding, segment: seg }) });
    setAdding({ name: "", ig_handle: "" }); reload();
  };
  if (loading && !data) return <Loading />;
  if (error) return <ErrorNote message={error} />;
  const rows = data!.filter((c) => c.segment === seg)
    .sort((a, b) => sortBy === "name" ? a.name.localeCompare(b.name) : (b[sortBy] ?? -1) - (a[sortBy] ?? -1));
  const unverified = data!.filter((c) => c.ig_handle && !c.verified).length;

  return (
    <>
      <PageTitle title="Competitors"
        tools={<><Toggle value={seg} onChange={setSeg} options={(["retail", "wholesale", "iran", "arab"] as const).map((s) => [s,
          <>{s === "iran" ? "Iran" : s === "arab" ? "Arab" : s[0].toUpperCase() + s.slice(1)} <span className="num text-xs text-graphite">{data!.filter((c) => c.segment === s).length}</span></>])} />
          <ViewSwitch value={view} onChange={setView} /></>}
        action={<SyncButton job="resolve_handles" label="Find missing handles" quiet onDone={reload} />}>
        The brands we watch, from the competitor sheet. {unverified
          ? `${unverified} Instagram handles were found automatically and need a quick check. Open the profile, and if it's the right brand, press Confirm.`
          : "All handles are confirmed."}
      </PageTitle>
      {view === "cards" ? (
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3 2xl:grid-cols-4">
          {rows.map((c) => (
            <article key={c.id} className={`flex flex-col rounded-[16px] bg-white p-4 ring-1 ring-rule ${c.active ? "" : "opacity-60"}`}>
              <header className="flex items-start gap-3">
                <Avatar c={c} />
                <div className="min-w-0 flex-1">
                  <Link to={`/competitors/${c.id}`} className="block truncate font-semibold hover:underline">{c.name}</Link>
                  {c.ig_handle ? (
                    <a href={`https://www.instagram.com/${c.ig_handle}/`} target="_blank" rel="noopener noreferrer" className="inline-flex max-w-full items-center gap-1 text-sm text-graphite hover:text-wine">
                      <span className="truncate">@{c.ig_handle}</span><ExternalLink className="size-3.5 shrink-0" />
                    </a>
                  ) : <p className="text-sm text-graphite">No handle yet</p>}
                </div>
                <label className="flex items-center gap-1.5 text-xs text-graphite"><input type="checkbox" checked={c.active} onChange={(e) => patch(c.id, { active: e.target.checked })} aria-label={`Track ${c.name}`} />Track</label>
              </header>
              <dl className="num mt-4 grid grid-cols-3 gap-2 text-center">
                {[["Followers", c.followers ? fmt(c.followers) : "–"], ["Median views", fmt(c.median_views)], ["Engagement", c.engagement_rate != null ? `${c.engagement_rate}%` : "–"]].map(([k, v]) => (
                  <div key={k} className="flex flex-col-reverse rounded-[10px] bg-paper py-2"><dt className="text-[11px] text-graphite">{k}</dt><dd className="font-semibold">{v}</dd></div>
                ))}
              </dl>
              <footer className="mt-auto flex items-center justify-between gap-2 pt-4 text-xs text-graphite">
                <span className="num">{[c.posts_per_week != null && `${c.posts_per_week} posts a week`, c.best_outlier ? `best ${c.best_outlier.toFixed(1)}×` : null].filter(Boolean).join(", ") || (c.last_synced ? `Scraped ${ago(c.last_synced)}` : "Never scraped")}</span>
                {c.ig_handle && (c.verified
                  ? <span className="inline-flex items-center gap-1 text-good"><Check className="size-3.5" />Confirmed</span>
                  : <button onClick={() => patch(c.id, { verified: true })} className="btn btn-quiet h-7 px-2.5 text-xs">Confirm handle</button>)}
              </footer>
            </article>
          ))}
        </div>
      ) : (
      <div className="overflow-x-auto rounded-[20px] bg-white px-2 ring-1 ring-rule">
        <table className="w-full min-w-[1100px] text-sm">
          <thead className="text-left text-graphite"><tr className="border-b border-rule">
            {COLS.map(([k, h]) => (
              <th key={h} className="px-3 py-3 text-xs font-medium">
                {k ? <button onClick={() => setSortBy(k)} className={`hover:text-ink ${sortBy === k ? "text-ink underline underline-offset-4" : ""}`}>{h}</button> : h}
              </th>
            ))}
          </tr></thead>
          <tbody>
            {rows.map((c) => (
              <tr key={c.id} className={`border-b border-rule last:border-0 ${c.active ? "" : "opacity-50"}`}>
                <td className="px-3 py-3"><Link to={`/competitors/${c.id}`} className="flex items-center gap-2 font-semibold hover:underline"><Avatar c={c} small />{c.name}</Link></td>
                <td className="px-3 py-3">
                  <div className="flex items-center gap-2">
                    <span className="text-graphite">@</span>
                    <input defaultValue={c.ig_handle ?? ""} placeholder="add handle"
                      onBlur={(e) => e.target.value !== (c.ig_handle ?? "") && patch(c.id, { ig_handle: e.target.value, verified: true })}
                      className="field h-8 w-36 border-transparent bg-transparent px-1.5 hover:bg-white" />
                    {c.ig_handle && <a href={`https://www.instagram.com/${c.ig_handle}/`} target="_blank" rel="noopener noreferrer"
                      className="text-graphite hover:text-wine" title="Open on Instagram" aria-label={`Open @${c.ig_handle} on Instagram`}><ExternalLink className="size-4" /></a>}
                    {c.ig_handle && (c.verified
                      ? <Check className="size-4 text-good" aria-label="Confirmed" />
                      : <>
                          <button onClick={() => patch(c.id, { verified: true })} className="btn btn-quiet h-7 px-2.5 text-xs">Confirm</button>
                        </>)}
                  </div>
                </td>
                <td className="num px-3 py-3 font-semibold">{c.followers ? fmt(c.followers) : "–"}</td>
                <td className={`num px-3 py-3 ${c.growth_7d > 0 ? "text-good" : c.growth_7d < 0 ? "text-bad" : "text-graphite"}`}>{c.growth_7d != null ? `${c.growth_7d > 0 ? "+" : ""}${fmt(c.growth_7d)}` : "–"}</td>
                <td className="num px-3 py-3">{c.posts_per_week ?? "–"}</td>
                <td className="num px-3 py-3">{fmt(c.median_views)}</td>
                <td className="num px-3 py-3">{c.engagement_rate != null ? `${c.engagement_rate}%` : "–"}</td>
                <td className="num px-3 py-3">{c.best_outlier ? <b>{c.best_outlier.toFixed(1)}×</b> : "–"}</td>
                <td className="px-3 py-3 text-graphite">{c.best_day ?? "–"}</td>
                <td className="px-3 py-3"><input type="checkbox" checked={c.active} onChange={(e) => patch(c.id, { active: e.target.checked })} aria-label={`Track ${c.name}`} /></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      )}
      <div className="mt-6 flex flex-wrap items-center gap-2">
        <input value={adding.name} onChange={(e) => setAdding({ ...adding, name: e.target.value })} placeholder="Brand name" className="field text-sm" />
        <input value={adding.ig_handle} onChange={(e) => setAdding({ ...adding, ig_handle: e.target.value })} placeholder="@instagram" className="field text-sm" />
        <button onClick={add} className="btn btn-primary ">Add {seg} competitor</button>
      </div>
    </>
  );
}

const COLS: [string | null, string][] = [["name", "Brand"], [null, "Instagram"], ["followers", "Followers"], ["growth_7d", "7-day growth"],
  ["posts_per_week", "Posts a week"], ["median_views", "Median views"], ["engagement_rate", "Engagement"], ["best_outlier", "Best breakout"],
  [null, "Best day"], [null, "Track"]];

function Avatar({ c, small = false }: { c: any; small?: boolean }) {
  const size = small ? "size-7 text-xs" : "size-11 text-lg";
  return c.profile_pic
    ? <img src={c.profile_pic} alt="" className={`${size} shrink-0 rounded-full object-cover ring-1 ring-rule`} />
    : <span className={`${size} flex shrink-0 items-center justify-center rounded-full bg-blush font-semibold text-graphite`}>{c.name?.[0]}</span>;
}
