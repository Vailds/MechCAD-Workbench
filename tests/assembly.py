"""Offline geometry checks for the shaft and sleeve example in the README."""
from pathlib import Path
import math
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import engineer
import server


def check():
    plan = dict(
        inputs=[dict(id="diam", value=16), dict(id="gap", value=1)],
        derived=[dict(id="bore", expr="diam + gap")],
        parts=[
            dict(name="shaft", shape="shaft along Z", params=["diam"],
                 center=[0, 0, 0], size=["diam", "diam", 60]),
            dict(name="sleeve", shape="tube along Z", params=["bore"],
                 center=[0, 0, 0], size=[32, 32, 24]),
        ],
    )
    scripts = [
        'result = cq.Workplane("XY").circle(diam/2).extrude(60)',
        'result = cq.Workplane("XY").circle(16).circle(bore/2).extrude(24)',
    ]
    for diameter, gap in [(16, 1), (20, 1), (16, -2)]:
        plan["inputs"][0]["value"] = diameter
        plan["inputs"][1]["value"] = gap
        script = engineer.compose(plan, scripts)
        built = server.run(script, "build")
        assert built["count"] == 2 and built["size"] == [32, 32, 60], built.get("error")
        assert built["extents"][0] == [diameter, diameter, 60]
        if gap < 0:
            a, b, overlap = built["conflicts"][0]
            assert (a, b) == (0, 1)
            assert math.isclose(overlap, math.pi * (8**2 - 7**2) * 24, abs_tol=0.001)
        else:
            assert not built["conflicts"]
            expected = math.pi * ((diameter/2)**2 * 60 + (16**2 - ((diameter+gap)/2)**2) * 24)
            assert math.isclose(built["volume"], expected, abs_tol=0.001)
            step = server.run(script, "step")
            assert step.startswith(b"ISO-10303-21") and b"part_1" in step and b"part_2" in step
    print("Assembly dimensions, linked bore, STEP and interference checks passed.")


if __name__ == "__main__":
    check()
