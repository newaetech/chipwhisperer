import time
from itertools import product
import numpy as np
import pytest
import serial

from common import *

if not RUN_SAM4S[0]:
    # print(RUN_SAM4S[1])
    pytestmark = pytest.mark.skip_silent(reason=RUN_SAM4S[1], allow_module_level=True)

RX_MSG_LENS = (SER_RX_BUF_SZ // 2, SER_RX_BUF_SZ, SER_RX_BUF_SZ * 2)
TX_MSG_LENS = (64, 256, 512, 1024)
BAUDS = (38400, 230400, int(1E6), int(2E6), int(4E6), int(5E6), int(8E6), int(10E6), int(12E6))
CDC_BAUDS = (38400, 230400, int(1E6), int(1.5E6), int(2E6))
STOP_BITS = {1: serial.STOPBITS_ONE, 2: serial.STOPBITS_TWO}  # NOTE: Tigard doesn't support 1.5 stop bits
PARITY = {
    "none": serial.PARITY_NONE,
    "odd": serial.PARITY_ODD,
    "even": serial.PARITY_EVEN,
    "mark": serial.PARITY_MARK,
    "space": serial.PARITY_SPACE,
}

RX_SERIAL_TEST_DATA = list(product(BAUDS, PARITY.keys(), STOP_BITS.keys(), RX_MSG_LENS))
TX_SERIAL_TEST_DATA = list(product(BAUDS, PARITY.keys(), STOP_BITS.keys(), TX_MSG_LENS))

TX_CDC_TEST_DATA = list(product(CDC_BAUDS, PARITY.keys(), STOP_BITS.keys(), TX_MSG_LENS))
RX_CDC_TEST_DATA = list(product(CDC_BAUDS, PARITY.keys(), STOP_BITS.keys(), RX_MSG_LENS))

SERIAL_PARAMS = "baud,parity,stop_bits,msg_len"

XON = 0x11
XOFF = 0x13

WASTE_CYCLES = (10000, 20000, 30000, 40000, 50000)
RETURN_LENGTHS = (180, 200, 220, 240, 249)

@pytest.fixture(autouse=True)
def reset_usart_settings(scope, target):
    yield
    scope.io.cdc_enabled = 0
    target.xonxoff = 0
    target.baud = 230400
    target.stop_bits = 1
    target.parity = "none"
    if scope._is_husky or scope._is_husky_plus:
        scope.adc.stream_mode = False


@pytest.mark.parametrize(SERIAL_PARAMS, RX_SERIAL_TEST_DATA)
def test_sam_stream(scope, target, baud, parity, stop_bits, msg_len, clock=20E6, samples=1E6):
    if not (scope._is_husky or scope._is_husky_plus):
        pytest.skip("Stream test only valid on Husky/Plus")
    scope.io.cdc_enabled = 0

    target.baud = baud
    scope.adc.bits_per_sample = 8
    target.parity = parity
    target.stop_bits = stop_bits

    scope.clock.clkgen_freq = clock
    scope.clock.adc_mul = 1
    scope.adc.stream_mode = True
    scope.trigger.triggers = 'tio1'
    scope.adc.basic_mode = "rising_edge"
    scope.adc.samples = int(samples)

    rng = np.random.default_rng()
    msg = bytes(bytearray(rng.integers(256, size=msg_len, dtype=np.uint8)))

    if len(msg) > SER_RX_BUF_SZ:
        exp_rtn = msg[-SER_RX_BUF_SZ:]
    else:
        exp_rtn = msg[:]

    scope.arm()
    target.flush()
    target.write(msg)

    while target.in_waiting_tx() > 0:
        pass
    time.sleep(0.1)
    rtn = target.read(len(exp_rtn)).encode('latin1')

    assert not scope.capture()
    assert len(scope.get_last_trace()) == scope.adc.samples
    assert rtn == exp_rtn


@pytest.mark.parametrize(SERIAL_PARAMS, RX_CDC_TEST_DATA)
def test_cdc_rapid(scope, target, baud, parity, stop_bits, msg_len):
    #msg_len *= 5
    scope.io.cdc_enabled = 1
    scope_dev = scope.get_serial_ports()[0]['port']

    rng = np.random.default_rng()
    msg_sz = min(1024, target.tx_buf_size)

    with serial.Serial(scope_dev, baud, parity=PARITY[parity], stopbits=STOP_BITS[stop_bits], timeout=0.2) as cw_ser:
        while msg_len > 0:
            msg = bytearray(rng.integers(256, size=msg_sz, dtype=np.uint8))
            msg_len -= msg_sz

            cw_ser.write(msg)
            while cw_ser.out_waiting > 0:
                pass

            rtn = cw_ser.read(len(msg))
            assert rtn == msg


@pytest.mark.parametrize(SERIAL_PARAMS, RX_SERIAL_TEST_DATA)
def test_sam(scope, target, baud, parity, stop_bits, msg_len):
    scope.io.cdc_enabled = 0
    target.baud = baud
    target.parity = parity
    target.stop_bits = stop_bits

    rng = np.random.default_rng()
    msg = bytes(bytearray(rng.integers(256, size=msg_len, dtype=np.uint8)))

    if len(msg) > SER_RX_BUF_SZ:
        exp_rtn = msg[-SER_RX_BUF_SZ:]
    else:
        exp_rtn = msg[:]
    target.flush()
    target.write(msg)

    while target.in_waiting_tx() > 0:
        pass
    rtn = target.read(len(exp_rtn)).encode('latin1')

    assert rtn == exp_rtn


PREVIOUS_FIRMWARE = 'loopback'


@pytest.mark.parametrize("waste_cycles, return_length", list(product(WASTE_CYCLES, RETURN_LENGTHS)))
def test_high_stress(scope, target, waste_cycles, return_length):
    global PREVIOUS_FIRMWARE

    if not (scope._is_husky or scope._is_husky_plus):
        pytest.skip("Stress test only valid on Husky/Plus")

    if PREVIOUS_FIRMWARE != 'bw_stress':
        scope.default_setup(verbose=False)
        scope.clock.adc_mul = 1
        cw.program_target(scope, cw.programmers.SAM4SProgrammer, "test_bw_stress.hex")
        PREVIOUS_FIRMWARE = 'bw_stress'
        time.sleep(1)

    if scope._is_husky_plus:
        scope.adc.samples = 270000
    else:
        scope.adc.samples = 130000
        waste_cycles = waste_cycles // 3

    target.flush()
    scope.arm()
    msg = waste_cycles.to_bytes(4, 'little') + return_length.to_bytes(4, 'little')
    target.send_cmd(0x01, 1, msg)
    assert scope.capture(poll_done=True) is False
    data = target.read_cmd('r', return_length)
    assert data is not None
    data = data[3:-2]
    target.simpleserial_wait_ack()
    for i in range(0, return_length):
        expected = (i * (i * 7)) & 0xFF
        assert data[i] == expected, f"Data mismatch at index {i}: expected {expected}, got {data[i]}"