`timescale 1ns / 1ps

module mnist_top (
    input clk,
    input rst,
    input rx,
    output reg [3:0] predicted_digit,
    output [6:0] seg,     // seg[0]=a ... seg[6]=g
    output [3:0] an       // digit enables
);

    // Synchronize asynchronous UART RX to system clock
    reg rx_ff1 = 1'b1;
    reg rx_ff2 = 1'b1;
    always @(posedge clk or posedge rst) begin
        if (rst) begin
            rx_ff1 <= 1'b1;
            rx_ff2 <= 1'b1;
        end else begin
            rx_ff1 <= rx;
            rx_ff2 <= rx_ff1;
        end
    end

    // UART signals
    wire [7:0] rx_data;
    wire rx_ready;

    uart_rx #(
        .CLK_FREQ(100000000),
        .BAUD_RATE(115200)
    ) receiver (
        .clk(clk),
        .rst(rst),
        .rx(rx_ff2),
        .rx_data(rx_data),
        .rx_ready(rx_ready)
    );

    // Pixel memory & Weights ROM
    reg [7:0] pixel_memory [0:783];
    (* rom_style = "block" *) reg [7:0] weight_rom [0:7839];

    reg [9:0] pixel_write_addr = 10'd0;

    // FSM States
    localparam RECEIVING = 2'b00;
    localparam COMPUTING = 2'b01;
    localparam EVALUATE  = 2'b10;
    localparam DONE      = 2'b11;

    reg [1:0] state = RECEIVING;

    // Address / loop counters
    reg [3:0]  current_class = 4'd0;
    reg [9:0]  pixel_counter = 10'd0;
    reg [12:0] weight_addr   = 13'd0;

    // Pipeline stage 1: registered memory operands
    reg [7:0]        pixel_q      = 8'd0;
    reg signed [7:0] weight_q     = 8'sd0;
    reg [3:0]        class_p1     = 4'd0;
    reg              valid_p1     = 1'b0;
    reg              last_in_cls1 = 1'b0;

    // Pipeline stage 2: registered product
    reg signed [16:0] prod_q       = 17'sd0;
    reg [3:0]         class_p2     = 4'd0;
    reg               valid_p2     = 1'b0;
    reg               last_in_cls2 = 1'b0;

    // Pipeline stage 3: registered accumulator & per-class score capture
    reg signed [25:0] class_score  = 26'sd0;
    reg signed [25:0] scores [0:9];
    reg               scores_ready = 1'b0;

    // EVALUATE state registers
    reg [3:0]         eval_idx   = 4'd0;
    reg signed [25:0] max_score  = -26'sd33554432;
    reg [3:0]         best_class = 4'd0;

    // Goes high after the first result, so the display stays blank until then
    reg have_result = 1'b0;

    wire signed [25:0] prod_ext = {{9{prod_q[16]}}, prod_q};
    wire signed [25:0] next_score = class_score + prod_ext;

    integer i;

    initial begin
        $readmemb("trained_weights.txt", weight_rom);
    end

    always @(posedge clk or posedge rst) begin
        if (rst) begin
            state            <= RECEIVING;
            pixel_write_addr <= 10'd0;
            current_class    <= 4'd0;
            pixel_counter    <= 10'd0;
            weight_addr      <= 13'd0;

            pixel_q          <= 8'd0;
            weight_q         <= 8'sd0;
            class_p1         <= 4'd0;
            valid_p1         <= 1'b0;
            last_in_cls1     <= 1'b0;

            prod_q           <= 17'sd0;
            class_p2         <= 4'd0;
            valid_p2         <= 1'b0;
            last_in_cls2     <= 1'b0;

            class_score      <= 26'sd0;
            scores_ready     <= 1'b0;
            eval_idx         <= 4'd0;
            max_score        <= -26'sd33554432;
            best_class       <= 4'd0;
            predicted_digit  <= 4'd0;
            have_result      <= 1'b0;

            for (i = 0; i < 10; i = i + 1) begin
                scores[i] <= 26'sd0;
            end
        end else begin
            // Default single-cycle pipeline advances
            valid_p1     <= 1'b0;
            last_in_cls1 <= 1'b0;

            if (valid_p1) begin
                prod_q       <= $signed({1'b0, pixel_q}) * weight_q;
                class_p2     <= class_p1;
                valid_p2     <= 1'b1;
                last_in_cls2 <= last_in_cls1;
            end else begin
                valid_p2     <= 1'b0;
                last_in_cls2 <= 1'b0;
            end

            if (valid_p2) begin
                if (last_in_cls2) begin
                    scores[class_p2] <= next_score;
                    class_score      <= 26'sd0;
                    if (class_p2 == 4'd9) begin
                        scores_ready <= 1'b1;
                    end
                end else begin
                    class_score <= next_score;
                end
            end

            case (state)
                RECEIVING: begin
                    scores_ready <= 1'b0;
                    if (rx_ready) begin
                        pixel_memory[pixel_write_addr] <= rx_data;
                        if (pixel_write_addr < 10'd783) begin
                            pixel_write_addr <= pixel_write_addr + 10'd1;
                        end else begin
                            pixel_write_addr <= 10'd0;
                            current_class    <= 4'd0;
                            pixel_counter    <= 10'd0;
                            weight_addr      <= 13'd0;
                            class_score      <= 26'sd0;
                            state            <= COMPUTING;
                        end
                    end
                end

                COMPUTING: begin
                    // Issue address & read operands for current (current_class, pixel_counter)
                    if (weight_addr <= 13'd7839) begin
                        pixel_q      <= pixel_memory[pixel_counter];
                        weight_q     <= weight_rom[weight_addr];
                        class_p1     <= current_class;
                        valid_p1     <= 1'b1;
                        last_in_cls1 <= (pixel_counter == 10'd783);

                        weight_addr <= weight_addr + 13'd1;
                        if (pixel_counter < 10'd783) begin
                            pixel_counter <= pixel_counter + 10'd1;
                        end else begin
                            pixel_counter <= 10'd0;
                            if (current_class < 4'd9) begin
                                current_class <= current_class + 4'd1;
                            end else begin
                                current_class <= 4'd0;
                            end
                        end
                    end else if (!valid_p1 && !valid_p2 && scores_ready) begin
                        eval_idx   <= 4'd0;
                        max_score  <= -26'sd33554432;
                        best_class <= 4'd0;
                        state      <= EVALUATE;
                    end
                end

                EVALUATE: begin
                    if (eval_idx <= 4'd9) begin
                        if (scores[eval_idx] > max_score) begin
                            max_score  <= scores[eval_idx];
                            best_class <= eval_idx;
                        end
                        eval_idx <= eval_idx + 4'd1;
                    end else begin
                        predicted_digit <= best_class;
                        have_result     <= 1'b1;
                        state           <= DONE;
                    end
                end

                DONE: begin
                    // Go back and wait for the next image.
                    // predicted_digit keeps its value, so the display holds it.
                    state <= RECEIVING;
                end

                default: state <= RECEIVING;
            endcase
        end
    end

    // ---------------- 7-segment display ----------------
    // If the display is blank or shows wrong shapes, flip these two first.
    localparam SEG_ACTIVE_LOW = 1;
    localparam AN_ACTIVE_LOW  = 1;

    reg [6:0] seg_on;   // 1 = segment lit, order {g,f,e,d,c,b,a}
    always @(*) begin
        if (!have_result) seg_on = 7'b0000000;   // blank until first result
        else case (predicted_digit)
            4'd0: seg_on = 7'b0111111;
            4'd1: seg_on = 7'b0000110;
            4'd2: seg_on = 7'b1011011;
            4'd3: seg_on = 7'b1001111;
            4'd4: seg_on = 7'b1100110;
            4'd5: seg_on = 7'b1101101;
            4'd6: seg_on = 7'b1111101;
            4'd7: seg_on = 7'b0000111;
            4'd8: seg_on = 7'b1111111;
            4'd9: seg_on = 7'b1101111;
            default: seg_on = 7'b0000000;
        endcase
    end

    assign seg = SEG_ACTIVE_LOW ? ~seg_on : seg_on;
    assign an  = AN_ACTIVE_LOW  ? 4'b1110 : 4'b0001;   // only the rightmost digit on

endmodule