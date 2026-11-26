from common import *

dev = list(list_ports.grep("TG1001D4A"))
if not RUN_TIGARD[0]:
    # print(RUN_TIGARD[1])
    pytestmark = pytest.mark.skip_silent(reason=RUN_TIGARD[1], allow_module_level=True)
elif len(dev) < 1:
    # print("Could not detect Tigard, skipping tests")
    pytestmark = pytest.mark.skip_silent(reason="Tigard not detected", allow_module_level=True)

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
    if scope is not None:
        scope.io.cdc_enabled = 0
    if target is not None:
        target.xonxoff = 0


def test_sw_flow_control(scope, target, baud=230400, parity="none", stop_bits=1, msg_len=64):
    scope.io.cdc_enabled = 0
    target.baud = baud
    target.parity = parity
    target.stop_bits = stop_bits
    target.xonxoff = 1
    rng = np.random.default_rng()
    tigard_dev = dev[0].device

    with serial.Serial(tigard_dev, baud, parity=PARITY[parity], stopbits=STOP_BITS[stop_bits], timeout=0.25) as ser:
        msg = bytes(bytearray(rng.integers(0x20, 0x7F, size=msg_len, dtype=np.uint8)))

        target.write(msg)

        rtn = ser.read(len(msg))

        num_attempt = 0
        while ser.in_waiting > 0:
            rtn += ser.read(ser.in_waiting)
            time.sleep(0.1)
            assert num_attempt < 10
            num_attempt += 1

        assert rtn == msg

        # confirm we don't send if we get XOFF
        ser.write(bytes([XOFF]))
        while ser.out_waiting > 0:
            pass
        time.sleep(0.5)
        target.write(msg)

        rtn = ser.read(len(msg))
        assert len(rtn) == 0

        ser.write(bytes([XON]))
        rtn = ser.read(len(msg))

        assert rtn == msg

        time.sleep(0.2)
        target.flush()

        # test that we send XOFF when our buffer is full
        msg = bytes(bytearray(rng.integers(0x20, 0x7F, size=SER_RX_BUF_SZ, dtype=np.uint8)))
        ser.write(msg)
        while ser.out_waiting > 0:
            pass
        time.sleep(0.2)

        # buffer should be full, make sure Tigard got XOFF
        rtn = ser.read(1)
        assert rtn == bytes([XOFF])

        # Read our buffer
        rtn = target.read().encode('latin1')
        if len(msg) > SER_RX_BUF_SZ:
            exp_rtn = msg[-SER_RX_BUF_SZ:]
        else:
            exp_rtn = msg[:]
        assert rtn == exp_rtn

        # Make sure Tigard got our XON message
        rtn = ser.read(1)
        assert rtn == bytes([XON])


@pytest.mark.parametrize(SERIAL_PARAMS, RX_CDC_TEST_DATA)
def test_cdc_rx(scope, lowbaud, highbaud, baud, parity, stop_bits, msg_len):
    if lowbaud is False and baud < 230400:
        pytest.skip("use --lowbaud to run")

    if highbaud is False and baud > int(1.5E6):
        pytest.skip("use --highbaud to run")

    scope.io.cdc_enabled = 1
    scope_dev = scope.get_serial_ports()[0]['port']

    rng = np.random.default_rng()

    tigard_dev = dev[0].device
    with serial.Serial(tigard_dev, baud, parity=PARITY[parity], stopbits=STOP_BITS[stop_bits], timeout=2) as ser:
        with serial.Serial(scope_dev, baud, parity=PARITY[parity], stopbits=STOP_BITS[stop_bits], timeout=2) as cw_ser:
            time.sleep(0.25)
            msg = bytearray(rng.integers(256, size=msg_len, dtype=np.uint8))

            ser.write(msg)

            rtn = cw_ser.read(len(msg))

            num_attempt = 0
            while ser.in_waiting > 0:
                rtn += cw_ser.read(ser.in_waiting)
                time.sleep(0.1)
                assert num_attempt < 10
                num_attempt += 1

            assert rtn == msg


