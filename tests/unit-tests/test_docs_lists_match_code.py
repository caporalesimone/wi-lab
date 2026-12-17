"""The lists that more than one document repeats agree with the code (RV-23).

The values of `error.stage` and of the antenna `state` are in several documents and Swagger
texts. A new value in the code must be in each of them.
"""

import re
from pathlib import Path
from typing import get_args

import pytest

from wilab.api import create_app
from wilab.models import AntennaStatus
from wilab.wifi.startup import STARTUP_STAGES, SUBNET_STAGE

ROOT = Path(__file__).resolve().parents[2]
VERSION = (ROOT / "VERSION").read_text().strip()
API_MD = ROOT / "docs" / "api" / VERSION / f"api-{VERSION}.md"
ERROR_CODES = ROOT / "docs" / "error-codes.md"

# "interface" is raised in wilab/wifi/manager.py (`StartupFailure(..., stage="interface")`).
STAGES = {*STARTUP_STAGES.values(), SUBNET_STAGE, "interface"}
ANTENNA_STATES = set(get_args(AntennaStatus))


def _row(path: Path, first_cell: str) -> str:
    """The table row of *path* whose first cell is *first_cell*."""
    for line in path.read_text().splitlines():
        if line.startswith(f"| {first_cell} |"):
            return line
    raise AssertionError(f"{path.name}: no row {first_cell}")


def _ticked(text: str) -> set[str]:
    return set(re.findall(r"`([a-z_]+)`", text))


def _operation(operation_id: str) -> dict:
    for item in create_app().openapi()["paths"].values():
        for operation in item.values():
            if operation.get("operationId") == operation_id:
                return operation
    raise AssertionError(f"no operation {operation_id}")


def test_the_stage_list_of_the_code_is_complete():
    """The stages in STARTUP_STAGES, plus the two set outside it."""
    assert {
        "subnet", "interface", "hostapd", "gateway", "dhcp", "captive_portal",
        "nat", "internet_block", "isolation", "host_guard",
    } == STAGES


@pytest.mark.parametrize("source", ["api-md", "error-codes", "swagger-operation", "swagger-field"])
def test_every_document_names_each_stage(source):
    if source == "api-md":
        text = _row(API_MD, "`error.stage`")
    elif source == "error-codes":
        text = _row(ERROR_CODES, "1013")
    elif source == "swagger-operation":
        text = _operation("get_access_point")["description"]
    else:
        schema = create_app().openapi()["components"]["schemas"]
        text = next(
            s["properties"]["stage"]["description"] for s in schema.values()
            if "stage" in s.get("properties", {})
        )
    missing = {stage for stage in STAGES if not re.search(rf"\b{stage}\b", text)}
    assert not missing, f"{source} does not name the stages {sorted(missing)}"


@pytest.mark.parametrize("first_cell", ["`antennas[].state`", "`state`"])
def test_the_api_reference_lists_each_antenna_state(first_cell):
    """`list_antennas` and `get_antenna` in api-<version>.md: the same values as the code."""
    rows = [line for line in API_MD.read_text().splitlines() if line.startswith(f"| {first_cell} |")]
    row = next(line for line in rows if "`unavailable`" in line)
    values = _ticked(row.split("|")[2])
    assert values == ANTENNA_STATES


def test_swagger_lists_each_antenna_state():
    description = _operation("list_antennas")["description"]
    assert _ticked(description) >= ANTENNA_STATES
