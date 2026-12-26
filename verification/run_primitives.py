"""Run the width-parameterized primitive tests with Icarus Verilog."""

import shutil
import subprocess
from pathlib import Path


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    common = root / "rtl" / "common"
    output = root / "build" / "primitives"
    tools = {name: shutil.which(name) for name in ("iverilog", "vvp")}
    if not all(tools.values()):
        raise SystemExit("Put iverilog and vvp on PATH (for example via OSS CAD Suite).")

    sources = sorted((common / "cells").glob("*.sv")) + sorted(common.glob("sm_*.sv"))
    bench = root / "verification" / "tb" / "sm_primitives_tb.sv"
    output.mkdir(parents=True, exist_ok=True)
    for width in (4, 8, 16, 32, 64):
        compiled = output / f"primitives_{width}.vvp"
        subprocess.run(
            [tools["iverilog"], "-g2012", "-s", "sm_primitives_tb",
             f"-Psm_primitives_tb.WIDTH={width}", "-o", compiled, *sources, bench],
            cwd=root,
            check=True,
        )
        subprocess.run([tools["vvp"], compiled], cwd=root, check=True)


if __name__ == "__main__":
    main()
