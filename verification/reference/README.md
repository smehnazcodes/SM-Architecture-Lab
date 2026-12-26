# Independent SM-16 v1 reference model

```powershell
python verification/reference/sm16_model.py build/sm16.bin
python -m unittest discover -s verification -p "test_sm16.py" -v
```

The model consumes raw program bytes and emits JSON lines: one `retire` per completed instruction (including HALT), or a terminal `fault`. Integers are JSON numbers, not hex strings. Retirement reports instruction-start PC, header, optional extension, next PC and only the writes that occurred (unused write fields are null). A fault reports the instruction-start PC, cause, and bad address where applicable. Exit status is 0 for HALT, 1 for an architectural fault, and 2 for invalid input, an unspecified uninitialized read, or the step limit.

The model does not import the assembler or share RTL behavior, tick clock cycles, or predict uninitialized values. Use `Machine` to load an image, start, step, and inspect state. For deterministic comparisons, initialize every word a program will read; a mapped word beyond the loaded image has no extra hardware bounds check.

Pass --enable-shl only when comparing the experimental [SHL configuration](../../docs/architecture/sm16-shl.md) of the RTL.
