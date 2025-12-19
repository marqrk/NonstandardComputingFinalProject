import numpy as np
from BridgeInterface import BridgeInterface, configIDs

# -------------------------------------------------
# HARDWARE / SCALING SETTINGS
# -------------------------------------------------

PORT = "COM5"          # change if needed
NUM_CHANNELS = 3       # interleaved channels from bridge
A_CHANNEL = 0
B_CHANNEL = 1
Y_CHANNEL = 2

ADC_FULL_SCALE_V = 3.3

# Knob scaling (treat knob range as 0..1)
KNOB_MIN_V = 1.656
KNOB_MAX_V = 2.666
KNOB_RANGE_V = KNOB_MAX_V - KNOB_MIN_V

# Reject if expected Y would overload
OVERLOAD_V = 2.821
OVERLOAD_MARGIN = 0.01

# Compare tolerance
TOL_V = 0.05

# Allow a little measurement slop
KNOB_MARGIN_V = 0.03

# -------------------------------------------------
# BRIDGE SINGLETON
# -------------------------------------------------

_bridge = None


def connect_bridge(port=PORT):
    global _bridge
    if _bridge is not None and _bridge.ready():
        return _bridge

    b = BridgeInterface()
    if not b.connect(port):
        raise RuntimeError("Could not connect to bridge on port {}".format(port))

    # Try to request 3 channels; firmware readback may be unreliable.
    b.writeConfig(configIDs.CHANNEL_COUNT.value, NUM_CHANNELS - 1)

    _bridge = b
    return _bridge


def close_bridge():
    global _bridge
    try:
        if _bridge is not None and _bridge.ready():
            _bridge.openPort.close()
    except Exception:
        pass
    _bridge = None


# -------------------------------------------------
# ADC CAPTURE
# -------------------------------------------------

def _capture_all_channels_volts():
    b = connect_bridge()
    ok, buf = b.readBuffer()
    if not ok:
        raise RuntimeError("Failed to read buffer")

    data = np.frombuffer(buf, dtype=np.uint8)

    chans_codes = [
        data[ch::NUM_CHANNELS].astype(np.float32)
        for ch in range(NUM_CHANNELS)
    ]
    chans_volts = [(c / 255.0) * ADC_FULL_SCALE_V for c in chans_codes]
    return chans_volts


def read_ABY():
    chans = _capture_all_channels_volts()
    A_v = float(np.mean(chans[A_CHANNEL]))
    B_v = float(np.mean(chans[B_CHANNEL]))
    Y_v = float(np.mean(chans[Y_CHANNEL]))
    return A_v, B_v, Y_v


# -------------------------------------------------
# SCALING
# -------------------------------------------------

def voltage_to_unit_raw(v):
    return (v - KNOB_MIN_V) / KNOB_RANGE_V


def voltage_to_unit(v):
    u = voltage_to_unit_raw(v)
    return np.clip(u, 0.0, 1.0)


def unit_to_voltage(u):
    return KNOB_MIN_V + u * KNOB_RANGE_V


# -------------------------------------------------
# EXPRESSION EVAL (IN UNIT SPACE)
# -------------------------------------------------

def eval_expr_units(expr, A_unit, B_unit):
    if isinstance(expr, (int, float)):
        return float(expr)

    if isinstance(expr, str):
        if expr == "A":
            return float(A_unit)
        if expr == "B":
            return float(B_unit)
        raise ValueError("Unknown variable: {}".format(expr))

    op = expr[0]

    if op == "var":
        name = expr[1]
        if name == "A":
            return float(A_unit)
        if name == "B":
            return float(B_unit)
        raise ValueError("Unknown variable: {}".format(name))

    if op == "add":
        _, e1, e2 = expr
        return eval_expr_units(e1, A_unit, B_unit) + eval_expr_units(e2, A_unit, B_unit)

    if op == "sub":
        _, e1, e2 = expr
        return eval_expr_units(e1, A_unit, B_unit) - eval_expr_units(e2, A_unit, B_unit)

    if op == "neg":
        _, e1 = expr
        return -eval_expr_units(e1, A_unit, B_unit)

    if op == "scale":
        _, k, e1 = expr
        return float(k) * eval_expr_units(e1, A_unit, B_unit)

    if op == "mul":
        _, e1, e2 = expr
        return eval_expr_units(e1, A_unit, B_unit) * eval_expr_units(e2, A_unit, B_unit)

    raise ValueError("Unknown expression op: {}".format(op))


# -------------------------------------------------
# MAIN TEST FUNCTION (GUI CALLS THIS)
# -------------------------------------------------

def test_expression(expr):
    A_v, B_v, Y_v = read_ABY()

    # Basic sanity: A and B should sit in knob range (with margin)
    if not (KNOB_MIN_V - KNOB_MARGIN_V <= A_v <= KNOB_MAX_V + KNOB_MARGIN_V):
        info = {"reason": "A_out_of_range", "A_volt": A_v, "B_volt": B_v, "Y_volt": Y_v}
        return "fail", info

    if not (KNOB_MIN_V - KNOB_MARGIN_V <= B_v <= KNOB_MAX_V + KNOB_MARGIN_V):
        info = {"reason": "B_out_of_range", "A_volt": A_v, "B_volt": B_v, "Y_volt": Y_v}
        return "fail", info

    # Reject if measured output is clipped/overloaded
    if Y_v >= (OVERLOAD_V - OVERLOAD_MARGIN):
        info = {"reason": "measured_overload", "A_volt": A_v, "B_volt": B_v, "Y_volt": Y_v}
        return "reject_overload", info

    A_u_raw = voltage_to_unit_raw(A_v)
    B_u_raw = voltage_to_unit_raw(B_v)
    A_u = voltage_to_unit(A_v)
    B_u = voltage_to_unit(B_v)

    Y_u_expected = eval_expr_units(expr, A_u, B_u)
    Y_v_expected = unit_to_voltage(Y_u_expected)

    info = {
        "A_volt": A_v,
        "B_volt": B_v,
        "Y_volt": Y_v,
        "A_unit_raw": float(A_u_raw),
        "B_unit_raw": float(B_u_raw),
        "A_unit": float(A_u),
        "B_unit": float(B_u),
        "Y_unit_expected": float(Y_u_expected),
        "Y_volt_expected": float(Y_v_expected),
        "overload_v": OVERLOAD_V,
        "tolerance_v": TOL_V,
    }

    # Reject if expected would overload
    if Y_v_expected > OVERLOAD_V:
        info["reason"] = "expected_overload"
        return "reject_overload", info

    err = abs(Y_v - Y_v_expected)
    info["abs_error_v"] = float(err)

    if err <= TOL_V:
        return "pass", info
    return "fail", info
