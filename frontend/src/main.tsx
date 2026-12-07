import React from "react";
import ReactDOM from "react-dom/client";
import { BrowserRouter, Link, Navigate, NavLink, Route, Routes } from "react-router-dom";
import "./index.css";
import { useApi } from "./api";
import { PlayerProvider } from "./components/ui";
import Overview from "./pages/Overview";
import OurContent from "./pages/OurContent";
import Trends from "./pages/Trends";
import Music from "./pages/Music";
import Creators from "./pages/Creators";
import Competitors from "./pages/Competitors";
import CompetitorPage from "./pages/CompetitorPage";
import BriefPage from "./pages/Brief";
import Setup from "./pages/Setup";

const NAV = [
  ["/", "This week"], ["/brief", "Brief"], ["/trends", "Trending"], ["/music", "Music"],
  ["/creators", "Creators"], ["/competitors", "Competitors"], ["/ours", "Our content"],
] as const;

function UpdatedAt() {
  const { data } = useApi<any>("/overview");
  const t = data?.last_sync ? new Date(data.last_sync) : null;
  const label = t ? `Updated ${t.toLocaleDateString("en-US", { month: "short", day: "numeric" })}` : "Not updated yet";
  return (
    <NavLink to="/setup" title="Data and connections"
      className={({ isActive }) => `shrink-0 text-sm transition-colors ${isActive ? "text-ink underline decoration-wine decoration-2 underline-offset-[6px]" : "text-graphite hover:text-ink"}`}>
      {label}
    </NavLink>
  );
}

const linkCls = ({ isActive }: { isActive: boolean }) =>
  `flex h-9 items-center rounded-[8px] px-3 text-[14px] transition-colors ${isActive ? "bg-blush font-medium text-wine-dark" : "text-graphite hover:bg-paper hover:text-ink"}`;

function App() {
  return (
    <PlayerProvider>
      {/* top header: brand and data status */}
      <header className="sticky top-0 z-40 flex h-16 items-center gap-6 border-b border-rule bg-white px-4 sm:px-6">
        <Link to="/" className="shrink-0 leading-tight lg:w-[144px]">
          <span className="block font-[family-name:var(--font-display)] text-[17px] font-semibold tracking-tight text-ink">Reel Studio</span>
          <span className="block text-[11px] text-graphite">The Dress Outlet</span>
        </Link>
        <h1 id="page-head" className="min-w-0 flex-1 truncate text-[18px] font-semibold" />
      </header>
      {/* sidebar: page navigation (desktop) */}
      <aside className="fixed bottom-0 left-0 top-16 z-30 hidden w-[192px] border-r border-rule bg-white px-3 py-5 lg:block">
        <nav className="flex flex-col gap-0.5">
          {NAV.map(([to, label]) => <NavLink key={to} to={to} end={to === "/"} className={linkCls}>{label}</NavLink>)}
          <div className="my-3 border-t border-rule" />
          <NavLink to="/setup" className={linkCls}>Setup</NavLink>
        </nav>
      </aside>
      {/* phones and tablets: tabs under the header */}
      <nav className="scroll-row sticky top-16 z-30 flex gap-1 overflow-x-auto border-b border-rule bg-white px-3 py-2 lg:hidden">
        {NAV.map(([to, label]) => <NavLink key={to} to={to} end={to === "/"} className={(x) => linkCls(x) + " shrink-0"}>{label}</NavLink>)}
      </nav>
      <main className="px-4 py-8 sm:px-8 lg:ml-[192px] lg:px-8"><div className="mx-auto max-w-[1400px]">
        <Routes>
          <Route path="/" element={<Overview />} />
          <Route path="/brief" element={<BriefPage />} />
          <Route path="/ours" element={<OurContent />} />
          <Route path="/trends" element={<Trends />} />
          <Route path="/music" element={<Music />} />
          <Route path="/creators" element={<Creators />} />
          <Route path="/shortlist" element={<Navigate to="/creators" replace />} />
          <Route path="/competitors" element={<Competitors />} />
          <Route path="/competitors/:id" element={<CompetitorPage />} />
          <Route path="/setup" element={<Setup />} />
        </Routes>
      </div></main>
    </PlayerProvider>
  );
}

ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode><BrowserRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}><App /></BrowserRouter></React.StrictMode>,
);
