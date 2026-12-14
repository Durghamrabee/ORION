"""Offline engineering analyses. All inputs are data, never code or device commands."""

import cmath
import json
import math
import secrets
import shutil
import subprocess
from pathlib import Path

from .science import finite, DependencyMissing
from .telemetry import parse_line


def pid(gain, tau, kp=None, ki=None, kd=0, target=None):
    """Unity feedback with derivative on measurement and a first-order plant."""
    gain = finite(gain, 0.01, 100)
    tau = finite(tau, 0.01, 1000)
    kd = finite(kd, 0, 1000)
    mass = tau + kd * gain
    if target is not None:
        if kp is not None or ki is not None:
            raise ValueError("Choose design or analysis")
        target = finite(target, 0.01, 1000)
        kp, ki = mass / (gain * target), 1 / (gain * target)
    else:
        kp = finite(kp, 0, 10000)
        ki = finite(ki, 0.001, 10000)
    # Error e(0)=1, e'(0)=-K*kp/mass. Characteristic polynomial s²+a*s+b.
    a, b = (1 + gain * kp) / mass, gain * ki / mass
    d = cmath.sqrt(a * a - 4 * b)
    fast = (-a - d) / 2
    slow = b / fast
    slope = -gain * kp / mass

    def output(t):
        if target is not None:
            return -math.expm1(-t / target)
        if abs(slow - fast) < 1e-9 * abs(fast):
            error = (1 + (slope - fast) * t) * cmath.exp(fast * t)
        else:
            error = ((slope - fast) * cmath.exp(slow * t) + (slow - slope) * cmath.exp(fast * t)) / (
                slow - fast
            )
        return 1 - error.real

    duration = 8 * (target if target else -1 / slow.real)
    times = [i * duration / 400 for i in range(401)]
    values = [output(t) for t in times]
    return {
        "method": "PID unit step",
        "gain": gain,
        "tau_s": tau,
        "kp": kp,
        "ki": ki,
        "kd": kd,
        "time_s": times,
        "response": values,
        "stable": max(slow.real, fast.real) < 0,
        "sampled_overshoot_percent": 100 * max(0, max(values) - 1),
        "assumptions": "K/(tau*s+1), ideal derivative on measurement, no limits or delay. Simulation only.",
    }


def telemetry(lines):
    if not isinstance(lines, str) or not 1 <= len(lines.splitlines()) <= 200:
        raise ValueError("Invalid sample series")
    rows = [parse_line(line) for line in lines.splitlines()]
    values = [r["adc_raw"] for r in rows]
    jumps = sum(b["seq"] != (a["seq"] + 1) % 2**32 for a, b in zip(rows, rows[1:], strict=False))
    return {
        "method": "ESP32 ADC",
        "samples": len(values),
        "min": min(values),
        "max": max(values),
        "mean": sum(values) / len(values),
        "sequence_discontinuities": jumps,
        "time_s": [r["uptime_ms"] / 1000 for r in rows],
        "response": values,
        "assumptions": "Submitted JSON lines, raw ADC counts vs uptime. No live hardware.",
    }


def simulink():
    exe = shutil.which("matlab")
    if not exe:
        raise DependencyMissing("Install licensed MATLAB and Simulink.")
    result = subprocess.run(
        [exe, "-batch", "orion_rc_demo()"],
        cwd=Path(__file__).parent.resolve(),
        capture_output=True,
        text=True,
        timeout=180,
        check=True,
    )
    for line in reversed(result.stdout.splitlines()):
        if line.strip().startswith("{"):
            data = json.loads(line)
            actual = finite(data["actual_v"], 0, 1)
            return {
                "method": "Simulink RC",
                "actual_v": actual,
                "verified": abs(actual - (1 - math.exp(-5))) < 1e-4,
            }
    raise ValueError("No simulation result")


def summarize(value):
    return "\n".join(
        f"{k} = {v:.6g}" if type(v) is float else f"{k} = {v}"
        for k, v in value.items()
        if isinstance(v, (str, float, int))
    )


def report(root, value):
    from reportlab.pdfgen import canvas
    from reportlab.lib.utils import simpleSplit

    directory = root / "reports"
    directory.mkdir(mode=0o700, exist_ok=True)
    path = directory / ("ORION-" + secrets.token_hex(8) + ".pdf")
    import os

    with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as out:
        pdf = canvas.Canvas(out, pagesize=(595, 842))
        pdf.setTitle("ORION Engineering Report")
        pdf.setFillColorRGB(0.05, 0.15, 0.22)
        pdf.rect(0, 740, 595, 102, fill=True, stroke=False)
        pdf.setFillColorRGB(0.45, 0.92, 0.98)
        pdf.setFont("Helvetica-Bold", 22)
        pdf.drawString(42, 780, "ORION   /   Engineering report")
        pdf.setFillColorRGB(0.05, 0.15, 0.22)
        pdf.setFont("Helvetica", 11)
        y = 706
        for line in summarize(value).splitlines():
            for part in simpleSplit(line, "Helvetica", 11, 500):
                pdf.drawString(42, y, part)
                y -= 18
        if "response" in value:
            times, samples = value["time_s"], value["response"]
            lo, hi = min(samples), max(samples)
            start, end = min(times), max(times)
            pdf.setFont("Helvetica-Bold", 12)
            pdf.drawString(42, 394, "Response / time (s)")
            pdf.setFont("Helvetica", 10)
            pdf.drawString(42, 102, f"Time {start:.5g} .. {end:.5g} s     Range {lo:.5g} .. {hi:.5g}")
            pdf.rect(42, 126, 508, 245)
            pdf.setStrokeColorRGB(0, 0.46, 0.55)
            pdf.setLineWidth(1.6)
            line = pdf.beginPath()
            for i, (t, v) in enumerate(zip(times, samples, strict=True)):
                (line.lineTo if i else line.moveTo)(
                    42 + 508 * (t - start) / (end - start or 1), 126 + 245 * (v - lo) / (hi - lo or 1)
                )
            pdf.drawPath(line)
        pdf.drawString(
            42, 48, "ORION   /   Offline analysis     |     Validate assumptions before use."
        )
        pdf.save()
    return path


def analyze(tool, inputs):
    from .spice import divider
    from .science import step_response
    from .plc import simulate
    from .calculations import calculate

    if not isinstance(tool, str) or not isinstance(inputs, dict):
        raise ValueError("Invalid analysis")
    if tool == "calculate":
        result = calculate(**inputs)
        return {
            "method": result["formula"],
            **result["inputs"],
            **result["outputs"],
            "assumptions": result["assumptions"],
        }
    if tool == "plc":
        result = simulate(**inputs)
        return {
            "method": "PLC simulation",
            **inputs,
            "interlock_ok": result["interlock_ok"],
            "cycle_s": result["cycle_s"],
        }
    if tool == "divider":
        if set(inputs) != {"vin", "r1", "r2"}:
            raise ValueError("Invalid divider inputs")
        return {**inputs, **divider(**inputs)}
    return {"pid": pid, "telemetry": telemetry, "simulink": simulink, "control": step_response}[tool](
        **inputs
    )
