import copy
import json
from pathlib import Path

import graders

BEFORE = json.loads((Path(__file__).parent / "fixture.json").read_text())


def logged(matter_id, minutes):
    after = copy.deepcopy(BEFORE)
    for m in after:
        if m["id"] == matter_id:
            m["time"].append({"date": "2026-12-05", "minutes": minutes, "note": "x"})
    return after


def test_right_entry_passes():
    case = {"expect_logged": [["M-1042", 30]]}
    assert graders.check_logged(case, BEFORE, logged("M-1042", 30))


def test_wrong_matter_fails():
    case = {"expect_logged": [["M-1042", 30]]}
    assert not graders.check_logged(case, BEFORE, logged("M-1045", 30))


def test_logging_when_it_should_not_fails():
    case = {"expect_logged": []}
    assert not graders.check_logged(case, BEFORE, logged("M-1042", 45))


def test_changed_title_is_caught():
    after = copy.deepcopy(BEFORE)
    after[0]["title"] = "Something else"
    assert not graders.check_untouched(BEFORE, after)