@pytest.mark.parametrize(SERIAL_PARAMS, RX_SERIAL_TEST_DATA)
def test_sam_rx(scope, target, lowbaud, highbaud, baud, parity, stop_bits, msg_len):
    if lowbaud is False and baud < 230400:
        pytest.skip("use --lowbaud to run")

    if highbaud is False and baud > int(4E6):
        pytest.skip("use --highbaud to run")

    scope.io.cdc_enabled = 0
    target.baud = baud
    target.parity = parity
    target.stop_bits = stop_bits

    rng = np.random.default_rng()
    tigard_dev = dev[0].device
    with serial.Serial(tigard_dev, baud, parity=PARITY[parity], stopbits=STOP_BITS[stop_bits]) as ser:
        msg = bytes(bytearray(rng.integers(256, size=msg_len, dtype=np.uint8)))

        if len(msg) > SER_RX_BUF_SZ:
            exp_rtn = msg[-SER_RX_BUF_SZ:]
        else:
            exp_rtn = msg[:]
        target.flush()
        ser.write(msg)

        while ser.out_waiting > 0:
            pass
        sleep_scale = 0.003 * (9600 / baud)
        time.sleep(sleep_scale * len(msg))
        rtn = target.read(len(exp_rtn)).encode('latin1')

        assert rtn == exp_rtn


@pytest.mark.parametrize(SERIAL_PARAMS, TX_CDC_TEST_DATA)
def test_cdc_tx(scope, lowbaud, highbaud, baud, parity, stop_bits, msg_len):
    if lowbaud is False and baud < 230400:
        pytest.skip("use --lowbaud to run")

    if highbaud is False and baud > int(1.5E6):
        pytest.skip("use --highbaud to run")

    scope.io.cdc_enabled = 1
    scope_dev = scope.get_serial_ports()[0]['port']

    rng = np.random.default_rng()

    tigard_dev = dev[0].device
    with serial.Serial(tigard_dev, baud, parity=PARITY[parity], stopbits=STOP_BITS[stop_bits], timeout=2) as ser:
        with serial.Serial(scope_dev, baud, parity=PARITY[parity], stopbits=STOP_BITS[stop_bits], timeout=2) as cw_ser:
            msg = bytearray(rng.integers(256, size=msg_len, dtype=np.uint8))

            cw_ser.write(msg)
            while cw_ser.out_waiting > 0:
                pass

            rtn = ser.read(len(msg))

            num_attempt = 0
            while ser.in_waiting > 0:
                rtn += ser.read(ser.in_waiting)
                time.sleep(0.1)
                assert num_attempt < 10
                num_attempt += 1

            assert rtn == msg


@pytest.mark.parametrize(SERIAL_PARAMS, TX_SERIAL_TEST_DATA)
def test_sam_tx(scope, target, lowbaud, highbaud, baud, parity, stop_bits, msg_len):
    if lowbaud is False and baud < 230400:
        pytest.skip("use --lowbaud to run")

    if highbaud is False and baud > int(4E6):
        pytest.skip("use --highbaud to run")

    scope.io.cdc_enabled = 0
    target.baud = baud
    target.parity = parity
    target.stop_bits = stop_bits

    rng = np.random.default_rng()
    tigard_dev = dev[0].device
    with serial.Serial(tigard_dev, baud, parity=PARITY[parity], stopbits=STOP_BITS[stop_bits], timeout=2) as ser:
        msg = bytearray(rng.integers(256, size=msg_len, dtype=np.uint8))

        target.write(msg)

        rtn = ser.read(len(msg))

        num_attempt = 0
        while ser.in_waiting > 0:
            rtn += ser.read(ser.in_waiting)
            time.sleep(0.1)
            assert num_attempt < 10
            num_attempt += 1

        assert rtn == msg