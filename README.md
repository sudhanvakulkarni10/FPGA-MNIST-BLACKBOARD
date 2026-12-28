# FPGA MNIST Digit Classifier on Real Digital BlackBoard

A single-layer INT8 classifier for handwritten digits, running on the
programmable logic of a Zynq-7007S (Real Digital BlackBoard).

## How it works
PC GUI (draw digit) -> UART (115200 baud) -> ARM processor -> Global Timer
re-timed AXI GPIO -> Verilog UART receiver (SLCR reset resynchronization)
-> three-stage pipelined classifier (10 dot products + argmax) -> 7-segment
display. The ARM also reads the digit back through GPIO2. This minimal
PS-PL bridge uses no DMA, no custom AXI IP, and no HLS.

## Setup
- Board: Real Digital BlackBoard (Zynq-7007S, part `xc7z007sclg400-1`)
- Tools: Vivado / Vitis 2026.1 (`test_1_mini` / `mnist_bd_wrapper`)
- Fabric clock (`FCLK_CLK0`): 100 MHz
- `stdin`/`stdout`: `ps7_uart_1`, 115200 baud (`PROG UART`, `J10`)
- Memory: Vitis program runs from on-chip memory (`ps7_ram_0_memory_0`, base `0x0`, size `0x30000`, stack `0x2000`)

## Files
- `rtl/` : Verilog (classifier and UART receiver)
- `constraints/` : 7-segment pin constraints (clock and UART come from the processor)
- `software/` : C code for the ARM
- `pc/` : GUI, training and accuracy scripts
- `weights/` : INT8 weights loaded by `$readmemb` (the file must be named `trained_weights.txt`)
- `hardware/` : exported hardware (XSA)
- `images/` : block design, timing, utilization and results

## Running
1. Add `rtl/*.v`, `constraints/blackboard.xdc` and `weights/trained_weights.txt` to a Vivado project
   (part `xc7z007sclg400-1`), build the block design shown in `images/block_design.png`,
   and generate the bitstream.
2. Export hardware, create a Vitis platform and app, map linker script (`lscript.ld`) sections
   to `ps7_ram_0_memory_0` (OCM), and run `software/helloworld.c`.
3. Close any serial monitor holding the COM port and run `pc/live_gui.py`.
   Change `SERIAL_PORT` to your own COM port (e.g., `COM6` on the test PC).

## Results
- **Software accuracy (deployed INT8 weights):** **94.07%** (9,407 / 10,000) on the
  10,000-image MNIST test split. The model was trained on all 70,000 images, so this is
  **not a held-out result**.
- **Physical visual check:** **8/9** visual match across the captured 0-9 physical board
  photo set (functional spot-check; automated on-board batch accuracy over the full test
  set was not measured).
- **Calculated RTL compute latency (compute-only):** **78.55 µs** (~78.6 µs) for a
  three-stage pipeline sustaining ~1 MAC/cycle across 7,840 MACs (~7,855 clock cycles at
  100 MHz, ~15 cycles / ~0.19% pipeline overhead; excludes UART transfer).
- **Measured end-to-end UART RTT:** **145.07 ms** average (143.31 ms min / 156.15 ms max)
  across 10/10 consecutive read-only runs on `sim_test_digit.txt` (all returning digit `3`),
  yielding **6.89 images/s** end-to-end throughput (UART-limited).
- **Host-side NumPy timing check:** **5.30 µs** median (5.29 µs mean, 5.10 µs min,
  5.40 µs p95, 13.60 µs max; 1,000 timed iterations after 100 warm-up runs via
  `time.perf_counter()`, `int32` accumulation; `float32` reference 5.60 µs median).

### Post-Implementation Utilization (`mnist_bd_wrapper`, Vivado)

| Resource | Used | Available | Utilization % |
| :--- | :---: | :---: | :---: |
| Slice LUTs | 4,004 | 14,400 | 27.81% |
| LUTRAM (`LUT as Memory`) | 1 | 6,000 | 0.02% |
| Flip-Flops (`Slice Registers`) | 7,380 | 28,800 | 25.63% |
| Block RAM Tile (`BRAM`) | 0 | 50 | 0.00% |
| DSPs | 0 | 66 | 0.00% |
| Bonded IOB (`IO`) | 11 | 100 | 11.00% |
| BUFG (`BUFGCTRL`) | 1 | 32 | 3.13% |

### Timing & Power (100 MHz, Vivado)
- **Setup:** `WNS = 1.021 ns`, `TNS = 0 ns` (0 failing endpoints)
- **Hold:** `WHS = 0.078 ns`, `THS = 0 ns` (0 / 15,589 failing endpoints)
- **Pulse Width:** `WPWS = 4.02 ns`, `TPWS = 0 ns` (0 / 7,382 failing endpoints)
- **On-Chip Power (Vivado estimate — not physically rail-measured):** **1.31 W** total
  (`Medium` confidence, `40.1 °C` junction temp, `44.9 °C` / `3.8 W` thermal margin,
  `11.5 °C/W` effective θJA); Dynamic `1.192 W` (91%: PS7 `1.174 W`, Clocks `0.013 W`,
  Signals `0.002 W`, Logic `0.002 W`, I/O `<0.001 W`); Static `0.118 W` (9%, PL static).

## Notes
- `train_and_convert.py` is the original script that produced the weights.
  It optionally reads `sim_test_digit.txt`, which the GUI creates.
- Power (`1.31 W`) is a Vivado post-implementation estimate rather than a physical
  wall/rail measurement, and end-to-end throughput (`6.89 images/s`) is dominated by
  115200-baud UART transfer rather than RTL compute (`78.55 µs`).
