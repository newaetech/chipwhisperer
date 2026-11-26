import chipwhisperer as cw
import serial
from serial.tools import list_ports
from itertools import product
import numpy as np
import time
import pytest

# Briefly connect at module import to fetch SER_RX_BUF_SZ for test parametrization, then disconnect
SER_RX_BUF_SZ = 200
RUN_SAM4S =  [False, "ChipWhisperer not connected"]
RUN_TIGARD = [False, "Tigard not connected"]
RUN_CW310 =  [False, "CW310 not connected"]
RUN_NANO =   [False, "Nano not connected"]

_init_target = None
_init_scope = None
try:
    _init_scope = cw.scope()
    _init_scope.default_setup(verbose=False)
    _init_target = cw.target(_init_scope, cw.targets.SimpleSerial2)
    SER_RX_BUF_SZ = _init_target.rx_buf_size  # 1024*6
    if isinstance(_init_scope, cw.scopes.OpenADC):
        try:
            cw.program_target(_init_scope, cw.programmers.SAM4SProgrammer, "sam4s_test_fw/loopback-CWHUSKY.bin")
        except Exception as e:
            RUN_SAM4S[1] = f"Could not program SAM4S, skipping SAM4S tests: {e}"
        else:
            RUN_SAM4S[0] = True
    else:
        if isinstance(_init_scope, cw.scopes.CWNano):
            RUN_NANO[0] = True
except Exception as e:
    RUN_SAM4S[1] = f"Could not connect to ChipWhisperer, skipping SAM4S tests: {e}"
    RUN_NANO[1] = f"Could not connect to ChipWhisperer, skipping Nano tests: {e}"
finally:
    for dev in (_init_target, _init_scope):
        if dev is not None:
            try:
                dev.dis()
            except Exception:
                pass

CW310_SER_RX_BUF_SZ = 200
try:
    _cw310 = cw.target(None, cw.targets.CW310, bsfile="cw310_top_loopback160.bit", force=True)
    targets = [cw.target(_cw310, cw.targets.SimpleSerial2, usart_num=0), \
            cw.target(_cw310, cw.targets.SimpleSerial2, usart_num=1)]
    CW310_SER_RX_BUF_SZ = targets[0].rx_buf_size #1024*6
    _cw310.dis()
    for t in targets:
        t.dis()
    RUN_CW310[0] = True
except Exception as e:
    RUN_CW310[1] = f"Could not connect to CW310, skipping CW310 tests: {e}"

@pytest.fixture(scope="session")
def cw_devices():
    scope = None
    target = None
    try:
        scope = cw.scope()
        scope.default_setup(verbose=False)
        target = cw.target(scope, cw.targets.SimpleSerial2)
        scope.io.nrst = 0
        time.sleep(0.5)
        scope.io.nrst = None
        time.sleep(0.5)
        yield scope, target
    except Exception as e:
        for dev in (target, scope):
            if dev is not None:
                try:
                    dev.dis()
                except Exception:
                    pass

        yield scope, target
    finally:
        for dev in (target, scope):
            if dev is not None:
                try:
                    dev.dis()
                except Exception:
                    pass

@pytest.fixture
def scope(cw_devices):
    return cw_devices[0]


@pytest.fixture
def target(cw_devices):
    return cw_devices[1]

@pytest.fixture(scope="session")
def cw310_devices():
    cw310_dev = None
    cw310_targs = []
    try:
        cw310_dev = cw.target(None, cw.targets.CW310, bsfile="cw310_top_loopback160.bit")
        cw310_targs = [
            cw.target(cw310_dev, cw.targets.SimpleSerial2, usart_num=0),
            cw.target(cw310_dev, cw.targets.SimpleSerial2, usart_num=1),
        ]
        yield cw310_dev, cw310_targs
    except Exception as e:
        print(e)
        for dev in (*cw310_targs, cw310_dev):
            if dev is not None:
                try:
                    dev.dis()
                except Exception:
                    pass
        yield cw310_dev, cw310_targs
    finally:
        for dev in (*cw310_targs, cw310_dev):
            if dev is not None:
                try:
                    dev.dis()
                except Exception:
                    pass

@pytest.fixture
def cw310(cw310_devices):
    return cw310_devices[0]

@pytest.fixture
def cw310_targets(cw310_devices):
    return cw310_devices[1]

XON = 0x11
XOFF = 0x13