import React, { useCallback, useEffect, useRef, useState } from "react";
import { fetchRecommendations } from "./api";
import {
  exitOverlayApp,
  getWindowClickThrough,
  isTauriRuntime,
  listenClickThroughChanges,
  openWebDashboard,
  resizeOverlayWindow,
  setWindowClickThrough,
} from "./tauriBridge";
import HeaderBar from "./components/HeaderBar";
import MockControls from "./components/MockControls";
import ThreatRadar from "./components/ThreatRadar";
import EnemyRoster from "./components/EnemyRoster";
import RecommendationCards from "./components/RecommendationCards";
import WaitingState from "./components/WaitingState";
import OverlayHUD from "./components/OverlayHUD";
import ChampSelectPanel from "./components/ChampSelectPanel";
import MatchAnalysisCard from "./components/MatchAnalysisCard";
import LobbyHub from "./components/LobbyHub";
import BuildRoadmapCard from "./components/BuildRoadmapCard";
import LiveTelemetryBar from "./components/LiveTelemetryBar";
import EnemySpellTracker from "./components/EnemySpellTracker";
import MatchupGuideCard from "./components/MatchupGuideCard";
import SettingsModal from "./components/SettingsModal";
import { makeSpellTimerKey, playAlertTone } from "./utils/liveTrackers";

const POLL_INTERVAL_MS = 2000;

const DEFAULT_SCENARIO_GOLD = {
  jinx_vs_heal: 1350,
  kaisa_ap_hybrid: 1250,
  lulu_support: 950,
  ahri_vs_tanks: 2150,
  darius_vs_ap_cc: 1650,
};

const ROLE_DEFAULT_CHAMP = {
  top: "Darius",
  jungle: "Amumu",
  middle: "Naafiri",
  bottom: "Jinx",
  utility: "Lulu",
};

