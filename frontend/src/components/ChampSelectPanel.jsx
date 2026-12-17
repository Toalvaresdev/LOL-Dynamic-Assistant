import React, { useEffect, useState } from "react";
import {
  Ban,
  CheckCircle2,
  Coins,
  Download,
  Sparkles,
  Swords,
  AlertCircle,
  Zap,
  Star,
  Crosshair,
} from "lucide-react";
import { ARCHETYPE_DISPLAY, applyRunesToClient } from "../api";
import BuildRoadmapCard from "./BuildRoadmapCard";
import MatchupGuideCard from "./MatchupGuideCard";

const TIER_STYLES = {
  S: "bg-hextech-gold text-obsidian",
  A: "bg-hextech-cyan/25 text-hextech-cyan border border-hextech-cyan/50",
  B: "bg-slate-800 text-slate-300",
};

function DamageSplitBar({ title, split }) {
  if (!split) return null;
  return (
    <div className="space-y-1">
      <div className="flex items-center justify-between text-[10px] font-bold uppercase tracking-wider text-slate-400">
        <span>{title}</span>
        <span className="font-mono text-slate-300">
          {split.ad_pct}% AD · {split.ap_pct}% AP
        </span>
      </div>
      <div className="flex h-2.5 w-full overflow-hidden rounded-full bg-obsidian">
        <div
          className="bg-rose-500/85 transition-all"
          style={{ width: `${split.ad_pct}%` }}
          title={`AD ${split.ad_pct}%`}
        />
        <div
          className="bg-sky-400/85 transition-all"
          style={{ width: `${split.ap_pct}%` }}
          title={`AP ${split.ap_pct}%`}
        />
        <div
          className="bg-slate-600/80 transition-all"
          style={{ width: `${split.other_pct}%` }}
          title={`Utilidad/Otro ${split.other_pct}%`}
        />
      </div>
    </div>
  );
}

