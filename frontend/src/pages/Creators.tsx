import React, { useState } from "react";
import { ExternalLink, Play, X } from "lucide-react";
import { api, fmt, useApi, type Reel } from "../api";
import { Empty, ErrorNote, Loading, PageTitle, SearchBox, SyncButton, Toggle, useView, ViewSwitch, usePlayer } from "../components/ui";

const STATUSES = ["new", "shortlisted", "contacted", "agreed", "rejected"] as const;
const REGIONS = ["USA", "Canada", "UK", "Europe", "UAE", "Turkey"];

type C = {
  email?: string | null; ugc?: boolean;
  handle: string; name: string; full_name: string; list: "A" | "B"; tier: string; platform: string; city: string;
  country: string; region: string; followers: number | null; avg_views: number | null; engagement_rate: number | null;
  reels_per_week: number | null; iranian: string; fit_line: string; category: string; fit_score: number | null;
  flags: string[]; status: string; notes: string; bio: string; profile_pic: string | null; link: string;
  based_in_iran: boolean; best_reel: Reel | null; top_reels?: Reel[]; last_refreshed: string | null;
};

export default function Creators() {
  const { data, error, loading, reload: reloadList } = useApi<C[]>("/shortlist");
  const ugc = useApi<any[]>("/ugc");
  const reload = () => { reloadList(); ugc.reload(); };
  const [tab, setTab] = useState<"A" | "B" | "H">("A");
  const [status, setStatus] = useState<"all" | (typeof STATUSES)[number]>("all");
  const [hideFlagged, setHideFlagged] = useState(false);
  const [q, setQ] = useState("");
  const [open, setOpen] = useState<C | null>(null);
  const [adding, setAdding] = useState(false);
  const player = usePlayer();
  const [view, setView] = useView("creators");

  const patch = async (h: string, body: object, isUgc = false) => {
    await api(isUgc ? `/ugc/${h}` : `/shortlist/${h}`, { method: "PATCH", body: JSON.stringify(body) }); reload();
  };

  const finds: C[] = (ugc.data ?? []).map((u) => ({
    handle: u.username, name: u.full_name || "", full_name: u.full_name || "", list: "H" as any, tier: "", platform: "Instagram",
    city: "", country: "", region: "", followers: u.followers, avg_views: u.median_views, engagement_rate: u.engagement_rate,
    reels_per_week: null, iranian: "", fit_line: u.bio || "", category: "", fit_score: u.ugc_score, flags: [], status: u.status,
    notes: "", bio: u.bio || "", profile_pic: null, link: `https://www.instagram.com/${u.username}/`, based_in_iran: false,
    best_reel: u.sample, top_reels: u.sample ? [u.sample] : [], last_refreshed: null, email: u.email, ugc: true,
  }));
  const moveTo = async (c: C, list: "A" | "B") => {
    await api("/shortlist", { method: "POST", body: JSON.stringify({ handle: c.handle, list, fit_line: (c.bio || "Found in our dress hashtags").slice(0, 160) }) });
    reload();
  };
  const all = [...(data ?? []).filter((c) => !c.based_in_iran), ...finds];
  const hidden = (data ?? []).filter((c) => c.based_in_iran);
  const rows = all.filter((c) => c.list === tab && (status === "all" || c.status === status)
    && (!hideFlagged || !c.flags?.length) && (!q || c.handle.includes(q.toLowerCase()) || c.name.toLowerCase().includes(q.toLowerCase())));
  const groups = tab === "A"
    ? [...REGIONS, "Other"].map((g) => [g, rows.filter((c) => (REGIONS.includes(c.region) ? c.region : "Other") === g)] as const).filter(([, r]) => r.length)
    : [["", rows] as const];

  return (
    <>
      <PageTitle title="Creators" tools={<><Toggle value={tab} onChange={setTab} options={[["A", <>Iranian <Count n={all.filter((c) => c.list === "A").length} /></>], ["B", <>Others <Count n={all.filter((c) => c.list === "B").length} /></>], ["H", <>Hashtags <Count n={finds.length} /></>]]} />
            <SearchBox value={q} onChange={setQ} placeholder="Search creators" />
            <select value={status} onChange={(e) => setStatus(e.target.value as any)} className="field" aria-label="Status">
              <option value="all">All statuses</option>{STATUSES.map((s) => <option key={s} value={s}>{s[0].toUpperCase() + s.slice(1)}</option>)}
            </select>
            <label className="flex h-9 cursor-pointer items-center gap-2 px-1 text-sm text-graphite hover:text-ink"><input type="checkbox" checked={hideFlagged} onChange={(e) => setHideFlagged(e.target.checked)} />Hide flagged</label>
            <ViewSwitch value={view} onChange={setView} /></>} action={
        <div className="flex flex-wrap items-start gap-2">
          <button onClick={() => setAdding(true)} className="btn btn-quiet">Add</button>
          <a href="/api/shortlist/export.csv" className="btn btn-quiet" title="CSV with the boss's columns">Export</a>
          <SyncButton job="ugc" label="Find new" quiet onDone={reload} />
          <SyncButton job="shortlist" label="Refresh" onDone={reload} />
        </div>}>
        List A is Iranian creators living abroad, in the boss's country order. List B is other fashion and party creators who fit the brand. Only dress reels are shown, and nobody based in Iran.
      </PageTitle>

      {adding && <AddForm tab={tab} onClose={() => setAdding(false)} onDone={() => { setAdding(false); reload(); }} />}

      {loading && !data ? <Loading /> : error ? <ErrorNote message={error} /> : !all.length ? (
        <Empty title="No creators yet">Press Add creator and enter an Instagram handle. Their profile and reels are fetched automatically.</Empty>
      ) : (
        <>
          {groups.map(([g, list]) => (
            <section key={g} className="mb-10">
              {g && <h2 className="mb-4 text-xl font-semibold">{g} <span className="font-sans text-base font-normal text-graphite">{list.length}</span></h2>}
              {view === "cards" ? (
                <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3 2xl:grid-cols-4">
                  {list.map((c) => <CreatorCard key={c.handle} c={c} onOpen={() => !c.ugc && setOpen(c)} onPlay={(j) => player.open(c.top_reels!, j)}
                    onStatus={(v) => patch(c.handle, { status: v }, c.ugc)} onMove={(l) => moveTo(c, l)} />)}
                </div>
              ) : (
              <div className="overflow-x-auto rounded-[20px] bg-white px-2 ring-1 ring-rule">
                <table className="num w-full min-w-[1100px] text-sm">
                  <thead><tr className="border-b border-rule text-left text-graphite">
                    {["Creator", "Location", "Followers", "Avg views", "Engagement", tab === "H" ? "Email" : "Iranian", tab === "H" ? "Bio" : "Why they fit", tab === "H" ? "Sample reel" : "Dress reels", tab === "H" ? "Score" : "Fit", "Status"].map((h) => <th key={h} className="px-3 py-3 text-xs font-medium">{h}</th>)}
                  </tr></thead>
                  <tbody>
                    {list.map((c) => (
                      <tr key={c.handle} onClick={() => !c.ugc && setOpen(c)} className="cursor-pointer border-b border-rule align-top transition-colors last:border-0 hover:bg-paper">
                        <td className="px-3 py-3">
                          <div className="flex items-center gap-3">
                            <div className="size-10 shrink-0 overflow-hidden rounded-full bg-rule">{c.profile_pic && <img src={c.profile_pic} alt="" className="size-full object-cover" />}</div>
                            <div className="min-w-0">
                              <a href={c.link} target="_blank" rel="noopener noreferrer" onClick={(e) => e.stopPropagation()} className="inline-flex items-center gap-1 font-semibold hover:text-wine">
                                @{c.handle}<ExternalLink className="size-3.5 text-graphite" />
                              </a>
                              <p className="max-w-[180px] truncate text-xs text-graphite">{c.full_name || c.name} · {c.platform}</p>
                              {c.flags?.length > 0 && <Flags flags={c.flags} />}
                            </div>
                          </div>
                        </td>
                        <td className="px-3 py-3">{[c.city, c.country].filter(Boolean).join(", ") || "–"}</td>
                        <td className="px-3 py-3 font-semibold">{c.followers ? fmt(c.followers) : "–"}</td>
                        <td className="px-3 py-3">{c.avg_views ? fmt(c.avg_views) : "–"}</td>
                        <td className="px-3 py-3">{c.engagement_rate != null ? `${c.engagement_rate}%` : "–"}</td>
                        {c.ugc ? <td className="px-3 py-3" onClick={(e) => e.stopPropagation()}>{c.email ? <a href={`mailto:${c.email}`} className="text-wine hover:underline">{c.email}</a> : <span className="text-graphite">–</span>}</td> :
                        <td className={`px-3 py-3 font-semibold ${c.iranian === "Yes" ? "text-good" : c.iranian === "No" ? "text-graphite" : "text-wine"}`}>{c.iranian}</td>}
                        <td className="max-w-[300px] px-3 py-3 text-graphite"><p className="line-clamp-2">{c.fit_line}</p></td>
                        <td className="px-3 py-3">
                          {c.top_reels?.length ? (
                            <div className="flex gap-1.5">
                              {c.top_reels.map((r, j) => (
                                <button key={r.id} onClick={(e) => { e.stopPropagation(); player.open(c.top_reels!, j); }}
                                  className="group relative aspect-[9/16] w-11 overflow-hidden rounded-[6px] bg-blush" aria-label={`Play reel ${j + 1} by @${c.handle}`}>
                                  {r.thumbnail && <img src={r.thumbnail} alt="" className="size-full object-cover" />}
                                  <Play className="absolute inset-0 m-auto size-4 fill-white text-white opacity-0 group-hover:opacity-100" />
                                </button>
                              ))}
                            </div>
                          ) : <span className="text-graphite">No dress reels</span>}
                        </td>
                        <td className="px-3 py-3 text-base font-semibold text-wine">{c.fit_score != null ? Math.round(c.fit_score) : "–"}</td>
                        <td className="px-3 py-3" onClick={(e) => e.stopPropagation()}>
                          {c.ugc && (
                            <div className="mb-1.5 flex gap-2 text-xs font-semibold text-wine">
                              <button onClick={() => moveTo(c, "A")} className="hover:underline">Move to A</button>
                              <button onClick={() => moveTo(c, "B")} className="hover:underline">Move to B</button>
                            </div>
                          )}
                          <select value={c.status} onChange={(e) => patch(c.handle, { status: e.target.value }, c.ugc)} aria-label={`Status for @${c.handle}`} className="field capitalize">
                            {STATUSES.map((s) => <option key={s} value={s}>{s}</option>)}
                          </select>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              )}
            </section>
          ))}
          {!rows.length && <p className="text-graphite">No creators match these filters.</p>}
          {hidden.length > 0 && <p className="mt-6 text-sm text-graphite">Hidden because their profile says they're based in Iran: {hidden.map((c) => "@" + c.handle).join(", ")}.</p>}
        </>
      )}
      {open && <Panel c={open} onClose={() => setOpen(null)} onSave={(body) => patch(open.handle, body)} />}
    </>
  );
}

function Panel({ c, onClose, onSave }: { c: C; onClose: () => void; onSave: (b: object) => void }) {
  const { data: reels } = useApi<Reel[]>(`/shortlist/${c.handle}/reels`);
  const [notes, setNotes] = useState(c.notes || "");
  const [handle, setHandle] = useState(c.handle);
  const player = usePlayer();
  return (
    <div className="fixed inset-0 z-40 flex justify-end bg-ink/30" onClick={onClose}>
      <aside onClick={(e) => e.stopPropagation()} className="player-in h-full w-full max-w-[520px] overflow-y-auto bg-white px-6 py-6 shadow-2xl">
        <div className="flex items-start justify-between gap-4">
          <div>
            <a href={c.link} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-2 text-2xl font-semibold hover:text-wine">@{c.handle}<ExternalLink className="size-4 text-graphite" /></a>
            <p className="text-sm text-graphite">{c.full_name || c.name} · {[c.city, c.country].filter(Boolean).join(", ")} · List {c.list}{c.tier ? ` · ${c.tier}` : ""}</p>
          </div>
          <button onClick={onClose} aria-label="Close" className="rounded-[10px] p-1.5 text-graphite hover:bg-paper hover:text-ink"><X className="size-5" /></button>
        </div>
        {c.handle.startsWith("needs-handle") && (
          <div className="mt-4 flex gap-2">
            <input value={handle} onChange={(e) => setHandle(e.target.value)} className="field flex-1 text-sm" aria-label="Instagram handle" />
            <button onClick={() => { onSave({ handle }); onClose(); }} className="btn btn-primary ">Save handle</button>
          </div>
        )}
        <dl className="num mt-5 grid grid-cols-3 gap-y-3 rounded-[16px] bg-paper px-4 py-4 text-sm">
          {[["Followers", c.followers ? fmt(c.followers) : "–"], ["Avg views", c.avg_views ? fmt(c.avg_views) : "–"], ["Engagement", c.engagement_rate != null ? `${c.engagement_rate}%` : "–"],
            ["Reels a week", c.reels_per_week ?? "–"], ["Iranian", c.iranian], ["Fit score", c.fit_score != null ? Math.round(c.fit_score) : "–"]].map(([k, v]) => (
            <div key={k as string}><dt className="text-graphite">{k}</dt><dd className="text-lg font-semibold">{v}</dd></div>
          ))}
        </dl>
        {c.flags?.length > 0 && <div className="mt-3"><Flags flags={c.flags} /></div>}
        {c.fit_line && <p className="mt-4 leading-relaxed"><b>Why they fit: </b>{c.fit_line}</p>}
        {c.bio && <p className="mt-3 whitespace-pre-line text-sm text-graphite">{c.bio}</p>}
        <h3 className="mb-2 mt-6 font-semibold">Latest reels</h3>
        {reels?.length ? (
          <div className="grid grid-cols-4 gap-2">
            {reels.map((r, i) => (
              <button key={r.id} onClick={() => player.open(reels, i)} className="group relative aspect-[9/16] overflow-hidden rounded-[8px] bg-blush" aria-label={`Play reel by @${c.handle}`}>
                {r.thumbnail && <img src={r.thumbnail} alt="" className="size-full object-cover" />}
                <span className="absolute inset-x-0 bottom-0 bg-ink/60 px-1 text-[11px] text-white">{fmt(r.views)} views</span>
              </button>
            ))}
          </div>
        ) : <p className="text-sm text-graphite">No reels yet. Press Refresh creators.</p>}
        <h3 className="mb-2 mt-6 font-semibold">Team notes</h3>
        <textarea value={notes} onChange={(e) => setNotes(e.target.value)} rows={4} className="field w-full text-sm" aria-label="Team notes" />
        <button onClick={() => onSave({ notes })} className="btn btn-primary mt-2 ">Save notes</button>
      </aside>
    </div>
  );
}

function AddForm({ tab, onClose, onDone }: { tab: "A" | "B" | "H"; onClose: () => void; onDone: () => void }) {
  const [f, setF] = useState({ handle: "", list: tab === "H" ? "B" : tab, country: "", fit_line: "" });
  const save = async () => {
    await api("/shortlist", { method: "POST", body: JSON.stringify(f) });
    alert(`Added @${f.handle.replace(/^@/, "")}. Their numbers and reels load in about a minute; refresh the page then.`);
    onDone();
  };
  return (
    <div className="mb-8 flex flex-wrap items-center gap-3 rounded-[16px] bg-white p-4 ring-1 ring-rule">
      <input value={f.handle} onChange={(e) => setF({ ...f, handle: e.target.value })} placeholder="@handle or Instagram link" className="field text-sm" aria-label="Handle" />
      <select value={f.list} onChange={(e) => setF({ ...f, list: e.target.value as "A" | "B" })} className="field text-sm" aria-label="List">
        <option value="A">List A: Iranian abroad</option><option value="B">List B: Other</option>
      </select>
      <input value={f.country} onChange={(e) => setF({ ...f, country: e.target.value })} placeholder="Country" className="field text-sm" aria-label="Country" />
      <input value={f.fit_line} onChange={(e) => setF({ ...f, fit_line: e.target.value })} placeholder="Why they fit (one line)" className="field min-w-[260px] flex-1 text-sm" aria-label="Why they fit" />
      <button onClick={save} disabled={!f.handle} className="btn btn-primary ">Add</button>
      <button onClick={onClose} className="btn text-graphite hover:text-ink">Cancel</button>
    </div>
  );
}

const Count = ({ n }: { n: number }) => <span className="num text-xs text-graphite">{n}</span>;

function Flags({ flags }: { flags: string[] }) {
  return <div className="mt-1 flex flex-wrap gap-1">{flags.map((f) => <span key={f} className="rounded-[6px] bg-[#fbeae6] px-1.5 py-0.5 text-[11px] font-medium text-bad">{f}</span>)}</div>;
}

function CreatorCard({ c, onOpen, onPlay, onStatus, onMove }: { c: C; onOpen: () => void; onPlay: (j: number) => void; onStatus: (v: string) => void; onMove: (l: "A" | "B") => void }) {
  const stop = (e: React.SyntheticEvent) => e.stopPropagation();
  const reels = c.top_reels ?? [];
  return (
    <article onClick={onOpen} className={`flex flex-col rounded-[16px] bg-white p-4 ring-1 ring-rule transition-shadow hover:shadow-[0_6px_20px_-8px_rgba(36,20,43,.18)] ${c.ugc ? "" : "cursor-pointer"}`}>
      <header className="flex items-start gap-3">
        <div className="size-12 shrink-0 overflow-hidden rounded-full bg-blush">{c.profile_pic && <img src={c.profile_pic} alt="" className="size-full object-cover" />}</div>
        <div className="min-w-0 flex-1">
          <a href={c.link} target="_blank" rel="noopener noreferrer" onClick={stop} className="inline-flex max-w-full items-center gap-1 font-semibold hover:text-wine">
            <span className="truncate">@{c.handle}</span><ExternalLink className="size-3.5 shrink-0 text-graphite" />
          </a>
          <p className="truncate text-xs text-graphite">{[c.full_name || c.name, [c.city, c.country].filter(Boolean).join(", ")].filter(Boolean).join(", ")}</p>
        </div>
        {c.fit_score != null && <span className="num font-[family-name:var(--font-display)] text-2xl font-semibold leading-none text-wine" title={c.ugc ? "Score" : "Fit score out of 100"}>{Math.round(c.fit_score)}</span>}
      </header>

      <dl className="num mt-4 grid grid-cols-3 gap-2 text-center">
        {[["Followers", c.followers ? fmt(c.followers) : "–"], ["Avg views", c.avg_views ? fmt(c.avg_views) : "–"], ["Engagement", c.engagement_rate != null ? `${c.engagement_rate}%` : "–"]].map(([k, v]) => (
          <div key={k} className="flex flex-col-reverse rounded-[10px] bg-paper py-2"><dt className="text-[11px] text-graphite">{k}</dt><dd className="font-semibold">{v}</dd></div>
        ))}
      </dl>

      {reels.length > 0 ? (
        <div className="mt-4 grid grid-cols-3 gap-2">
          {reels.slice(0, 3).map((r, j) => (
            <button key={r.id} onClick={(e) => { stop(e); onPlay(j); }} className="group relative aspect-[9/16] overflow-hidden rounded-[10px] bg-blush" aria-label={`Play reel ${j + 1} by @${c.handle}`}>
              {r.thumbnail && <img src={r.thumbnail} alt="" loading="lazy" className="size-full object-cover" />}
              <span className="num absolute inset-x-0 bottom-0 bg-gradient-to-t from-ink/70 to-transparent px-1.5 pb-1 pt-4 text-left text-[11px] font-medium text-white">{fmt(r.views)}</span>
              <Play className="absolute inset-0 m-auto size-5 fill-white text-white opacity-0 transition-opacity group-hover:opacity-100" />
            </button>
          ))}
        </div>
      ) : <p className="mt-4 rounded-[10px] bg-paper py-6 text-center text-sm text-graphite">No dress reels yet</p>}

      {c.fit_line && <p className="mt-3 line-clamp-2 text-sm text-graphite">{c.fit_line}</p>}
      {c.flags?.length > 0 && <Flags flags={c.flags} />}

      <footer className="mt-auto flex items-center gap-2 pt-4" onClick={stop}>
        {!c.ugc && c.iranian && <span className={`rounded-[6px] px-2 py-0.5 text-xs font-medium ${c.iranian === "Yes" ? "bg-champagne text-ink" : c.iranian === "No" ? "bg-paper text-graphite" : "bg-blush text-wine-dark"}`}>Iranian: {c.iranian}</span>}
        {c.ugc && <><button onClick={() => onMove("A")} className="text-xs font-semibold text-wine hover:underline">Move to A</button><button onClick={() => onMove("B")} className="text-xs font-semibold text-wine hover:underline">Move to B</button></>}
        <select value={c.status} onChange={(e) => onStatus(e.target.value)} aria-label={`Status for @${c.handle}`} className="field ml-auto h-8 capitalize">
          {STATUSES.map((s) => <option key={s} value={s}>{s}</option>)}
        </select>
      </footer>
    </article>
  );
}
