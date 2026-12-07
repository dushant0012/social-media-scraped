import { useEffect, useRef, useState } from "react";
import { Loader2, Pause, Play } from "lucide-react";
import { fmt, useApi } from "../api";
import { Empty, ErrorNote, Loading, PageTitle, Toggle } from "../components/ui";

type Days = "7" | "15";

export default function Music() {
  const [days, setDays] = useState<Days>("15");
  const [region, setRegion] = useState<"us" | "iran" | "arab">("us");
  const { data, error, loading } = useApi<any[]>(`/trends/audio?days=${days}&region=${region}`);
  // audio only: play the sound from the most-viewed reel that uses it, streamed (nothing saved)
  const audio = useRef<HTMLAudioElement | null>(null);
  const [playing, setPlaying] = useState<string | null>(null);
  const [buffering, setBuffering] = useState(false);
  const [failed, setFailed] = useState<string | null>(null);
  useEffect(() => () => audio.current?.pause(), []);
  useEffect(() => { audio.current?.pause(); setPlaying(null); }, [region, days]);
  const toggle = (a: any) => {
    const ids: string[] = a.examples.map((e: any) => e.id);
    if (!ids.length) return;
    if (playing === a.audio_id) { audio.current?.pause(); setPlaying(null); return; }
    audio.current?.pause();
    setFailed(null); setBuffering(true); setPlaying(a.audio_id);
    // try each reel that uses this sound until one still plays (CDN links expire)
    const tryAt = (i: number) => {
      if (i >= ids.length) { setPlaying(null); setBuffering(false); setFailed(a.audio_id); return; }
      const el = new Audio(`/api/reels/${ids[i]}/stream`);
      el.onwaiting = () => setBuffering(true);
      el.onplaying = () => setBuffering(false);
      el.onended = () => setPlaying(null);
      el.onerror = () => { if (audio.current === el) tryAt(i + 1); };
      audio.current = el;
      el.play().catch(() => {});
    };
    tryAt(0);
  };

  return (
    <>
      <PageTitle title="Trending music" tools={<><Toggle value={region} onChange={setRegion} options={[["us", "US"], ["iran", "Iran"], ["arab", "Arab"]]} /><Toggle value={days} onChange={setDays} options={[["7", "7 days"], ["15", "15 days"]]} /></>}>
        {region === "arab" ? "The sounds used most in Arab dress reels, from the Arabic hashtags we track." : region === "iran" ? "The sounds used most in Iran reels, from the Iran creators and Persian hashtags we track." : "The sounds used most in dress reels, counted across competitor and hashtag reels."} Original audio isn't counted. Growth compares with the period before.
      </PageTitle>
      {loading && !data ? <Loading /> : error ? <ErrorNote message={error} /> : !data?.length ? (
        <Empty title="No sounds yet">Sounds come from scraped reels. Scrape competitors or hashtags on the Trending page.</Empty>
      ) : (
        <ol className="divide-y divide-rule overflow-hidden rounded-[20px] bg-white ring-1 ring-rule">
          {data.map((a, i) => {
            return (
              <li key={a.audio_id} className={`grid items-center gap-4 px-5 py-3.5 transition-colors sm:grid-cols-[auto_2.5rem_1fr_auto] ${playing === a.audio_id ? "bg-blush" : ""}`}>
                <span className="num order-2 font-[family-name:var(--font-display)] text-xl font-semibold text-graphite">{i + 1}</span>
                <div className="order-3 min-w-0">
                  <p className="truncate text-[17px] font-semibold">{a.title}</p>
                  <p className="truncate text-sm text-graphite">{a.artist || "Unknown artist"}{failed === a.audio_id && <span className="text-bad"> · Can't play right now, try after the next sync</span>}</p>
                </div>
                <p className="num order-4 text-sm text-graphite">
                  <b className="text-ink">{a.recent}</b> reel{a.recent === 1 ? "" : "s"}  ·  <b className="text-ink">{a.accounts}</b> account{a.accounts === 1 ? "" : "s"} · <b className="text-ink">{fmt(a.total_views)}</b> views
                  {a.growth > 0 && <span className="ml-2 font-semibold text-good">+{a.growth}%</span>}
                </p>
                <div className="order-1 flex items-center gap-2">
                  
                  <button onClick={() => toggle(a)} disabled={!a.examples.length}
                    className={`flex size-11 items-center justify-center rounded-full border ${playing === a.audio_id ? "border-wine bg-wine text-white" : "border-transparent bg-ink text-white hover:bg-wine"} disabled:opacity-40`}
                    aria-label={playing === a.audio_id ? `Pause ${a.title}` : `Play ${a.title}`}>
                    {playing === a.audio_id ? (buffering ? <Loader2 className="size-4 animate-spin" /> : <Pause className="size-4 fill-current" />) : <Play className="ml-0.5 size-4 fill-current" />}
                  </button>
                </div>
              </li>
            );
          })}
        </ol>
      )}
    </>
  );
}
