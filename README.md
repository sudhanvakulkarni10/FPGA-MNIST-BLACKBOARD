# FPGA MNIST Digit Classifier on Real Digital BlackBoard

A single-layer INT8 classifier for handwritten digits, running on the
programmable logic of a Zynq-7007S (Real Digital BlackBoard).

## How it works
PC GUI (draw digit) -> UART (115200 baud) -> ARM processor -> AXI GPIO
-> Verilog UART receiver -> classifier (10 dot products + argmax)
-> 7-segment display. The ARM also reads the digit back through GPIO2.

## Setup
- Board: Real Digital BlackBoard (Zynq-7007S)
- Tools: Vivado / Vitis 2026.1
- Fabric clock (FCLK_CLK0): 100 MHz
- stdin/stdout: ps7_uart_1, 115200 baud
- The Vitis program runs from on-chip memory (OCM)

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
   (part xc7z007sclg400-1), build the block design shown in `images/block_design.png`,
   and generate the bitstream.
2. Export hardware, create a Vitis platform and app, and run `software/helloworld.c`.
3. Run `pc/live_gui.py`. Change `SERIAL_PORT` to your own COM port.

## Results
- Software accuracy of the deployed INT8 weights: **94.07%** on the 10,000-image
  MNIST test split. The model was trained on all 70,000 images, so this is
  not a held-out result.
- Implementation: WNS 1.021 ns, 0 failing endpoints, LUT 28%, FF 26%, 1.31 W total on-chip power.
- The design was functionally verified on the board by drawing digits in the GUI and checking
  the 7-segment output. No hardware accuracy or latency figures are claimed.

## Notes
- `train_and_convert.py` is the original script that produced the weights.
  It optionally reads `sim_test_digit.txt`, which the GUI creates.
