import { useState } from "react";
import { ago, useApi, type Reel } from "../api";
import { Empty, ErrorNote, Loading, PageTitle, ReelSheet, Section, SyncButton, usePlayer } from "../components/ui";

export default function BriefPage() {
  const { open } = usePlayer();
  const list = useApi<any[]>("/briefs");
  const [id, setId] = useState<number | null>(null);
  const { data: b, error, loading, reload } = useApi<any>(id ? `/briefs/${id}` : "/brief");
  const refresh = () => { setId(null); reload(); list.reload(); };

  if (loading && !b) return <Loading />;
  if (error) return <ErrorNote message={error} />;

  const date = b && new Date(b.created_at).toLocaleDateString("en-US", { weekday: "long", month: "long", day: "numeric" });

  return (
    <>
      <PageTitle title="This week's brief" action={<>
        <SyncButton job="brief" label="Write a new brief" onDone={refresh} />
        {list.data && list.data.length > 1 && (
          <select value={id ?? ""} onChange={(e) => setId(e.target.value ? Number(e.target.value) : null)} className="field" aria-label="Earlier briefs">
            <option value="">Latest brief</option>
            {list.data.map((x) => <option key={x.id} value={x.id}>{ago(x.created_at)}</option>)}
          </select>
        )}</>}>{b ? `Content brief for ${date}` : "Content brief"}</PageTitle>
      <header className="mb-10 border-b border-rule pb-8">
        {b?.headline && (
          <p className="rounded-[16px] bg-white px-5 py-4 text-[17px] font-medium leading-relaxed ring-1 ring-rule">{b.headline}</p>
        )}
        {b?.reels?.length > 0 && (
          <div className="mt-8">
            <p className="mb-3 text-sm font-semibold text-graphite">Reels this brief is based on (click to play)</p>
            <ReelSheet reels={b.reels as Reel[]} row />
          </div>
        )}
      </header>

      {!b ? (
        <Empty title="No brief yet">The brief compares our reels with what's trending and suggests the next reels to make. Sync data and run AI analysis in Setup first, so it has something to work from.</Empty>
      ) : (
        <>
          <div className="mb-14 grid gap-x-14 gap-y-10 lg:grid-cols-2">
            {b.working?.length > 0 && (
              <div>
                <h2 className="mb-4 border-b border-rule pb-2 text-lg font-semibold">What's working for us</h2>
                <ul className="space-y-3 leading-relaxed">{b.working.map((w: string, i: number) => <li key={i} className="border-l-2 border-good pl-3">{w}</li>)}</ul>
              </div>
            )}
            {b.gaps?.length > 0 && (
              <div>
                <h2 className="mb-4 border-b border-rule pb-2 text-lg font-semibold">Where we fall behind</h2>
                <ul className="space-y-4 leading-relaxed">
                  {b.gaps.map((g: any, i: number) => (
                    <li key={i} className="border-l-2 border-wine pl-3">
                      <p className="font-semibold">{g.issue}</p>
                      {g.evidence && <p className="text-sm text-graphite">{g.evidence}</p>}
                      {g.fix && <p className="mt-1 text-sm"><b>Fix:</b> {g.fix}</p>}
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </div>

          {b.reel_ideas?.length > 0 && (
            <Section title={`Reels to make next (${b.reel_ideas.length})`}>
              <div className="grid gap-x-10 gap-y-12 md:grid-cols-2">
                {b.reel_ideas.map((r: any, i: number) => {
                  const pool: Reel[] = b.reels ?? [];
                  const txt = (r.based_on || "").toLowerCase().replace(/[^a-z0-9_.]/g, "");
                  // new briefs name the reel ids; older ones only name the account, so match on that
                  let ex = pool.filter((x) => r.example_ids?.includes(x.id));
                  if (!ex.length) ex = pool.filter((x) => x.owner && txt.includes(x.owner.replace(/[^a-z0-9_.]/g, ""))).sort((a, c) => c.views - a.views);
                  if (!ex.length && /\bour\b/i.test(r.based_on || "")) ex = pool.filter((x) => x.source === "own");
                  ex = ex.slice(0, 2);
                  return (
                  <article key={i} className="border-t-2 border-ink pt-4">
                    <div className="flex items-baseline justify-between gap-3">
                      <h3 className="text-xl font-semibold">{r.title}</h3>
                      <span className="shrink-0 text-xs font-semibold text-graphite">{[r.format, r.dress_category].filter(Boolean).join(" · ")}</span>
                    </div>
                    <p className="mt-4 text-xs font-semibold text-wine">First 3 seconds</p>
                    <p className="mt-1 text-[19px] font-semibold leading-snug">{r.hook}</p>
                    {r.shot_list?.length > 0 && (
                      <ol className="mt-4 list-decimal space-y-1 pl-5 text-sm leading-relaxed">{r.shot_list.map((s: string, j: number) => <li key={j}>{s}</li>)}</ol>
                    )}
                    <dl className="mt-4 space-y-1 text-sm">
                      {r.audio && <div><dt className="inline text-graphite">Sound: </dt><dd className="inline font-semibold">{r.audio}</dd></div>}
                      {r.caption && <div><dt className="inline text-graphite">Caption: </dt><dd className="inline">{r.caption}</dd></div>}
                      {r.hashtags?.length > 0 && <div className="text-graphite">{r.hashtags.map((h: string) => `#${h.replace(/^#/, "")}`).join(" ")}</div>}
                    </dl>
                    {r.based_on && <p className="mt-3 text-xs text-graphite">Based on: {r.based_on}</p>}
                    {ex.length > 0 && (
                      <div className="mt-3 flex gap-2">
                        {ex.map((x, j) => (
                          <button key={x.id} onClick={() => open(ex, j)} className="relative aspect-[9/16] w-20 overflow-hidden rounded-[10px] bg-blush" aria-label={`Play reel by @${x.owner}`}>
                            {x.thumbnail && <img src={x.thumbnail} alt="" className="size-full object-cover" />}
                            <span className="absolute inset-x-0 bottom-0 truncate bg-ink/70 px-1 py-0.5 text-[10px] text-white">▶ @{x.owner}</span>
                          </button>
                        ))}
                      </div>
                    )}
                  </article>
                  );
                })}
              </div>
            </Section>
          )}

          <div className="grid gap-x-14 gap-y-10 lg:grid-cols-3">
            {b.audio_picks?.length > 0 && (
              <div>
                <h2 className="mb-3 border-b border-rule pb-2 text-lg font-semibold">Sounds this week</h2>
                <ul className="space-y-3 text-sm">{b.audio_picks.map((a: any, i: number) => <li key={i}><b>{a.title}</b>{a.artist ? `, ${a.artist}` : ""}<p className="text-graphite">{a.why}</p></li>)}</ul>
              </div>
            )}
            {b.ugc_picks?.length > 0 && (
              <div>
                <h2 className="mb-3 border-b border-rule pb-2 text-lg font-semibold">Creators to contact</h2>
                <ul className="space-y-3 text-sm">{b.ugc_picks.map((u: any, i: number) => <li key={i}><b>@{u.username}</b><p className="text-graphite">{u.why}</p></li>)}</ul>
              </div>
            )}
            {b.ads_insight && (
              <div>
                <h2 className="mb-3 border-b border-rule pb-2 text-lg font-semibold">What our ads tell us</h2>
                <p className="text-sm leading-relaxed">{b.ads_insight}</p>
              </div>
            )}
          </div>
        </>
      )}
    </>
  );
}
