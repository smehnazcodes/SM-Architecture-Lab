# Synthesis scripts

The [width study runner](run_width_study.py) synthesizes the [registered ALU harness](width_datapath.sv) with Yosys and routes each width with nextpnr-ice40 on HX8K CT256 using fixed seeds 7/19/43 at 25 MHz. It records source hashes, mapped resources, packed cells and internal timing estimates. Reproduce it from the lab root with `python synthesis/scripts/run_width_study.py`. Unconstrained I/O is intentional for this internal-path comparison; this is not a board bitstream workflow.
