import { useState } from "react";
import { api, ago, useApi } from "../api";
import { ErrorNote, Loading, PageTitle, Section, SyncButton } from "../components/ui";

const STEPS: [string, string, string][] = [
  ["own_reels", "Our Instagram reels", "Every TDO reel with reach, saves, shares and watch time"],
  ["own_ads", "Our Meta ads", "Last 90 days: spend, return, and how many viewers stopped and stayed"],
  ["competitors", "Competitor reels", "Latest reels from every tracked competitor. Uses Apify credits"],
  ["hashtags", "Hashtag reels", "Reels from the hashtags below. Uses Apify credits"],
  ["ugc", "UGC creators", "Scores creators found in hashtag reels. Uses Apify credits"],
  ["analyze", "Reel analysis", "Claude notes the opening, format and why it works, for our reels and the top breakouts"],
  ["brief", "Content brief", "Compares us with the niche and writes reel ideas"],
];

export default function Setup() {
  const status = useApi<any>("/status");
  const tags = useApi<string[]>("/hashtags");
  const [meta, setMeta] = useState<any>(null);
  const [checking, setChecking] = useState(false);
  const [tagText, setTagText] = useState<string | null>(null);

  const checkMeta = async () => { setChecking(true); try { setMeta(await api("/meta/check")); } finally { setChecking(false); } };
  const saveTags = async () => {
    await api("/hashtags", { method: "PUT", body: JSON.stringify((tagText ?? "").split(/[\s,]+/)) });
    setTagText(null); tags.reload();
  };

  if (status.loading && !status.data) return <Loading />;
  if (status.error) return <ErrorNote message={`The backend isn't running. Start it with "python run.py" in the backend folder. (${status.error})`} />;
  const k = status.data.keys;

  return (
    <>
      <PageTitle title="Data and connections" action={<SyncButton job="all" label="Update all data" onDone={status.reload} />}>
        Keys live in backend/.env on this computer. Update all data runs every step below in order and takes 15 to 30 minutes.
      </PageTitle>

      <div className="grid gap-x-14 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.2fr)]">
        <div>
          <Section title="Connections">
            <ul className="divide-y divide-rule text-sm">
              <Key ok={k.meta && k.meta_ad_account} label="Meta: our Instagram and ads" fix="Add META_ADS_ACCESS_TOKEN and META_ADS_ACCOUNT_ID" />
              <Key ok={k.apify} label="Apify: competitors, hashtags, creators" fix="Add APIFY_TOKEN" />
              <Key ok={k.ai} label={`Claude: analysis and briefs${k.ai_provider ? ` (${k.ai_provider})` : ""}`} fix="Sign in to Claude Code on this computer, or add ANTHROPIC_API_KEY" />
            </ul>
            <button onClick={checkMeta} disabled={checking || !k.meta} className="btn btn-quiet mt-4 ">
              {checking ? "Checking" : "Check Meta access"}
            </button>
            {meta && (
              <div className="mt-4 border-l-2 border-rule pl-3 text-sm leading-relaxed">
                {meta.error ? <p className="text-bad">{meta.error}</p> : <>
                  <p className={`font-semibold ${meta.ok ? "text-good" : "text-bad"}`}>{meta.ok ? "Instagram and ads can be read." : "Instagram can't be read yet."}</p>
                  {meta.ig_account && <p>@{meta.ig_account.username}, {meta.ig_account.followers_count?.toLocaleString()} followers</p>}
                  <p className="text-graphite">Ads access {meta.has_ads ? "yes" : "no"}. {meta.expires_at ? `Token expires ${new Date(meta.expires_at * 1000).toLocaleDateString()}.` : "Token doesn't expire."}</p>
                  {meta.missing_for_instagram?.length > 0 && <p className="text-bad">Add these permissions in Business Manager: {meta.missing_for_instagram.join(", ")}</p>}
                </>}
              </div>
            )}
          </Section>

          <Section title="Hashtags we watch" link={tagText === null
            ? <button onClick={() => setTagText((tags.data ?? []).join(", "))} className="text-sm font-semibold text-wine">Edit</button>
            : <button onClick={saveTags} className="text-sm font-semibold text-good">Save hashtags</button>}>
            {tagText === null
              ? <p className="flex flex-wrap gap-x-3 gap-y-1 leading-loose">{(tags.data ?? []).map((t) => <span key={t} className="whitespace-nowrap">#{t}</span>)}</p>
              : <textarea value={tagText} onChange={(e) => setTagText(e.target.value)} rows={5} className="field w-full text-sm" aria-label="Hashtags, separated by commas" />}
            <p className="mt-3 text-xs text-graphite">Change these with the season. Prom runs January to April, homecoming August to October, and holiday parties November and December.</p>
          </Section>
        </div>

        <Section title="Update one step at a time">
          <ol className="divide-y divide-rule">
            {STEPS.map(([job, label, desc], i) => {
              const last = status.data.last_jobs[job];
              return (
                <li key={job} className="grid gap-3 py-4 sm:grid-cols-[2rem_1fr_auto] sm:items-start">
                  <span className="num font-semibold text-graphite">{i + 1}</span>
                  <div className="max-w-[56ch]">
                    <p className="font-semibold">{label}</p>
                    <p className="text-sm text-graphite">{desc}</p>
                    {last && <p className={`mt-1 text-xs ${last.status === "failed" ? "text-bad" : "text-graphite"}`}>
                      {last.status === "running" ? "Running now" : `${ago(last.finished_at || last.started_at)}: ${last.message}`}</p>}
                  </div>
                  <SyncButton job={job} label="Run" quiet onDone={status.reload} />
                </li>
              );
            })}
          </ol>
        </Section>
      </div>
    </>
  );
}

function Key({ ok, label, fix }: { ok: boolean; label: string; fix: string }) {
  return (
    <li className="py-3">
      <p className="font-semibold"><span className={ok ? "text-good" : "text-bad"}>{ok ? "Connected" : "Missing"}</span> · {label}</p>
      {!ok && <p className="text-xs text-graphite">{fix} in backend/.env, then restart the backend.</p>}
    </li>
  );
}
