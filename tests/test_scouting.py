"""Unit tests for GRID ingestion, coordinate transforms, and scouting analytics."""

from __future__ import annotations

import json
from pathlib import Path
import tempfile
import unittest

import pandas as pd
import zstandard as zstd

from src.grid_loader import _select_supplement_pose, parse_series_events
from src.scouting import (
    compute_map_agent_breakdown,
    compute_operator_profile,
    compute_team_comparison,
    compute_utility_clusters,
    generate_coach_brief,
    load_minimap_data_uri,
    normalize_map_coords,
)


class ScoutingEngineTests(unittest.TestCase):
    """Verify spatial normalization, GRID edge cases, and scouting outputs."""

    def test_haven_minimap_transform_and_aim_ray(self) -> None:
        df = pd.DataFrame(
            [
                {
                    "game_id": "g1",
                    "x": 6192.09,
                    "y": -9215.34,
                    "view_x": 1.0,
                    "view_y": 0.0,
                }
            ]
        )
        maps_meta = {"g1": {"map_name": "Haven", "bounds": {}}}
        out = normalize_map_coords(df, maps_meta, include_aim=True, ray_length=5.0)
        self.assertEqual(out.loc[0, "map_name"], "Haven")
        self.assertAlmostEqual(float(out.loc[0, "norm_x"]), 40.23, places=1)
        self.assertAlmostEqual(float(out.loc[0, "norm_y"]), 82.17, places=1)
        self.assertAlmostEqual(float(out.loc[0, "aim_x"]), 40.23, places=1)
        self.assertAlmostEqual(float(out.loc[0, "aim_y"]), 87.17, places=1)

    def test_minimap_data_uri_loads_for_haven(self) -> None:
        uri = load_minimap_data_uri("Haven")
        self.assertIsNotNone(uri)
        assert uri is not None
        self.assertTrue(uri.startswith("data:image/png;base64,"))

    def test_gap_exceeded_selects_closest_frame(self) -> None:
        rec = {
            "quality": "gap_exceeded",
            "frame_before": {"offset_ms": -80, "position": {"x": 10.0, "y": 20.0}, "view": {"x": 1.0, "y": 0.0}},
            "frame_after": {"offset_ms": 950, "position": {"x": 99.0, "y": 99.0}, "view": {"x": 0.0, "y": 1.0}},
            "interpolated": {"position": {"x": 50.0, "y": 50.0}},
        }
        pos, view = _select_supplement_pose(rec)
        self.assertEqual(pos, {"x": 10.0, "y": 20.0})
        self.assertEqual(view, {"x": 1.0, "y": 0.0})

    def test_coach_brief_handles_nan_timing(self) -> None:
        ab = pd.DataFrame(
            [
                {
                    "map_name": "Haven",
                    "side": "attacker",
                    "agent": "Viper",
                    "ability": "toxic-screen",
                    "round_phase": "Buy / Pre-Round",
                    "norm_x": 68.0,
                    "norm_y": 76.0,
                    "seconds_in_round": None,
                }
            ]
        )
        clusters = compute_utility_clusters(ab)
        brief = generate_coach_brief("Cloud9", ab, pd.DataFrame(), clusters)
        joined = " ".join(brief)
        self.assertNotIn("nans", joined)
        self.assertIn("Buy / Pre-Round", joined)

    def test_operator_profile_computes_rates(self) -> None:
        loadouts = pd.DataFrame(
            [
                {"team_name": "Cloud9", "map_name": "Haven", "round_num": 3, "side": "defender", "player_id": "p1", "player_name": "OXY", "buy_tier": "Full Buy", "has_operator": True, "has_any_sniper": True},
                {"team_name": "Cloud9", "map_name": "Haven", "round_num": 4, "side": "defender", "player_id": "p1", "player_name": "OXY", "buy_tier": "Full Buy", "has_operator": False, "has_any_sniper": False},
            ]
        )
        kills = pd.DataFrame(
            [
                {"map_name": "Haven", "killer_id": "p1", "killer_team_name": "Cloud9", "victim_id": "p2", "victim_team_name": "NRG", "is_operator_kill": True, "is_first_kill": True, "victim_had_operator": False, "seconds_in_round": 12.0},
            ]
        )
        op_sum, side_buy = compute_operator_profile(loadouts, kills, team_filter="Cloud9", map_filter="Haven")
        self.assertEqual(len(op_sum), 1)
        self.assertEqual(int(op_sum.iloc[0]["op_rounds"]), 1)
        self.assertEqual(int(op_sum.iloc[0]["op_first_kills"]), 1)
        self.assertAlmostEqual(float(op_sum.iloc[0]["op_buy_rate_pct"]), 50.0)
        self.assertEqual(len(side_buy), 1)

    def test_team_comparison_splits_target_and_opponents(self) -> None:
        ab = pd.DataFrame(
            [
                {"team_name": "Cloud9", "map_name": "Haven", "round_phase": "Early (<15s)"},
                {"team_name": "NRG", "map_name": "Haven", "round_phase": "Mid (15-45s)"},
            ]
        )
        ld = pd.DataFrame(
            [
                {"team_name": "Cloud9", "map_name": "Haven", "has_operator": True},
                {"team_name": "NRG", "map_name": "Haven", "has_operator": False},
            ]
        )
        comp = compute_team_comparison(ab, ld, pd.DataFrame(), target_team="Cloud9", map_filter="Haven")
        self.assertEqual(len(comp), 2)
        self.assertEqual(int(comp.loc[comp["side_group"] == "Cloud9", "op_rounds"].iloc[0]), 1)
        self.assertEqual(float(comp.loc[comp["side_group"] == "Cloud9", "early_util_pct"].iloc[0]), 100.0)
        self.assertEqual(float(comp.loc[comp["side_group"] == "Opponents (Combined)", "early_util_pct"].iloc[0]), 0.0)

    def test_map_agent_breakdown_summarizes_by_map(self) -> None:
        ab = pd.DataFrame(
            [
                {"map_name": "Haven", "agent": "Omen", "ability": "dark-cover", "round_phase": "Early (<15s)"},
                {"map_name": "Haven", "agent": "Omen", "ability": "dark-cover", "round_phase": "Mid (15-45s)"},
                {"map_name": "Haven", "agent": "Sova", "ability": "recon-bolt", "round_phase": "Early (<15s)"},
                {"map_name": "Lotus", "agent": "Viper", "ability": "toxic-screen", "round_phase": "Buy / Pre-Round"},
            ]
        )
        mb = compute_map_agent_breakdown(ab)
        self.assertEqual(len(mb), 2)
        self.assertEqual(mb.iloc[0]["map_name"], "Haven")
        self.assertEqual(int(mb.iloc[0]["ability_casts"]), 3)
        self.assertEqual(int(mb.iloc[0]["unique_agents"]), 2)
        self.assertEqual(mb.iloc[0]["top_agent"], "Omen")

    def test_parse_series_drops_rolled_back_games(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "val").mkdir()
            feed_path = root / "val/events_999_grid.jsonl.zst"
            envelopes = [
                {
                    "occurredAt": "2025-01-01T00:00:00Z",
                    "events": [
                        {"id": "e1", "type": "series-started-game", "actor": {"type": "series", "id": "999"}, "target": {"type": "game", "id": "g_bad"}},
                        {
                            "id": "e2",
                            "type": "game-started-round",
                            "actor": {"type": "game", "id": "g_bad", "state": {"map": {"name": "haven", "bounds": {}}}, "stateDelta": {"segments": [{"sequenceNumber": 1}]}},
                            "target": {"type": "round", "id": "r1"},
                        },
                        {
                            "id": "e3",
                            "type": "player-used-ability",
                            "actor": {"type": "player", "id": "p1", "state": {"name": "OXY", "teamId": "79", "side": "defender", "game": {"position": {"x": 100.0, "y": 200.0}}}},
                            "target": {"type": "ability", "id": "tailwind"},
                        },
                        {"id": "e4", "type": "series-!started-game", "actor": {"type": "series", "id": "999"}, "target": {"type": "game", "id": "g_bad"}},
                    ],
                }
            ]
            with zstd.open(feed_path, "wt", encoding="utf-8") as fh:
                for env in envelopes:
                    fh.write(json.dumps(env) + "\n")

            parsed = parse_series_events(
                root,
                {"series_id": "999", "file": "val/events_999_grid.jsonl.zst", "ability_supplement": ""},
            )
            self.assertTrue(parsed["abilities"].empty)


if __name__ == "__main__":
    unittest.main()
