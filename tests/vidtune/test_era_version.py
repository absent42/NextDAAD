"""The encoder era stamp pair and vidtune's version."""
import re
from pathlib import Path

import vidtune
from vidtune.kitmodel import read_generation_stamp

REPO = Path(__file__).resolve().parents[2]


def test_era_pair_is_sp1_in_both_homes():
    assert read_generation_stamp(REPO / "authoring-kit") == "sp1"
    text = (REPO / "tests" / "build-tests.ps1").read_text(errors="replace")
    m = re.search(r"(?m)^\$vidLegSettlementTag = '([^']+)'", text)
    assert m and m.group(1) == "sp1"


def test_version():
    assert vidtune.__version__ == "0.13"
