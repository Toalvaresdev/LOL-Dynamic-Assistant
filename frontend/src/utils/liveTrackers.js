/**
 * Client-side helpers for Objective Audio Alerts & Enemy Summoner Spell Tracking.
 * 100% browser/WebView2 native (Web Audio API) with zero external assets.
 */

let sharedAudioCtx = null;

function getAudioContext() {
  if (typeof window === "undefined") return null;
  const Ctx = window.AudioContext || window.webkitAudioContext;
  if (!Ctx) return null;
  if (!sharedAudioCtx) {
    try {
      sharedAudioCtx = new Ctx();
    } catch {
      return null;
    }
  }
  if (sharedAudioCtx.state === "suspended") {
    sharedAudioCtx.resume().catch(() => {});
  }
  return sharedAudioCtx;
}

/**
 * Play a subtle, crisp chime for objective warnings or tracked spell expirations.
 * @param {"objective_soon" | "objective_up" | "spell_up"} kind
 */
export function playAlertTone(kind = "objective_soon") {
  const ctx = getAudioContext();
  if (!ctx) return;

  try {
    const now = ctx.currentTime;
    const notes =
      kind === "objective_up"
        ? [
            { freq: 660, start: 0, dur: 0.12 },
            { freq: 880, start: 0.13, dur: 0.22 },
          ]
        : kind === "spell_up"
          ? [{ freq: 523.25, start: 0, dur: 0.14 }]
          : [
              { freq: 587.33, start: 0, dur: 0.11 },
              { freq: 783.99, start: 0.12, dur: 0.16 },
            ];

    notes.forEach(({ freq, start, dur }) => {
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();
      osc.type = "triangle";
      osc.frequency.setValueAtTime(freq, now + start);

      gain.gain.setValueAtTime(0.001, now + start);
      gain.gain.exponentialRampToValueAtTime(0.08, now + start + 0.02);
      gain.gain.exponentialRampToValueAtTime(0.001, now + start + dur);

      osc.connect(gain);
      gain.connect(ctx.destination);
      osc.start(now + start);
      osc.stop(now + start + dur + 0.02);
    });
  } catch {
    // Ignore audio errors when autoplay hasn't been unlocked yet
  }
}

export function formatSpellCountdown(seconds) {
  const s = Math.max(0, Math.ceil(Number(seconds) || 0));
  if (s >= 60) {
    const mins = Math.floor(s / 60);
    const rem = s % 60;
    return `${mins}:${String(rem).padStart(2, "0")}`;
  }
  return `${s}s`;
}

export function formatClockTimestamp(gameTimeSec) {
  const total = Math.max(0, Math.floor(Number(gameTimeSec) || 0));
  const mins = Math.floor(total / 60);
  const secs = total % 60;
  return `${mins}:${String(secs).padStart(2, "0")}`;
}

export const LANE_ORDER = {
  TOP: 0,
  JUNGLE: 1,
  MIDDLE: 2,
  MID: 2,
  BOTTOM: 3,
  ADC: 3,
  UTILITY: 4,
  SUPPORT: 4,
};

export function sortEnemiesByLane(enemies = []) {
  return [...enemies].sort((a, b) => {
    const la = LANE_ORDER[(a.position || "").toUpperCase()] ?? 9;
    const lb = LANE_ORDER[(b.position || "").toUpperCase()] ?? 9;
    if (la !== lb) return la - lb;
    return (a.champion_name || "").localeCompare(b.champion_name || "");
  });
}

export function makeSpellTimerKey(enemy, spell, idx) {
  return `${enemy.champion_id || enemy.champion_name}::${spell.key || idx}`;
}

/**
 * Format active enemy cooldowns as a ready-to-paste LoL team chat callout.
 * Example: "Syndra F 24:15 | Aatrox TP 23:40"
 */
export function buildChatSpellCallout(enemies = [], spellTimers = {}, nowMs = Date.now(), gameTime = 0) {
  const ordered = sortEnemiesByLane(enemies);
  const parts = [];

  for (const enemy of ordered) {
    const spells = enemy.summoner_spells || [];
    spells.forEach((spell, idx) => {
      const key = makeSpellTimerKey(enemy, spell, idx);
      const entry = spellTimers[key];
      if (!entry) return;
      const remSec = Math.ceil((entry.expiresAtMs - nowMs) / 1000);
      if (remSec <= 0) return;

      const upGameTime = entry.upAtGameTime ?? gameTime + remSec;
      parts.push(`${enemy.champion_name} ${spell.short_label} ${formatClockTimestamp(upGameTime)}`);
    });
  }

  return parts.join(" | ");
}
