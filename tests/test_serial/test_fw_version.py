import time
import pytest
import chipwhisperer as cw
from chipwhisperer.hardware.firmware.open_fw import fwver, fwdatetime


@pytest.fixture(scope="module")
def scope():
    dev = None
    try:
        dev = cw.scope()
    except Exception:
        pass
    yield dev
    if dev is not None:
        try:
            dev.dis()
        except Exception:
            pass


@pytest.fixture(scope="module")
def target():
    dev = None
    try:
        dev = cw.target(None, cw.targets.CW310, bsfile=None)
    except Exception:
        pass
    yield dev
    if dev is not None:
        try:
            dev.dis()
        except Exception:
            pass


def _check_fw(device, hw_name: str, upgrade_fw: bool) -> None:
    if upgrade_fw:
        device.upgrade_firmware()
        time.sleep(1)
        device.con()
    assert device.fw_version_str == fwver(hw_name)
    assert device.sam_build_date == fwdatetime(hw_name)


def test_husky_version(scope, upgrade_fw):
    is_openadc = isinstance(scope, cw.scopes.OpenADC)
    is_husky_plus = is_openadc and getattr(scope, "_is_husky_plus", False)
    is_husky = is_openadc and getattr(scope, "_is_husky", False) and not is_husky_plus
    if not is_husky:
        pytest.skip("Husky not connected")
    _check_fw(scope, "cwhusky", upgrade_fw)


def test_lite_version(scope, upgrade_fw):
    is_openadc = isinstance(scope, cw.scopes.OpenADC)
    if not (is_openadc and scope._getCWType() == "cwlite"):
        pytest.skip("CW-Lite not connected")
    _check_fw(scope, "cwlite", upgrade_fw)


def test_nano_version(scope, upgrade_fw):
    if not isinstance(scope, cw.scopes.CWNano):
        pytest.skip("CW-Nano not connected")
    _check_fw(scope, "cwnano", upgrade_fw)


def test_husky_plus_version(scope, upgrade_fw):
    is_openadc = isinstance(scope, cw.scopes.OpenADC)
    if not (is_openadc and getattr(scope, "_is_husky_plus", False)):
        pytest.skip("Husky Plus not connected")
    _check_fw(scope, "cwhuskyplus", upgrade_fw)


def test_pro_version(scope, upgrade_fw):
    is_openadc = isinstance(scope, cw.scopes.OpenADC)
    if not (is_openadc and scope._getCWType() == "cw1200"):
        pytest.skip("CW-Pro not connected")
    _check_fw(scope, "cw1200", upgrade_fw)


def test_cw305_version(target, upgrade_fw):
    if not (isinstance(target, cw.targets.CW305) and getattr(target, "platform", "cw305") == "cw305"):
        pytest.skip("CW305 not connected")
    _check_fw(target, "cw305", upgrade_fw)


def test_cw310_version(target, upgrade_fw):
    if not (isinstance(target, cw.targets.CW310) and getattr(target, "platform", "cw310") == "cw310"):
        pytest.skip("CW310 not connected")
    _check_fw(target, "cwbergen", upgrade_fw)


def test_cw340_version(target, upgrade_fw):
    if not (isinstance(target, cw.targets.CW340) or getattr(target, "platform", None) == "cw340"):
        pytest.skip("CW340 not connected")
    _check_fw(target, "cwluna", upgrade_fw)