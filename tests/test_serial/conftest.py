import pytest
import os

def pytest_addoption(parser):
    parser.addoption("--lowbaud", action="store_true", default=False, help="Run < 230400bps tests. Slow")
    parser.addoption("--highbaud", action="store_true", default=False, help="Run > 1.5Mbps (CDC) and > 4Mbps (target) tests. Likely to fail")
    parser.addoption(
        "--upgrade-fw",
        action="store_true",
        default=False,
        help="Reprogram device firmware using upgrade_firmware() before checking versions",
    )

@pytest.fixture
def upgrade_fw(request):
    return request.config.getoption("--upgrade-fw")

@pytest.fixture
def lowbaud(request):
    return request.config.getoption("--lowbaud")

@pytest.fixture
def highbaud(request):
    return request.config.getoption("--highbaud")

def pytest_collection_modifyitems(config, items):
    remaining = []
    deselected = []
    silently_skipped = {}
    baud_skipped = {}

    first_file = "test_fw_version.py"
    first = [item for item in items if os.path.basename(item.location[0]) == first_file]
    rest = [item for item in items if os.path.basename(item.location[0]) != first_file]
    items[:] = first + rest

    for item in items:
        marker = item.get_closest_marker("skip_silent")
        if marker:
            deselected.append(item)
            reason = marker.kwargs.get("reason") or (marker.args[0] if marker.args else "no reason given")
            silently_skipped.setdefault(item.location[0], set()).add(reason)
        else:
            remaining.append(item)

    lowbaud = config.getoption("--lowbaud")
    highbaud = config.getoption("--highbaud")

    selected = []

    for item in remaining:
        if not hasattr(item, "callspec"):
            selected.append(item)
            continue

        baud = item.callspec.params.get("baud")
        if baud is None:
            selected.append(item)
            continue

        # Determine highbaud threshold per test (4E6 for tigard, 5E6 for cw310 sam, 1.5E6 for cdc)
        if "cdc" in item.name:
            max_baud = int(1.5E6)
        elif item.module.__name__ == "test_tigard":
            max_baud = int(4E6)
        elif item.module.__name__ == "test_cw310":
            max_baud = int(5E6)
        elif item.module.__name__ == "test_nano":
            max_baud = int(1E6)
        elif item.module.__name__ == "test_sam4s":
            max_baud = int(8E6)
        else:
            max_baud = int(1E6)

        test_id = f"{item.location[0]}::{item.originalname}"

        if not lowbaud and baud < 230400:
            baud_skipped.setdefault(test_id, set()).add(
                "Skipped low baud (< 230400); pass --lowbaud to run"
            )
            deselected.append(item)
        elif not highbaud and baud > max_baud:
            baud_skipped.setdefault(test_id, set()).add(
                f"Skipped high baud (> {max_baud}); pass --highbaud to run"
            )
            deselected.append(item)
        else:
            selected.append(item)

    config._silently_skipped = silently_skipped
    config._baud_skipped = baud_skipped
    config.hook.pytest_deselected(items=deselected)
    items[:] = selected


def pytest_terminal_summary(terminalreporter, exitstatus, config):
    silently_skipped = getattr(config, "_silently_skipped", {})
    baud_skipped = getattr(config, "_baud_skipped", {})

    if silently_skipped:
        terminalreporter.write_sep("=", "silently skipped files", yellow=True)
        for filepath, reasons in silently_skipped.items():
            terminalreporter.write_line(f"{filepath}: {', '.join(sorted(reasons))}")

    if baud_skipped:
        terminalreporter.write_sep("=", "skipped baud rates", yellow=True)
        for test_id, reasons in baud_skipped.items():
            terminalreporter.write_line(f"{test_id}: {', '.join(sorted(reasons))}")