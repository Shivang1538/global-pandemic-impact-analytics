from unittest.mock import patch

import pandas as pd

from covid_impact.ingestion import WORLD_BANK_INDICATORS, download_world_bank
from covid_impact.metrics import enrich_with_world_bank


def test_world_bank_uses_latest_available_value_and_matches_country_names(tmp_path):
    def observation(name, year, value):
        return {"country": {"value": name}, "date": str(year), "value": value}

    rows = [
        observation("India", 2022, 99),
        observation("India", 2021, None),
        observation("India", 2020, 20),
        observation("India", 2019, 10),
        observation("Korea, Rep.", 2021, 30),
        observation("United States", 2021, 40),
    ]
    output = tmp_path / "world_bank.csv"
    with patch("covid_impact.ingestion.requests.get") as get:
        get.return_value.json.return_value = [{}, rows]
        indicators = download_world_bank(output)

    pd.testing.assert_frame_equal(pd.read_csv(output), indicators)
    summary = pd.DataFrame({"Country": ["India", "South Korea", "US"]})
    joined = enrich_with_world_bank(summary, indicators)
    for column in WORLD_BANK_INDICATORS.values():
        assert joined[column].tolist() == [20, 30, 40]


def test_jhu_aggregates_provinces_and_keeps_unmatched_dates(tmp_path):
    from covid_impact.ingestion import load_jhu_wide

    for metric in ["confirmed", "deaths", "recovered"]:
        frame = pd.DataFrame({
            "Province/State": ["A", "B"],
            "Country/Region": ["India", "India"],
            "Lat": [1, 2],
            "Long": [3, 4],
            "1/1/20": [1, 2],
        })
        if metric == "confirmed":
            frame["1/2/20"] = [3, 4]
        frame.to_csv(tmp_path / f"{metric}_global.csv", index=False)

    daily = load_jhu_wide(tmp_path).set_index("Date")
    assert daily.loc["1/1/20", ["Confirmed", "Deaths", "Recovered"]].tolist() == [3, 3, 3]
    assert daily.loc["1/2/20", "Confirmed"] == 7
    assert pd.isna(daily.loc["1/2/20", "Recovered"])
