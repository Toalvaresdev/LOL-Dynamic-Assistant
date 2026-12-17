import React from "react";
import { Flame, Swords } from "lucide-react";

const TAG_STYLES = {
  Curación: "border-emerald-500/40 bg-emerald-500/10 text-emerald-300",
  AD: "border-orange-500/40 bg-orange-500/10 text-orange-300",
  AP: "border-sky-500/40 bg-sky-500/10 text-sky-300",
  Tanque: "border-yellow-500/40 bg-yellow-500/10 text-yellow-300",
  CC: "border-purple-500/40 bg-purple-500/10 text-purple-300",
};

export default function EnemyRoster({ enemies, compact }) {
  if (!enemies || enemies.length === 0) return null;

  return (
    <section className="rounded-2xl border border-hud-border bg-hud-panel/90 p-4 shadow-lg">
      <div className="mb-3 flex items-center justify-between">
        <div className="flex items-center gap-2">
          <Swords className="h-4 w-4 text-rose-400" />
          <h2 className="text-xs font-bold uppercase tracking-wider text-slate-200">
            Amenazas por Campeón
          </h2>
        </div>
        <span className="text-[11px] text-slate-500">Ordenado por peligro</span>
      </div>

      <div className="space-y-2">
        {enemies.map((enemy, idx) => {
          const isFed = enemy.feed_factor >= 1.3;
          return (
            <div
              key={`${enemy.champion_id}-${idx}`}
              className={`flex items-center justify-between gap-2.5 rounded-xl border px-3 py-2 transition ${
                isFed
                  ? "border-rose-500/35 bg-rose-500/[0.06]"
                  : "border-hud-border/80 bg-hud-card/70"
              }`}
            >
              {/* Champion Portrait + KDA */}
              <div className="flex min-w-0 items-center gap-2.5">
                <div className="relative shrink-0">
                  <img
                    src={enemy.champion_icon_url}
                    alt={enemy.champion_name}
                    className={`h-9 w-9 rounded-lg border object-cover ${
                      isFed ? "border-rose-400" : "border-slate-700"
                    }`}
                  />
                  <span className="absolute -bottom-1 -right-1 rounded bg-obsidian px-1 font-mono text-[9px] font-bold text-slate-300">
                    {enemy.level}
                  </span>
                </div>

                <div className="min-w-0">
                  <div className="flex items-center gap-1.5">
                    <span className="truncate text-sm font-bold text-white">
                      {enemy.champion_name}
                    </span>
                    {isFed && (
                      <span className="inline-flex shrink-0 items-center gap-0.5 rounded bg-rose-500/20 px-1.5 py-0.5 text-[9px] font-extrabold uppercase tracking-wide text-rose-300">
                        <Flame className="h-2.5 w-2.5" />
                        Feed
                      </span>
                    )}
                  </div>
                  <div className="flex flex-wrap items-center gap-1.5 text-[11px]">
                    <span className="font-mono font-semibold text-slate-300">
                      {enemy.scores.kills}/{enemy.scores.deaths}/{enemy.scores.assists}
                    </span>
                    {enemy.primary_threats?.map((tag) => (
                      <span
                        key={tag}
                        className={`rounded border px-1.5 py-0 text-[9px] font-bold ${
                          TAG_STYLES[tag] || "border-slate-700 text-slate-300"
                        }`}
                      >
                        {tag}
                      </span>
                    ))}
                  </div>
                </div>
              </div>

              {/* Live Items & Threat Score */}
              <div className="flex shrink-0 items-center gap-2.5">
                {!compact && enemy.items?.length > 0 && (
                  <div className="hidden items-center gap-1 sm:flex">
                    {enemy.items.slice(0, 4).map((item, itemIdx) => (
                      <img
                        key={`${item.item_id}-${itemIdx}`}
                        src={item.icon_url}
                        alt={item.name}
                        title={item.name}
                        className="h-6 w-6 rounded border border-slate-700 object-cover"
                      />
                    ))}
                  </div>
                )}

                <div className="text-right">
                  <div className="font-mono text-xs font-extrabold text-slate-100">
                    {enemy.threat_score.toFixed(1)}
                  </div>
                  <div className="text-[9px] font-semibold uppercase text-slate-500">
                    x{enemy.feed_factor.toFixed(2)}
                  </div>
                </div>
              </div>
            </div>
          );
        })}
      </div>
    </section>
  );
}
