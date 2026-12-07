import { Link } from "react-router-dom";
import { fmt, useApi, type Reel } from "../api";
import { Empty, ErrorNote, Loading, PageTitle, ReelSheet, Section, SyncButton, usePlayer } from "../components/ui";

function weekOf() {
  const d = new Date();
  d.setDate(d.getDate() - ((d.getDay() + 6) % 7)); // Monday
  return d.toLocaleDateString("en-US", { month: "long", day: "numeric" });
}

function CreatorsToContact() {
  const { data } = useApi<any[]>("/shortlist");
  const top = (data ?? []).filter((c) => c.list === "A" && c.status === "new" && !c.based_in_iran && !c.handle.startsWith("needs-handle")).slice(0, 3);
  if (!top.length) return null;
  return (
    <Section title="Creators to contact" link={<Link to="/creators" className="text-sm font-semibold text-wine">All creators</Link>}>
      <ul className="grid gap-4 sm:grid-cols-3">
        {top.map((c) => (
          <li key={c.handle} className="flex items-center gap-3">
            <div className="size-14 shrink-0 overflow-hidden rounded-full bg-champagne ring-2 ring-champagne ring-offset-2 ring-offset-paper">{c.profile_pic && <img src={c.profile_pic} alt="" className="size-full object-cover" />}</div>
            <div className="min-w-0">
              <a href={c.link} target="_blank" rel="noopener noreferrer" className="font-semibold hover:text-wine">@{c.handle}</a>
              <p className="num truncate text-sm text-graphite">{[c.country, c.followers ? `${fmt(c.followers)} followers` : "", c.engagement_rate != null ? `${c.engagement_rate}% ER` : ""].filter(Boolean).join(" · ")}</p>
            </div>
          </li>
        ))}
      </ul>
    </Section>
  );
}

export default function Overview() {
  const { data, error, loading, reload } = useApi<any>("/overview");
  const { open } = usePlayer();
  if (loading && !data) return <Loading />;
  if (error) return <ErrorNote message={`The backend isn't running. Start it with "python run.py" in the backend folder. (${error})`} />;
  const k = data.kpis;

  if (!k.own_reels && !k.trend_reels) {
    return (
      <Empty title="Nothing to show yet" action={<SyncButton job="all" label="Update data" onDone={reload} />}>
        Update data pulls our reels and ads from Meta, and competitor and hashtag reels from Apify. The first run takes 15 to 30 minutes.
      </Empty>
    );
  }

  const gapReels: Reel[] = data.breakouts.slice(0, 3);
  const weekLine = data.own_week.length
    ? `We posted ${data.own_week.length} reel${data.own_week.length > 1 ? "s" : ""} ${data.own_week_label}, with a median of ${fmt(data.own_week_median)} views.`
    : `We haven't posted a reel this week. Our reels average ${fmt(k.own_avg_views)} views.`;

  return (
    <>
      <PageTitle title="This week">Week of {weekOf()}</PageTitle>
      <header className="mb-10">
        <h2 className="max-w-[44ch] text-[26px] font-semibold leading-[1.2] sm:text-[32px]">
          {weekLine} {data.niche_median ? `Breakout dress reels got ${fmt(data.niche_median)}.` : ""}
        </h2>
        {data.brief_headline && <p className="mt-2 max-w-[90ch] text-[13.5px] leading-relaxed text-graphite">{data.brief_headline}</p>}
      </header>

      <Section title="Breaking out in dresses" link={<Link to="/trends" className="text-sm font-semibold text-wine">All trending reels</Link>}>
        {data.breakouts.length ? <ReelSheet reels={data.breakouts} row /> : <p className="text-graphite">No breakouts yet.</p>}
      </Section>

      {data.gaps.length > 0 && (
        <Section title="Three things to change this week" link={<Link to="/brief" className="text-sm font-semibold text-wine">Full brief</Link>}>
          <ol className="divide-y divide-rule rounded-[20px] bg-white px-6 ring-1 ring-rule">
            {data.gaps.map((g: any, i: number) => (
              <li key={i} className="grid gap-4 py-5 md:grid-cols-[2.5rem_1fr_auto] md:items-start">
                <span className="num font-[family-name:var(--font-display)] text-xl font-semibold text-graphite">{i + 1}</span>
                <div>
                  <p className="text-[17px] font-semibold">{g.fix || g.issue}</p>
                  <p className="mt-1 text-sm text-graphite">{g.evidence}</p>
                </div>
                {i === 0 && gapReels.length > 0 && (
                  <div className="flex gap-2">
                    {gapReels.map((r, j) => (
                      <button key={r.id} onClick={() => open(gapReels, j)} className="aspect-[9/16] w-16 overflow-hidden rounded-[10px] bg-blush" aria-label={`Play example reel by @${r.owner}`}>
                        {r.thumbnail && <img src={r.thumbnail} alt="" className="size-full object-cover" />}
                      </button>
                    ))}
                  </div>
                )}
              </li>
            ))}
          </ol>
        </Section>
      )}

      <CreatorsToContact />

      <div className="grid gap-x-12 lg:grid-cols-[minmax(0,1.6fr)_minmax(0,1fr)]">
        <Section title={data.own_week.length ? "Our reels this week" : "Our best recent reels"} link={<Link to="/ours" className="text-sm font-semibold text-wine">All our content</Link>}>
          <ReelSheet reels={data.own_week.length ? data.own_week : data.top_own} row />
        </Section>
        <Section title="Sounds to use" link={<Link to="/music" className="text-sm font-semibold text-wine">All music</Link>}>
          {data.audio.length ? (
            <ol className="divide-y divide-rule">
              {data.audio.map((a: any, i: number) => (
                <li key={a.audio_id} className="flex items-baseline gap-3 py-2.5">
                  <span className="num w-5 text-sm font-semibold text-graphite">{i + 1}</span>
                  <span className="min-w-0 flex-1 truncate"><b>{a.title}</b> <span className="text-graphite">{a.artist}</span></span>
                  <span className="num shrink-0 text-sm text-graphite">{a.recent} reel{a.recent === 1 ? "" : "s"}</span>
                </li>
              ))}
            </ol>
          ) : <p className="text-graphite">No trending sounds yet.</p>}
        </Section>
      </div>

      <dl className="num grid grid-cols-2 gap-6 rounded-[20px] bg-white px-8 py-7 text-sm ring-1 ring-rule sm:grid-cols-4">
        <div><dt className="text-graphite">Our reels tracked</dt><dd className="mt-1 font-[family-name:var(--font-display)] text-2xl font-semibold">{fmt(k.own_reels)}</dd></div>
        <div><dt className="text-graphite">Competitors watched</dt><dd className="mt-1 font-[family-name:var(--font-display)] text-2xl font-semibold">{k.competitors_tracked}</dd></div>
        <div><dt className="text-graphite">Ad return, last 90 days</dt><dd className="mt-1 font-[family-name:var(--font-display)] text-2xl font-semibold">{k.ad_roas_90d ? `${k.ad_roas_90d}× on $${fmt(k.ad_spend_90d)}` : "–"}</dd></div>
        <div><dt className="text-graphite">Creators found</dt><dd className="mt-1 font-[family-name:var(--font-display)] text-2xl font-semibold">{k.ugc_creators}</dd></div>
      </dl>
    </>
  );
}
