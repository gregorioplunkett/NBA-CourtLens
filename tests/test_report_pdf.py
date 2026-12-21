"""Unit tests for PDF and CSV shot report generation."""

import pandas as pd

from src.viz.report_pdf import generate_shots_csv_bytes, generate_shots_pdf_bytes


def _sample_df() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "game_id": "0022600001",
                "game_event_id": 1,
                "player_id": 203999,
                "player_name": "Nikola Jokić",
                "team_id": 1610612743,
                "team_name": "Denver Nuggets",
                "season": "2026-27",
                "game_date": "20261215",
                "vtm": "LAL",
                "htm": "DEN",
                "period": 1,
                "minutes_remaining": 9,
                "seconds_remaining": 42,
                "action_type": "Floating Jump shot",
                "shot_type": "2PT Field Goal",
                "shot_zone_basic": "In The Paint (Non-RA)",
                "shot_zone_area": "Center(C)",
                "shot_distance": 7,
                "loc_x": 12,
                "loc_y": 68,
                "shot_made_flag": 1,
            },
            {
                "game_id": "0022600001",
                "game_event_id": 2,
                "player_id": 203999,
                "player_name": "Nikola Jokić",
                "team_id": 1610612743,
                "team_name": "Denver Nuggets",
                "season": "2026-27",
                "game_date": "20261215",
                "vtm": "LAL",
                "htm": "DEN",
                "period": 4,
                "minutes_remaining": 1,
                "seconds_remaining": 12,
                "action_type": "Step Back Jump shot",
                "shot_type": "3PT Field Goal",
                "shot_zone_basic": "Above the Break 3",
                "shot_zone_area": "Center(C)",
                "shot_distance": 26,
                "loc_x": -20,
                "loc_y": 258,
                "shot_made_flag": 0,
            },
        ]
    )


def test_csv_and_pdf_export() -> None:
    df = _sample_df()
    csv_bytes = generate_shots_csv_bytes(df)
    assert b"Nikola Joki" in csv_bytes
    assert b"shot_zone_basic" in csv_bytes
    assert b"LAL" in csv_bytes

    pdf_bytes = generate_shots_pdf_bytes(df, entity_name="Denver Nuggets", season="2026-27", entity_type="Equipo")
    assert pdf_bytes.startswith(b"%PDF-")
    assert len(pdf_bytes) > 5000

    # Multi-game player PDF should also build cleanly
    multi_df = pd.concat([df, df.assign(game_id="0022600002", game_date="20261218", vtm="DEN", htm="BOS")], ignore_index=True)
    multi_pdf = generate_shots_pdf_bytes(multi_df, entity_name="Nikola Jokić", season="2026-27", entity_type="Jugador")
    assert multi_pdf.startswith(b"%PDF-")
    assert len(multi_pdf) > 5000