export default function App() {
  const isTauri = isTauriRuntime();

  const [mode, setMode] = useState("live");
  const [mockPhase, setMockPhase] = useState("in_game");
  const [draftRole, setDraftRole] = useState("middle");
  const [scenario, setScenario] = useState("jinx_vs_heal");
  const [mockGold, setMockGold] = useState(DEFAULT_SCENARIO_GOLD.jinx_vs_heal);
  const [compact, setCompact] = useState(false);
  const [hudPreview, setHudPreview] = useState(false);
  const [clickThrough, setClickThrough] = useState(false);
  const [settingsOpen, setSettingsOpen] = useState(false);

  const [data, setData] = useState(null);
  const [backendError, setBackendError] = useState(false);
  const [lastUpdated, setLastUpdated] = useState(null);

  // Enemy Summoner Spell timers & Audio Alert state (shared across Dashboard + Overlay HUD)
  const [spellTimers, setSpellTimers] = useState({});
  const [nowMs, setNowMs] = useState(() => Date.now());
  const [soundEnabled, setSoundEnabled] = useState(true);
  const alertedObjectivesRef = useRef(new Set());
  const prevGameTimeRef = useRef(0);

  const clickThroughRef = useRef(clickThrough);
  clickThroughRef.current = clickThrough;

  useEffect(() => {
    if (!isTauri) {
      document.body.classList.add("web-backdrop");
    } else {
      document.body.classList.remove("web-backdrop");
    }
    return () => {
      document.body.classList.remove("web-backdrop");
    };
  }, [isTauri]);

  // Block native WebView2 right-click context menu ("Atrás / Actualizar / Inspeccionar") in Overlay HUD
  useEffect(() => {
    if (!isTauri && !hudPreview) return undefined;
    const blockContextMenu = (e) => {
      e.preventDefault();
      e.stopPropagation();
      return false;
    };
    window.addEventListener("contextmenu", blockContextMenu, { capture: true });
    return () => {
      window.removeEventListener("contextmenu", blockContextMenu, { capture: true });
    };
  }, [isTauri, hudPreview]);

  const handleToggleClickThrough = useCallback(async () => {
    const next = !clickThroughRef.current;
    setClickThrough(next);
    await setWindowClickThrough(next);
  }, []);

  // Sync click-through state with native Rust global hotkeys (Alt+B, F8, Alt+H)
  useEffect(() => {
    if (!isTauri) return undefined;
    let unlisten = null;
    getWindowClickThrough().then((current) => setClickThrough(current));
    listenClickThroughChanges((nextState) => {
      setClickThrough(nextState);
    }).then((fn) => {
      unlisten = fn;
    });
    return () => {
      if (typeof unlisten === "function") unlisten();
    };
  }, [isTauri]);

  const loadData = useCallback(async () => {
    try {
      const payload = await fetchRecommendations({
        mode,
        mockPhase,
        scenario,
        gold: mode === "mock" ? mockGold : null,
        draftRole,
        draftChampion: ROLE_DEFAULT_CHAMP[draftRole] || "Ahri",
      });
      setData(payload);
      setBackendError(false);
      setLastUpdated(new Date());
    } catch {
      setBackendError(true);
    }
  }, [mode, mockPhase, scenario, mockGold, draftRole]);

  useEffect(() => {
    loadData();
    const timer = setInterval(loadData, POLL_INTERVAL_MS);
    return () => clearInterval(timer);
  }, [loadData]);

  const phase = data?.phase || "IDLE";
  const isWaitingPill = mode === "live" && (backendError || phase === "IDLE");

  // 1-second live tick when any enemy spell countdown is active
  useEffect(() => {
    const keys = Object.keys(spellTimers);
    if (keys.length === 0) return undefined;
    const id = setInterval(() => {
      const now = Date.now();
      setNowMs(now);
      setSpellTimers((prev) => {
        let changed = false;
        const next = {};
        for (const [k, entry] of Object.entries(prev)) {
          if (entry.expiresAtMs > now) {
            next[k] = entry;
          } else {
            changed = true;
            if (soundEnabled) playAlertTone("spell_up");
          }
        }
        return changed ? next : prev;
      });
    }, 1000);
    return () => clearInterval(id);
  }, [spellTimers, soundEnabled]);

  // Reset tracked spell timers & objective alert history when a brand-new match starts
  useEffect(() => {
    const gt = Number(data?.game_time || 0);
    if (phase !== "IN_GAME" || (prevGameTimeRef.current > 60 && gt < 30)) {
      if (Object.keys(spellTimers).length > 0) setSpellTimers({});
      alertedObjectivesRef.current.clear();
    }
    prevGameTimeRef.current = gt;
  }, [phase, data?.game_time]);

  // Trigger subtle audio chime once per objective threshold (<= 45s SOON or UP)
  useEffect(() => {
    if (!soundEnabled || phase !== "IN_GAME" || !data?.live_telemetry?.objectives) return;
    for (const obj of data.live_telemetry.objectives) {
      if (obj.status === "SOON" && obj.seconds_until_spawn <= 45) {
        const key = `${obj.key}:SOON:${Math.floor((data.game_time || 0) / 180)}`;
        if (!alertedObjectivesRef.current.has(key)) {
          alertedObjectivesRef.current.add(key);
          playAlertTone("objective_soon");
        }
      } else if (obj.status === "UP") {
        const key = `${obj.key}:UP:${Math.floor((data.game_time || 0) / 180)}`;
        if (!alertedObjectivesRef.current.has(key)) {
          alertedObjectivesRef.current.add(key);
          playAlertTone("objective_up");
        }
      }
    }
  }, [soundEnabled, phase, data?.live_telemetry, data?.game_time]);

  const handleToggleSpell = useCallback(
    (enemy, spell, idx) => {
      const timerKey = makeSpellTimerKey(enemy, spell, idx);
      const now = Date.now();
      setNowMs(now);
      setSpellTimers((prev) => {
        const existing = prev[timerKey];
        if (existing && existing.expiresAtMs > now) {
          const copy = { ...prev };
          delete copy[timerKey];
          return copy;
        }
        const cdSec = Math.max(15, Number(spell.effective_cooldown || spell.base_cooldown || 300));
        return {
          ...prev,
          [timerKey]: {
            expiresAtMs: now + cdSec * 1000,
            totalSec: cdSec,
            upAtGameTime: Number(data?.game_time || 0) + cdSec,
            champName: enemy.champion_name,
            spellLabel: spell.short_label,
          },
        };
      });
    },
    [data?.game_time]
  );

  const handleAdjustSpell = useCallback((timerKey, deltaOrReset) => {
    const now = Date.now();
    setNowMs(now);
    setSpellTimers((prev) => {
      const existing = prev[timerKey];
      if (!existing) return prev;
      if (deltaOrReset === "reset") {
        const copy = { ...prev };
        delete copy[timerKey];
        return copy;
      }
      const nextExp = existing.expiresAtMs + Number(deltaOrReset) * 1000;
      if (nextExp <= now) {
        const copy = { ...prev };
        delete copy[timerKey];
        return copy;
      }
      return {
        ...prev,
        [timerKey]: {
          ...existing,
          expiresAtMs: nextExp,
          upAtGameTime: Math.max(0, (existing.upAtGameTime || 0) + Number(deltaOrReset)),
        },
      };
    });
  }, []);

  const handleResetAllSpells = useCallback(() => {
    setSpellTimers({});
  }, []);

  useEffect(() => {
    if (!isTauri) return;
    if (isWaitingPill) {
      resizeOverlayWindow(340, 56);
    } else if (phase === "CHAMP_SELECT_LOCKED") {
      resizeOverlayWindow(340, 440);
    } else if (phase === "CHAMP_SELECT_BAN" || phase === "CHAMP_SELECT_PICK") {
      resizeOverlayWindow(340, 360);
    } else {
      resizeOverlayWindow(340, mode === "mock" ? 550 : 500);
    }
  }, [isTauri, isWaitingPill, phase, mode]);

  const handleScenarioChange = (nextScenario) => {
    setScenario(nextScenario);
    setMockGold(DEFAULT_SCENARIO_GOLD[nextScenario] ?? 1350);
    setSpellTimers({});
    alertedObjectivesRef.current.clear();
  };

  // Mode 1: Tauri Desktop Transparent Overlay (or Web HUD Preview)
  if (isTauri || hudPreview) {
    return (
      <div
        className={
          isTauri
            ? "w-full select-none bg-transparent"
            : "mx-auto min-h-screen max-w-[348px] py-6"
        }
      >
        <OverlayHUD
          data={data}
          mode={mode}
          onModeChange={setMode}
          mockPhase={mockPhase}
          onMockPhaseChange={setMockPhase}
          scenario={scenario}
          onScenarioChange={handleScenarioChange}
          mockGold={mockGold}
          onGoldChange={setMockGold}
          clickThrough={clickThrough}
          onToggleClickThrough={handleToggleClickThrough}
          backendError={backendError}
          isTauri={isTauri}
          onExitHudPreview={() => setHudPreview(false)}
          onOpenWebDashboard={() => openWebDashboard()}
          onExitApp={() => exitOverlayApp()}
          spellTimers={spellTimers}
          nowMs={nowMs}
          onToggleSpell={handleToggleSpell}
          onAdjustSpell={handleAdjustSpell}
          soundEnabled={soundEnabled}
          onToggleSound={() => setSoundEnabled((prev) => !prev)}
        />
      </div>
    );
  }

  // Mode 2: Full Web Dashboard
  const isChampSelect =
    !backendError &&
    (phase === "CHAMP_SELECT_BAN" ||
      phase === "CHAMP_SELECT_PICK" ||
      phase === "CHAMP_SELECT_LOCKED");
  const isInGame = !backendError && phase === "IN_GAME" && data?.active_player;
  const hasLobbyHub = !backendError && phase === "IDLE" && data?.lobby;

  return (
    <div className="min-h-screen px-3 py-4 sm:px-5 sm:py-5">
      <div className={`mx-auto space-y-4 transition-all ${compact ? "max-w-md" : "max-w-6xl"}`}>
        <HeaderBar
          data={data}
          mode={mode}
          onModeChange={setMode}
          compact={compact}
          onToggleCompact={() => setCompact((prev) => !prev)}
          onOpenHudPreview={() => setHudPreview(true)}
          onOpenSettings={() => setSettingsOpen(true)}
          backendError={backendError}
        />

        <SettingsModal open={settingsOpen} onClose={() => setSettingsOpen(false)} />

        {mode === "mock" && (
          <MockControls
            mockPhase={mockPhase}
            onMockPhaseChange={setMockPhase}
            draftRole={draftRole}
            onDraftRoleChange={setDraftRole}
            scenario={scenario}
            onScenarioChange={handleScenarioChange}
            mockGold={mockGold}
            onGoldChange={setMockGold}
            compact={compact}
          />
        )}

        {isChampSelect ? (
          <ChampSelectPanel phase={phase} draft={data.draft} />
        ) : isInGame ? (
          <>
            <LiveTelemetryBar
              telemetry={data.live_telemetry}
              level={data.active_player?.level || 1}
              compact={compact}
              soundEnabled={soundEnabled}
              onToggleSound={() => setSoundEnabled((prev) => !prev)}
            />

            <EnemySpellTracker
              enemies={data.enemies}
              spellTimers={spellTimers}
              nowMs={nowMs}
              gameTime={data.game_time || 0}
              onToggleSpell={handleToggleSpell}
              onAdjustSpell={handleAdjustSpell}
              onResetAll={handleResetAllSpells}
              compact={compact}
            />

            <RecommendationCards
              recommendations={data.recommendations}
              tacticalTip={data.tactical_tip}
              starterPlan={data.starter_plan}
              showStarterPhase={data.show_starter_phase}
              compact={compact}
            />

            <MatchAnalysisCard analysis={data.match_analysis} compact={compact} />

            {data.matchup_guide && (
              <MatchupGuideCard guide={data.matchup_guide} compact={compact} />
            )}

            {data.build_roadmap && (
              <BuildRoadmapCard roadmap={data.build_roadmap} compact={compact} />
            )}

            <div className={`grid gap-4 ${compact ? "grid-cols-1" : "grid-cols-1 lg:grid-cols-12"}`}>
              <div className={compact ? "" : "lg:col-span-6"}>
                <ThreatRadar threat={data.threat_profile} compact={compact} />
              </div>
              <div className={compact ? "" : "lg:col-span-6"}>
                <EnemyRoster enemies={data.enemies} compact={compact} />
              </div>
            </div>
          </>
        ) : hasLobbyHub ? (
          <LobbyHub lobby={data.lobby} compact={compact} />
        ) : (
          <WaitingState
            backendError={backendError}
            onSwitchToMock={() => setMode("mock")}
            onRetry={loadData}
          />
        )}

        <footer className="flex flex-wrap items-center justify-between gap-2 px-1 pt-1 text-[11px] text-slate-500">
          <span>
            LoL Dynamic Build Assistant · Draft LCU + Groq Coach + Overlay Tauri v2
          </span>
          {lastUpdated && !backendError && (
            <span className="font-mono">
              Última sync: {lastUpdated.toLocaleTimeString("es-AR")}
            </span>
          )}
        </footer>
      </div>
    </div>
  );
}
