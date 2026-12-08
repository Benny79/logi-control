"""Typed helpers for the HID++ 2.0 features we use."""
from .hidpp import F_BATTERY_VOLTAGE, F_DPI, F_REPORT_RATE

# Approximate Li-ion voltage -> percent curve (millivolts). An estimate, not Logitech's own figure.
_CURVE = ((4186, 100), (4067, 90), (3989, 80), (3922, 70), (3859, 60), (3811, 50),
          (3778, 40), (3751, 30), (3717, 20), (3671, 10), (3646, 5), (3579, 2), (3500, 0))


def battery(dev):
    r = dev.call(F_BATTERY_VOLTAGE, 0)
    mv, flags = int.from_bytes(r[0:2], "big"), r[2]
    pct = next((p for v, p in _CURVE if mv >= v), 0)
    return {"millivolts": mv, "estimated_percent": pct, "flags": flags}


def dpi_info(dev):
    """Returns sensor 0's current/default DPI and supported values (list or range)."""
    cur = dev.call(F_DPI, 2, bytes([0]))
    current = int.from_bytes(cur[1:3], "big")
    default = int.from_bytes(cur[3:5], "big")
    lst = dev.call(F_DPI, 1, bytes([0]))[1:]
    vals = [int.from_bytes(lst[i:i + 2], "big") for i in range(0, 14, 2)]
    values, step = [], None
    for v in vals:
        if v == 0:
            break
        if v >> 13 == 0b111:           # 0xE000 | step marks a range
            step = v & 0x1FFF
        else:
            values.append(v)
    out = {"current": current, "default": default}
    if step and len(values) >= 2:
        out["range"] = {"min": values[0], "max": values[-1], "step": step}
    else:
        out["list"] = values
    return out


def set_dpi(dev, dpi):
    info = dpi_info(dev)
    rng = info.get("range")
    if rng and not (rng["min"] <= dpi <= rng["max"] and (dpi - rng["min"]) % rng["step"] == 0):
        raise ValueError(f"DPI must be {rng['min']}-{rng['max']} in steps of {rng['step']}")
    if "list" in info and dpi not in info["list"]:
        raise ValueError(f"DPI must be one of {info['list']}")
    dev.call(F_DPI, 3, bytes([0]) + dpi.to_bytes(2, "big"))
    return dpi_info(dev)["current"]


def report_rates(dev):
    """Supported polling intervals in ms, and the current one."""
    mask = dev.call(F_REPORT_RATE, 0)[0]
    supported = [bit + 1 for bit in range(8) if mask & (1 << bit)]
    current = dev.call(F_REPORT_RATE, 1)[0]
    return {"supported_ms": supported, "current_ms": current,
            "current_hz": round(1000 / current) if current else None}


def set_report_rate(dev, ms):
    info = report_rates(dev)
    if ms not in info["supported_ms"]:
        raise ValueError(f"interval must be one of {info['supported_ms']} ms")
    dev.call(F_REPORT_RATE, 2, bytes([ms]))
    return report_rates(dev)["current_ms"]
