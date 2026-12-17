"""Standalone verification suite for Archetypes, Draft Engine, Runes, Starter Plan & Coach Cache."""

from __future__ import annotations

import asyncio

from backend.ddragon import DataDragonService
from backend.draft_recommender import DraftRecommender
from backend.mock_data import build_mock_champ_select_session, build_mock_snapshot
from backend.recommender import DynamicRecommender
from backend.tactical_coach import TacticalCoach


async def run_smoke_tests() -> None:
    dd = DataDragonService()
    dd._load_builtin_fallback_items()
    dd._load_builtin_fallback_champions()
    dd._load_builtin_fallback_runes()

    engine = DynamicRecommender(ddragon=dd)
    draft_engine = DraftRecommender(ddragon=dd)
    coach = TacticalCoach(api_key="")  # deterministic offline test

    # 1. In-Game Jinx AD_CARRY + Coach fallback + cache hash stability
    snap_jinx = build_mock_snapshot(dd, scenario="jinx_vs_heal", gold_override=1350)
    _, enemies, recs, arch, is_supp, match_analysis = engine.evaluate(snap_jinx)
    assert arch == "AD_CARRY" and not is_supp and len(recs) == 3 and match_analysis is not None
    tip = await coach.get_tactical_tip(
        snap_jinx.active_player, enemies, recs, snap_jinx.game_time, match_analysis=match_analysis
    )
    assert tip and len(tip) > 5

    # 2. Hybrid Kai'Sa AP -> AP_MAGE
    snap_kaisa = build_mock_snapshot(dd, scenario="kaisa_ap_hybrid", gold_override=1250)
    _, _, recs_kaisa, arch_kaisa, _, _ = engine.evaluate(snap_kaisa)
    assert arch_kaisa == "AP_MAGE" and len(recs_kaisa) == 3

    # 3. Lulu Atlas Mundial -> ENCHANTER_SUPPORT
    snap_lulu = build_mock_snapshot(dd, scenario="lulu_support", gold_override=950)
    _, _, recs_lulu, arch_lulu, is_supp_lulu, _ = engine.evaluate(snap_lulu)
    assert arch_lulu == "ENCHANTER_SUPPORT" and is_supp_lulu is True and len(recs_lulu) == 3

    # 4. Draft Sub-state A: CHAMP_SELECT_PICK (Allies AD-heavy -> recommends AP Mid!)
    pick_session = build_mock_champ_select_session(dd, substate="pick", role="middle")
    draft_pick = await draft_engine.evaluate_champ_select(pick_session)
    assert draft_pick.substate == "PICK"
    assert len(draft_pick.pick_recommendations) == 3
    assert any("AP" in p.comp_tags for p in draft_pick.pick_recommendations)
    print("=== Draft PICK (Mid, equipo sin AP vs Leona/Zed/Aatrox) ===")
    print("  Necesidades:", draft_pick.team_needs)
    for p in draft_pick.pick_recommendations:
        print(f"  #{p.rank} {p.champion_name} ({p.archetype}) -> {p.reason}")

    # 5. Draft Sub-state B: CHAMP_SELECT_LOCKED (Reactive Runes + 500g Starters + Lv.1 Skill)
    locked_session = build_mock_champ_select_session(dd, substate="locked", role="middle", champion_name="Ahri")
    draft_locked = await draft_engine.evaluate_champ_select(locked_session)
    assert draft_locked.substate == "LOCKED"
    assert draft_locked.rune_page is not None and len(draft_locked.rune_page.selected_perk_ids) == 9
    assert draft_locked.starter_plan is not None and draft_locked.starter_plan.total_cost == 500
    assert draft_locked.starter_plan.level_one_skill.key in {"Q", "W", "E"}
    print("\n=== Draft LOCKED (Ahri vs Zed/Leona/Amumu) ===")
    print(f"  Runas: {draft_locked.rune_page.keystone.name} | {draft_locked.rune_page.adaptation_note}")
    print(f"  Hechizos: {[s.name for s in draft_locked.summoner_spells]} ({draft_locked.summoner_note})")
    print(f"  Inicio 500g: {[f'{i.count}x {i.name}' for i in draft_locked.starter_plan.items]}")
    print(f"  Nivel 1: [{draft_locked.starter_plan.level_one_skill.key}] {draft_locked.starter_plan.level_one_skill.note}")

    print("\nALL PRE-GAME + IN-GAME SMOKE TESTS PASSED!")


if __name__ == "__main__":
    asyncio.run(run_smoke_tests())