export default function ChampSelectPanel({ phase, draft }) {
  const [importState, setImportState] = useState({ loading: false, status: null, message: "" });
  const [selectedRuneIdx, setSelectedRuneIdx] = useState(0);

  const lockedChampId = draft?.session?.my_champion_id || 0;
  useEffect(() => {
    setSelectedRuneIdx(0);
    setImportState({ loading: false, status: null, message: "" });
  }, [lockedChampId]);

  if (!draft) return null;

  const runeOptions =
    draft.rune_options?.length > 0
      ? draft.rune_options
      : draft.rune_page
        ? [draft.rune_page]
        : [];
  const activeRunePage = runeOptions[selectedRuneIdx] || runeOptions[0] || null;

  const handleImportRunes = async () => {
    if (!activeRunePage) return;
    setImportState({ loading: true, status: null, message: "" });
    try {
      const result = await applyRunesToClient(activeRunePage);
      setImportState({
        loading: false,
        status: result.ok ? "success" : "error",
        message: result.message || (result.ok ? "Runas importadas." : "No se pudieron importar."),
      });
    } catch {
      setImportState({
        loading: false,
        status: "error",
        message: "Error de conexión con el backend.",
      });
    }
  };

  // SUB-STATE 0 & A: CHAMP_SELECT_BAN + CHAMP_SELECT_PICK (Blitz-style Layout)
  if (
    phase === "CHAMP_SELECT_BAN" ||
    phase === "CHAMP_SELECT_PICK" ||
    draft.substate === "BAN" ||
    draft.substate === "PICK"
  ) {
    const isBanPhase = phase === "CHAMP_SELECT_BAN" || draft.substate === "BAN";
    return (
      <section className="space-y-4">
        {/* BAN PHASE RECOMMENDATIONS */}
        {draft.ban_recommendations?.length > 0 && (
          <div
            className={`space-y-3 rounded-2xl border p-4 shadow-lg ${
              isBanPhase
                ? "border-rose-500/55 bg-gradient-to-b from-rose-500/[0.11] to-hud-panel"
                : "border-hud-border bg-hud-panel/80"
            }`}
          >
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <Ban className="h-4 w-4 text-rose-400" />
                <h2 className="text-xs font-extrabold uppercase tracking-wider text-rose-300">
                  {isBanPhase ? "Fase de Bloqueo · Top 3 Bans Recomendados" : "Bans Sugeridos"}
                </h2>
              </div>
              {draft.session?.my_pick_intent_name && (
                <span className="rounded-full border border-rose-500/35 bg-rose-500/15 px-2.5 py-0.5 text-[11px] font-bold text-rose-200">
                  Protegiendo tu hover: {draft.session.my_pick_intent_name}
                </span>
              )}
            </div>

            <div className="grid grid-cols-1 gap-3 lg:grid-cols-3">
              {draft.ban_recommendations.map((ban) => (
                <article
                  key={`ban-${ban.champion_id}`}
                  className="flex items-start gap-3 rounded-xl border border-rose-500/30 bg-obsidian/80 p-3"
                >
                  <div className="relative shrink-0">
                    <img
                      src={ban.icon_url}
                      alt={ban.champion_name}
                      className="h-12 w-12 rounded-xl border-2 border-rose-500/70 object-cover"
                    />
                    <span className="absolute -left-1.5 -top-1.5 rounded bg-rose-500 px-1.5 py-0.5 font-mono text-[9px] font-black text-white">
                      BAN #{ban.rank}
                    </span>
                  </div>
                  <div className="min-w-0">
                    <h3 className="text-sm font-extrabold text-white">{ban.champion_name}</h3>
                    <p className="mt-0.5 text-xs text-slate-300">{ban.reason}</p>
                  </div>
                </article>
              ))}
            </div>
          </div>
        )}

        {/* MAIN BLITZ-STYLE DRAFT GRID: Left Counters Sidebar + Right Favorites & Top 6 Suggestions */}
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
          {/* LEFT SIDEBAR: Matchup Counters against Enemy Lane Opponent */}
          {draft.matchup_counters?.length > 0 && (
            <aside className="rounded-2xl border border-hud-border bg-hud-panel/95 p-4 shadow-lg lg:col-span-4">
              <div className="mb-3 flex items-center gap-2 border-b border-hud-border/80 pb-2.5">
                {draft.lane_opponent_icon_url ? (
                  <img
                    src={draft.lane_opponent_icon_url}
                    alt={draft.lane_opponent_name}
                    className="h-7 w-7 rounded-lg border border-rose-500/60 object-cover"
                  />
                ) : (
                  <Crosshair className="h-4 w-4 text-rose-400" />
                )}
                <div className="min-w-0">
                  <h3 className="truncate text-xs font-extrabold uppercase tracking-wider text-white">
                    Counters de {draft.lane_opponent_name}
                  </h3>
                  <p className="text-[10px] text-slate-400">
                    Mejores picks contra el rival visible
                  </p>
                </div>
              </div>

              <div className="space-y-1.5">
                {draft.matchup_counters.map((c) => (
                  <div
                    key={c.champion_id}
                    className="flex items-center justify-between gap-2 rounded-xl border border-hud-border/80 bg-obsidian/75 px-2.5 py-1.5"
                  >
                    <div className="flex min-w-0 items-center gap-2">
                      <img
                        src={c.icon_url}
                        alt={c.champion_name}
                        className="h-8 w-8 shrink-0 rounded-lg border border-slate-700 object-cover"
                      />
                      <div className="min-w-0">
                        <div className="flex items-center gap-1">
                          <span className="truncate text-xs font-bold text-white">
                            {c.champion_name}
                          </span>
                          {c.is_favorite && (
                            <Star className="h-3 w-3 shrink-0 fill-hextech-gold text-hextech-gold" />
                          )}
                        </div>
                        <p className="truncate text-[10px] text-slate-400" title={c.reason}>
                          {c.reason}
                        </p>
                      </div>
                    </div>

                    <span
                      className={`shrink-0 rounded px-1.5 py-0.5 font-mono text-[10px] font-black ${
                        TIER_STYLES[c.tier] || TIER_STYLES.A
                      }`}
                    >
                      {c.tier}
                    </span>
                  </div>
                ))}
              </div>
            </aside>
          )}

          {/* RIGHT MAIN AREA: Favorite Picks + Top 6 Personalized Suggestions */}
          <div
            className={`space-y-4 ${
              draft.matchup_counters?.length > 0 ? "lg:col-span-8" : "lg:col-span-12"
            }`}
          >
            {/* Favorite Picks Strip */}
            {draft.favorite_picks?.length > 0 && (
              <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-hud-border bg-hud-panel/90 px-4 py-3">
                <div>
                  <div className="flex items-center gap-1.5 text-xs font-extrabold text-hextech-goldLight">
                    <Star className="h-3.5 w-3.5 fill-hextech-gold text-hextech-gold" />
                    Tus Picks Favoritos (Historial Reciente)
                  </div>
                  <p className="text-[11px] text-slate-400">
                    Priorizados automáticamente cuando encajan contra el rival
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  {draft.favorite_picks.map((fav) => (
                    <div
                      key={fav.champion_id}
                      title={`${fav.champion_name}: ${fav.games} partidas (${fav.winrate}% WR · ${fav.avg_kda} KDA)`}
                      className="relative"
                    >
                      <img
                        src={fav.champion_icon_url}
                        alt={fav.champion_name}
                        className="h-10 w-10 rounded-xl border-2 border-hextech-gold/60 object-cover transition hover:scale-110"
                      />
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Draft Needs Banner */}
            <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-hextech-gold/35 bg-hud-panel/90 px-4 py-3">
              <div className="flex items-center gap-2">
                <Swords className="h-4 w-4 text-hextech-gold" />
                <span className="text-xs font-extrabold uppercase tracking-wider text-hextech-goldLight">
                  Sugerencias de Pick · Línea: {draft.session?.assigned_position?.toUpperCase()}
                </span>
              </div>
              <div className="flex flex-wrap items-center gap-1.5">
                {draft.team_needs?.map((need) => (
                  <span
                    key={need}
                    className="rounded-full border border-hextech-cyan/40 bg-hextech-cyan/10 px-2.5 py-0.5 text-[11px] font-bold text-hextech-cyan"
                  >
                    {need}
                  </span>
                ))}
              </div>
            </div>

            {/* Top 6 Personalized Pick Suggestions Grid */}
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-3">
              {draft.pick_recommendations?.map((pick) => {
                const archMeta = ARCHETYPE_DISPLAY[pick.archetype] || {
                  label: pick.archetype,
                  badge: "border-slate-700 bg-slate-800 text-slate-300",
                };
                return (
                  <article
                    key={pick.champion_id}
                    className={`rounded-2xl border p-3.5 shadow-lg ${
                      pick.rank === 1
                        ? "border-hextech-gold/55 bg-gradient-to-b from-hextech-gold/[0.09] to-hud-panel shadow-hextech"
                        : "border-hud-border bg-hud-panel/95"
                    }`}
                  >
                    <div className="flex items-center justify-between">
                      <span
                        className={`rounded-md px-2 py-0.5 font-mono text-[10px] font-extrabold ${
                          pick.rank === 1
                            ? "bg-hextech-gold text-obsidian"
                            : "bg-slate-800 text-slate-300"
                        }`}
                      >
                        #{pick.rank} SUGERENCIA
                      </span>
                      <span
                        className={`rounded border px-1.5 py-0.5 font-mono text-[9px] font-bold ${archMeta.badge}`}
                      >
                        {archMeta.short || archMeta.label}
                      </span>
                    </div>

                    <div className="mt-2.5 flex items-center gap-2.5">
                      <img
                        src={pick.icon_url}
                        alt={pick.champion_name}
                        className="h-12 w-12 rounded-xl border-2 border-hextech-gold/70 object-cover"
                      />
                      <div className="min-w-0">
                        <h3 className="truncate text-sm font-extrabold text-white">
                          {pick.champion_name}
                        </h3>
                        <div className="mt-1 flex flex-wrap gap-1">
                          {pick.comp_tags?.slice(0, 3).map((tag) => (
                            <span
                              key={tag}
                              className="rounded bg-slate-800 px-1.5 py-0.5 font-mono text-[9px] font-bold text-slate-300"
                            >
                              {tag}
                            </span>
                          ))}
                        </div>
                      </div>
                    </div>

                    <div className="mt-2.5 rounded-xl border border-hud-border bg-obsidian/80 px-2.5 py-2 text-[11px] leading-snug text-slate-200">
                      {pick.reason}
                    </div>
                  </article>
                );
              })}
            </div>
          </div>
        </div>

        {/* BOTTOM TEAM DAMAGE SPLIT BAR (Your Team vs Enemy Team) */}
        <div className="grid grid-cols-1 gap-4 rounded-2xl border border-hud-border bg-hud-panel/90 p-3.5 md:grid-cols-2">
          <DamageSplitBar title="Daño de tu Equipo" split={draft.ally_damage_split} />
          <DamageSplitBar title="Daño del Equipo Enemigo" split={draft.enemy_damage_split} />
        </div>
      </section>
    );
  }

  // SUB-STATE B: CHAMP_SELECT_LOCKED (Reactive Runes + Playstyle Selector + Full Build Roadmap!)
  const runePage = activeRunePage;
  const starter = draft.starter_plan;

  return (
    <section className="space-y-4">
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
        {/* Reactive Runes Panel */}
        {runePage && (
          <div className="rounded-2xl border border-hud-border bg-hud-panel/95 p-4 shadow-lg lg:col-span-7">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-hud-border pb-3">
              <div className="flex items-center gap-2.5">
                {draft.session?.my_champion_icon_url && (
                  <img
                    src={draft.session.my_champion_icon_url}
                    alt={draft.session.my_champion_name}
                    className="h-10 w-10 rounded-xl border border-hextech-gold/60 object-cover"
                  />
                )}
                <div>
                  <h2 className="text-sm font-extrabold text-hextech-goldLight">
                    Runas Reactivas · {draft.session?.my_champion_name}
                  </h2>
                  <p className="text-[11px] text-hextech-cyan">{runePage.adaptation_note}</p>
                </div>
              </div>

              <button
                type="button"
                onClick={handleImportRunes}
                disabled={importState.loading}
                className="inline-flex items-center gap-1.5 rounded-xl border border-emerald-400/50 bg-emerald-500/20 px-3.5 py-2 text-xs font-extrabold text-emerald-300 transition hover:bg-emerald-500/30 disabled:opacity-60"
              >
                <Download className="h-3.5 w-3.5" />
                {importState.loading ? "Importando..." : "Importar Runas al Cliente"}
              </button>
            </div>

            {/* Playstyle Rune Option Selector (e.g. Electrocutar / Toque / Conquistador) */}
            {runeOptions.length > 1 && (
              <div className="mt-3 grid grid-cols-1 gap-2 sm:grid-cols-3">
                {runeOptions.map((opt, idx) => {
                  const selected = idx === selectedRuneIdx;
                  return (
                    <button
                      key={`${opt.keystone.id}-${idx}`}
                      type="button"
                      onClick={() => {
                        setSelectedRuneIdx(idx);
                        setImportState({ loading: false, status: null, message: "" });
                      }}
                      className={`flex items-center gap-2 rounded-xl border px-2.5 py-2 text-left transition ${
                        selected
                          ? "border-hextech-gold bg-hextech-gold/15 shadow-hextech"
                          : "border-hud-border bg-obsidian/70 hover:border-slate-600"
                      }`}
                    >
                      <img
                        src={opt.keystone.icon_url}
                        alt={opt.keystone.name}
                        className="h-8 w-8 shrink-0 rounded-full border border-slate-700 bg-obsidian"
                      />
                      <div className="min-w-0 leading-tight">
                        <div className="flex items-center gap-1">
                          <span className="truncate text-[11px] font-extrabold text-white">
                            {opt.keystone.name}
                          </span>
                        </div>
                        <div className="mt-0.5 flex flex-wrap items-center gap-1">
                          <span className="truncate text-[9px] font-semibold text-slate-400">
                            {opt.playstyle_label}
                          </span>
                          {opt.win_rate != null && (
                            <span className="rounded bg-emerald-500/20 px-1 py-0.5 font-mono text-[8px] font-extrabold text-emerald-300">
                              {opt.win_rate.toFixed(1)}%
                              {opt.matches_count
                                ? ` · ${
                                    opt.matches_count >= 1000
                                      ? `${(opt.matches_count / 1000).toFixed(1)}k`
                                      : opt.matches_count
                                  }`
                                : ""}
                            </span>
                          )}
                          {opt.recommended_for_match && (
                            <span className="shrink-0 rounded bg-emerald-500/20 px-1 py-0 text-[8px] font-extrabold text-emerald-300">
                              ★ MATCH
                            </span>
                          )}
                        </div>
                      </div>
                    </button>
                  );
                })}
              </div>
            )}

            {runePage.matchup_reason && (
              <div className="mt-2.5 rounded-lg border border-hud-border/80 bg-obsidian/60 px-3 py-1.5 text-[11px] text-slate-300">
                <span className="font-bold text-hextech-goldLight">Por qué esta página: </span>
                {runePage.matchup_reason}
              </div>
            )}

            {importState.status && (
              <div
                className={`mt-3 flex items-center gap-2 rounded-xl border px-3 py-2 text-xs font-semibold ${
                  importState.status === "success"
                    ? "border-emerald-500/40 bg-emerald-500/10 text-emerald-300"
                    : "border-amber-500/40 bg-amber-500/10 text-amber-300"
                }`}
              >
                {importState.status === "success" ? (
                  <CheckCircle2 className="h-4 w-4 shrink-0" />
                ) : (
                  <AlertCircle className="h-4 w-4 shrink-0" />
                )}
                <span>{importState.message}</span>
              </div>
            )}

            <div className="mt-4 grid grid-cols-1 gap-4 sm:grid-cols-2">
              <div className="rounded-xl border border-hud-border bg-obsidian/70 p-3">
                <div className="mb-2.5 flex items-center gap-2 text-xs font-bold text-hextech-goldLight">
                  <img src={runePage.primary_tree_icon} alt={runePage.primary_tree_name} className="h-5 w-5" />
                  <span>{runePage.primary_tree_name}</span>
                </div>
                <div className="flex items-center gap-2.5 rounded-lg border border-hextech-gold/30 bg-hextech-gold/10 p-2">
                  <img src={runePage.keystone.icon_url} alt={runePage.keystone.name} className="h-10 w-10" />
                  <div>
                    <div className="text-[10px] font-bold uppercase text-hextech-gold">Keystone</div>
                    <div className="text-xs font-extrabold text-white">{runePage.keystone.name}</div>
                  </div>
                </div>
                <div className="mt-2.5 space-y-1.5">
                  {runePage.primary_runes.map((r) => (
                    <div key={r.id} className="flex items-center gap-2 text-xs text-slate-200">
                      <img src={r.icon_url} alt={r.name} className="h-6 w-6 rounded-full border border-slate-700" />
                      <span>{r.name}</span>
                    </div>
                  ))}
                </div>
              </div>

              <div className="flex flex-col justify-between gap-3 rounded-xl border border-hud-border bg-obsidian/70 p-3">
                <div>
                  <div className="mb-2.5 flex items-center gap-2 text-xs font-bold text-slate-200">
                    <img src={runePage.sub_tree_icon} alt={runePage.sub_tree_name} className="h-5 w-5" />
                    <span>{runePage.sub_tree_name}</span>
                  </div>
                  <div className="space-y-1.5">
                    {runePage.secondary_runes.map((r) => (
                      <div key={r.id} className="flex items-center gap-2 text-xs text-slate-200">
                        <img src={r.icon_url} alt={r.name} className="h-6 w-6 rounded-full border border-slate-700" />
                        <span>{r.name}</span>
                      </div>
                    ))}
                  </div>
                </div>

                <div className="border-t border-hud-border pt-2.5">
                  <div className="mb-1.5 text-[10px] font-bold uppercase tracking-wider text-slate-400">
                    Fragmentos (Shards)
                  </div>
                  <div className="space-y-1">
                    {runePage.shards.map((sh, i) => (
                      <div key={`${sh.id}-${i}`} className="flex items-center gap-2 text-[11px] text-slate-300">
                        <img src={sh.icon_url} alt={sh.name} className="h-5 w-5 rounded-full bg-slate-900 p-0.5" />
                        <span>{sh.name}</span>
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            </div>
          </div>
        )}

        {/* Right Column: Summoner Spells + Starter Items (500g) & Lv.1 Skill */}
        <div className="space-y-4 lg:col-span-5">
          {draft.summoner_spells?.length > 0 && (
            <div className="rounded-2xl border border-hud-border bg-hud-panel/95 p-4 shadow-lg">
              <div className="mb-2.5 flex items-center gap-2 text-xs font-extrabold uppercase tracking-wider text-slate-200">
                <Zap className="h-4 w-4 text-hextech-cyan" />
                Hechizos de Invocador
              </div>
              <div className="flex items-center gap-3">
                {draft.summoner_spells.map((sp) => (
                  <div
                    key={sp.id}
                    className="flex items-center gap-2 rounded-xl border border-hud-border bg-obsidian/80 px-3 py-2"
                  >
                    <img src={sp.icon_url} alt={sp.name} className="h-8 w-8 rounded-lg border border-slate-700" />
                    <span className="text-xs font-bold text-white">{sp.name}</span>
                  </div>
                ))}
              </div>
              <p className="mt-2 text-xs text-slate-400">{draft.summoner_note}</p>
            </div>
          )}

          {starter && (
            <div className="rounded-2xl border border-hextech-gold/40 bg-hud-panel/95 p-4 shadow-lg">
              <div className="mb-3 flex items-center justify-between">
                <span className="inline-flex items-center gap-1.5 text-xs font-extrabold uppercase tracking-wider text-hextech-goldLight">
                  <Sparkles className="h-4 w-4 text-hextech-gold" />
                  Arranque (Min 0:00)
                </span>
                <span className="inline-flex items-center gap-1 font-mono text-xs font-bold text-hextech-gold">
                  <Coins className="h-3.5 w-3.5" />
                  {starter.total_cost}g
                </span>
              </div>

              <div className="flex flex-wrap gap-2">
                {starter.items.map((item, idx) => (
                  <div
                    key={`${item.item_id}-${idx}`}
                    className="flex items-center gap-2 rounded-xl border border-hud-border bg-obsidian/80 px-2.5 py-1.5"
                  >
                    <img src={item.icon_url} alt={item.name} className="h-9 w-9 rounded-lg border border-slate-700" />
                    <div className="text-xs">
                      <div className="font-bold text-white">
                        {item.count > 1 ? `${item.count}× ` : ""}
                        {item.name}
                      </div>
                      <div className="font-mono text-[10px] text-hextech-gold">{item.cost * item.count}g</div>
                    </div>
                  </div>
                ))}
              </div>
              <p className="mt-2 text-xs text-slate-400">{starter.note}</p>

              <div className="mt-3.5 flex items-center gap-3 rounded-xl border border-hextech-cyan/35 bg-hextech-cyan/[0.08] p-3">
                <div className="relative shrink-0">
                  <img
                    src={starter.level_one_skill.icon_url}
                    alt={starter.level_one_skill.spell_name}
                    className="h-12 w-12 rounded-xl border-2 border-hextech-cyan object-cover"
                  />
                  <span className="absolute -bottom-1.5 -right-1.5 flex h-6 w-6 items-center justify-center rounded-md bg-hextech-cyan font-mono text-xs font-black text-slate-950 shadow">
                    {starter.level_one_skill.key}
                  </span>
                </div>
                <div className="min-w-0">
                  <div className="text-[10px] font-extrabold uppercase tracking-wider text-hextech-cyan">
                    Subir en Nivel 1 ({starter.level_one_skill.key})
                  </div>
                  <div className="text-sm font-bold text-white">{starter.level_one_skill.spell_name}</div>
                  <p className="mt-0.5 text-xs text-slate-300">{starter.level_one_skill.note}</p>
                </div>
              </div>
            </div>
          )}
        </div>
      </div>

      {/* 1v1 MATCHUP TACTICAL GUIDE ("Cómo jugarle a Sylas") */}
      {draft.matchup_guide && <MatchupGuideCard guide={draft.matchup_guide} compact={false} />}

      {/* FULL BUILD ROADMAP + SITUATIONAL + SKILL ORDER 1-18 */}
      {draft.build_roadmap && <BuildRoadmapCard roadmap={draft.build_roadmap} compact={false} />}
    </section>
  );
}
