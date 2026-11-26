from common import *

LOOPBACK_FW = "nano_test_fw/serial-config-CWNANO.hex"

NANO_MAX_BAUD = int(1E6)

# Default boot baud rate of serial_config-CWNANO.hex (230400 for SS_VER_2_1 HAL, 38400 if unpatched)
DEFAULT_SS2_BAUD = 230400 * 30 // 7.5

PARITY_CMD = {'none': 0, 'even': 1, 'odd': 2}
STOP_BITS_CMD = {1: 0, 2: 1}

RX_MSG_LENS = (SER_RX_BUF_SZ // 2, SER_RX_BUF_SZ, SER_RX_BUF_SZ * 2)
TX_MSG_LENS = (64, 256, 512, 1024)
BAUDS = (38400, 230400, int(1E6))
CDC_BAUDS = (38400, 230400, int(1E6))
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


if not RUN_NANO[0]:
    # print(RUN_NANO[1])
    pytestmark = pytest.mark.skip_silent(reason=RUN_NANO[1], allow_module_level=True)


@pytest.fixture(scope="session", autouse=True)
def setup_nano_clkout(cw_devices):
    scope_dev, _ = cw_devices
    if isinstance(scope_dev, cw.scopes.CWNano):
        scope_dev.io.clkout = 30E6


def test_program_firmware(scope):
    cw.program_target(scope, cw.programmers.STM32FProgrammer, LOOPBACK_FW)


def reset_target(scope):
    scope.io.nrst = 'low'
    time.sleep(0.55)
    scope.io.nrst = 'high_z'
    time.sleep(0.55)


def configure_target_loopback(scope, target, baud, parity, stop_bits):
    """Reset the STM32F0 out of loopback mode, apply serial settings via SS2, and re-enter loopback."""
    scope.io.cdc_enabled = 0

    # Re-sync host UART to the STM32F0's boot SimpleSerial2 settings
    target.baud = DEFAULT_SS2_BAUD
    target.parity = 'none'
    target.stop_bits = 1
    target.flush()

    # 1. Set parity ('p')
    target.send_cmd('p', 0, [PARITY_CMD[parity]])
    target.simpleserial_wait_ack()
    target.parity = parity

    # 2. Set stop bits ('s')
    target.send_cmd('s', 0, [STOP_BITS_CMD[stop_bits]])
    target.simpleserial_wait_ack()
    target.stop_bits = stop_bits

    # 3. Set baud rate ('b')
    target.send_cmd('b', 0, bytearray(int(baud).to_bytes(4, 'little')))
    target.baud = baud
    target.flush()


@pytest.fixture(autouse=True)
def reset_usart_settings(scope, target):
    yield
    if scope is not None:
        scope.io.cdc_enabled = 0
    if target is not None:
        if hasattr(target, "xonxoff"):
            target.xonxoff = 0
        target.parity = 'none'
        target.stop_bits = 1
        target.baud = DEFAULT_SS2_BAUD


@pytest.mark.parametrize(SERIAL_PARAMS, RX_SERIAL_TEST_DATA)
def test_sam(scope, target, baud, parity, stop_bits, msg_len):
    if parity == 'space' or parity == 'mark':
        pytest.skip(f"Parity setting {parity} not available on STM32F0")

    reset_target(scope)
    configure_target_loopback(scope, target, baud, parity, stop_bits)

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


@pytest.mark.parametrize(SERIAL_PARAMS, RX_CDC_TEST_DATA)
def test_cdc_rapid(scope, target, baud, parity, stop_bits, msg_len):
    if parity == 'space' or parity == 'mark':
        pytest.skip(f"Parity setting {parity} not available on STM32F0")
    #msg_len *= 5
    # Configure STM32F0 over SimpleSerial2 before handing UART control over to USB CDC
    reset_target(scope)
    configure_target_loopback(scope, target, baud, parity, stop_bits)

    scope.io.cdc_enabled = 1
    scope_dev = scope.get_serial_ports()[0]['port']

    rng = np.random.default_rng()
    msg_sz = 1024

    with serial.Serial(
        scope_dev,
        baud,
        parity=PARITY[parity],
        stopbits=STOP_BITS[stop_bits],
        timeout=0.5,
    ) as cw_ser:
        while msg_len > 0:
            chunk_len = min(msg_sz, msg_len)
            msg = bytearray(rng.integers(256, size=chunk_len, dtype=np.uint8))
            msg_len -= chunk_len

            cw_ser.write(msg)
            while cw_ser.out_waiting > 0:
                pass

            rtn = cw_ser.read(len(msg))
            assert rtn == msg