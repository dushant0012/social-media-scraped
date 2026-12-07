import { useCallback, useEffect, useState } from "react";

export async function api<T = any>(path: string, init?: RequestInit): Promise<T> {
  const r = await fetch(`/api${path}`, { headers: { "Content-Type": "application/json" }, ...init });
  if (!r.ok) {
    const body = await r.json().catch(() => ({}));
    throw new Error(body.detail || `Request failed (${r.status})`);
  }
  return r.json();
}

export function useApi<T = any>(path: string | null) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const load = useCallback(() => {
    if (!path) return;
    setLoading(true);
    api<T>(path).then((d) => { setData(d); setError(null); }).catch((e) => setError(e.message)).finally(() => setLoading(false));
  }, [path]);
  useEffect(load, [load]);
  return { data, error, loading, reload: load };
}

export type Reel = {
  id: string; source: string; owner: string; url: string; caption: string; hashtags: string[];
  thumbnail: string | null; posted_at: string | null; duration_s: number | null; views: number; likes: number;
  comments: number; shares: number; saves: number; reach: number; avg_watch_s: number | null;
  audio_title: string | null; audio_artist: string | null; audio_original: boolean; paid_partnership: boolean;
  score: number; outlier: number; tier: "top" | "bottom" | null; analysis: Record<string, string> | null;
  hashtag: string | null; media_type: "video" | "image" | "carousel"; images: string[]; platform?: "instagram" | "tiktok" | "pinterest";
};

export const fmt = (n: number | null | undefined) => {
  if (n == null) return "–";
  if (n >= 1_000_000) return `${(n / 1_000_000).toFixed(1)}M`;
  if (n >= 10_000) return `${Math.round(n / 1000)}K`;
  if (n >= 1000) return `${(n / 1000).toFixed(1)}K`;
  return `${Math.round(n)}`;
};

export const ago = (iso: string | null) => {
  if (!iso) return "";
  const d = (Date.now() - new Date(iso).getTime()) / 86400000;
  if (d < 1) return "today";
  if (d < 2) return "yesterday";
  if (d < 30) return `${Math.floor(d)} days ago`;
  return new Date(iso).toLocaleDateString("en-US", { month: "short", day: "numeric" });
};
