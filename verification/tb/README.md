# Testbenches

[sm_primitives_tb.sv](sm_primitives_tb.sv) checks the combinational primitives against behavioral arithmetic and logic, and checks register hold, load and synchronous reset priority. It exhausts operands and selectors at widths 4 and 8, and runs directed and seeded randomized cases at 16, 32, and 64. Use the [runner](../run_primitives.py) to reproduce the tests.

Fetch, memory protocol, controller, retire/fault, and CPU integration benches belong to subsequent milestones.
