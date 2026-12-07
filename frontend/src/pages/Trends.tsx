import { useState } from "react";
import { useApi, type Reel } from "../api";
import { Empty, ErrorNote, Loading, PageTitle, ReelSheet, SyncButton, Toggle } from "../components/ui";

type Src = "" | "competitor:retail" | "competitor:wholesale" | "hashtag" | "iran" | "arab";
type Sort = "outlier" | "views" | "recent";
type Days = "7" | "15";

export default function Trends() {
  const [src, setSrc] = useState<Src>("");
  const [sort, setSort] = useState<Sort>("outlier");
  const [days, setDays] = useState<Days>("15");
  const [kind, setKind] = useState<"" | "creators" | "hashtags">("");
  const [plat, setPlat] = useState<"" | "instagram" | "tiktok" | "pinterest">("");
  const [source, segment] = src.split(":");
  const region = src === "iran" || src === "arab";
  const iran = region; // Iran and Arab tabs work the same way
  const q = new URLSearchParams({ sort, days });
  if (source) q.set("source", source);
  if (segment) q.set("segment", segment);
  if (plat && !region) q.set("platform", plat);
  const tt = plat === "tiktok";
  if (iran) { q.set("niche_only", "false"); if (kind) q.set("kind", kind); } // Iran reels are kept out of the US niche set
  const { data, error, loading, reload } = useApi<Reel[]>(`/trends/reels?${q}`);

  return (
    <>
      <PageTitle title="Trending reels"
        tools={<>{!iran && <Toggle value={plat} onChange={setPlat} options={[["", "All"], ["instagram", "Instagram"], ["tiktok", "TikTok"], ["pinterest", "Pinterest"]]} />}
        <Toggle value={src} onChange={setSrc} options={[["", "Everything"], ["competitor:retail", "Retail"], ["competitor:wholesale", "Wholesale"], ["hashtag", "Hashtags"], ...(plat === "tiktok" ? [] : [["iran", "Iran"], ["arab", "Arab"]] as [Src, string][])]} />
        {iran && <Toggle value={kind} onChange={setKind} options={[["", src === "arab" ? "All Arab" : "All Iran"], ["creators", "Creators"], ["hashtags", "Hashtags"]]} />}
          <select value={sort} onChange={(e) => setSort(e.target.value as any)} className="field" aria-label="Sort">
            <option value="outlier">Biggest breakout</option><option value="views">Most views</option><option value="recent">Newest</option>
          </select>
          <select value={days} onChange={(e) => setDays(e.target.value as any)} className="field" aria-label="Period">
            <option value="7">Last 7 days</option><option value="15">Last 15 days</option>
          </select></>}
        action={plat === "pinterest" ? <SyncButton job="pinterest" label="Sync Pinterest" onDone={reload} /> : tt ? <SyncButton job="tiktok_brave" label="Sync TikTok (Brave)" onDone={reload} />
          : <div className="flex gap-3"><SyncButton job="competitors" label="Scrape competitors" quiet onDone={reload} />{iran
          ? <SyncButton job={src} label={src === "arab" ? "Scrape Arab reels" : "Scrape Iran reels"} onDone={reload} />
          : <SyncButton job="hashtags" label="Scrape hashtags" onDone={reload} />}</div>}>
        Dress reels and TikToks from the last 15 days, from competitors and our hashtags. Anything that isn't a dress is hidden. The number on each card compares a video with that account's usual views, which is the clearest sign a format is working.
      </PageTitle>
      {src === "arab" && <p className="-mt-4 mb-6 text-sm text-graphite">Reels only, from Arabic dress hashtags such as #فساتين_سهرة, #فستان_سهرة and #فساتين_زفاف. Dresses only. Shown here only and kept out of our US breakouts, music and brief.</p>}
      {src === "iran" && <p className="-mt-4 mb-6 text-sm text-graphite">Reels only, from the Iran creators we track (edit them in Competitors → Iran) and Persian dress hashtags such as #لباس_مجلسی and #لباس_شب. Breakout numbers work for tracked creators; hashtag reels are best sorted by views. They're shown here only and don't count towards our US breakouts, music or brief.</p>}
      {loading && !data ? <Loading /> : error ? <ErrorNote message={error} /> : !data?.length
        ? <Empty title="No reels for these filters">{iran ? `Press Scrape ${src === "arab" ? "Arab" : "Iran"} reels to fetch them.` : "Try a longer period, or scrape competitors and hashtags."} Each scrape takes a few minutes and uses Apify credits.</Empty>
        : <ReelSheet reels={data} />}
    </>
  );
}
