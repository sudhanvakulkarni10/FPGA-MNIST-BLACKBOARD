
import tkinter as tk
from tkinter import messagebox
from PIL import Image, ImageDraw
import numpy as np
import serial
import time


SERIAL_PORT = "COM6"
BAUD_RATE = 115200
IMAGE_SIZE = 784


class MNIST_GUI:

    def __init__(self, root):

        self.root = root
        self.root.title("MNIST Hardware Sender")

        self.canvas_size = 280

        self.canvas = tk.Canvas(
            root,
            width=280,
            height=280,
            bg="black"
        )

        self.canvas.pack(pady=10)

        self.canvas.bind("<B1-Motion>", self.paint)

        self.image = Image.new(
            "L",
            (280, 280),
            color=0
        )

        self.draw = ImageDraw.Draw(self.image)

        button_frame = tk.Frame(root)
        button_frame.pack()

        tk.Button(
            button_frame,
            text="Clear",
            command=self.clear_canvas
        ).pack(side=tk.LEFT, padx=5)

        tk.Button(
            button_frame,
            text="Send to Hardware",
            command=self.send_data
        ).pack(side=tk.LEFT, padx=5)

        self.serial_port = None

        try:

            self.serial_port = serial.Serial(
                SERIAL_PORT,
                baudrate=BAUD_RATE,
                timeout=0.2,
                write_timeout=5
            )

            print("Connected to", SERIAL_PORT)

            # Allow board to finish startup
            time.sleep(2)

            # Display pending startup messages
            self.read_pending_messages()

        except serial.SerialException as error:

            print("UART CONNECTION ERROR:", error)

        self.root.protocol(
            "WM_DELETE_WINDOW",
            self.on_close
        )

    def on_close(self):

        if self.serial_port and self.serial_port.is_open:
            self.serial_port.close()

        self.root.destroy()

    def paint(self, event):

        radius = 10

        x1 = event.x - radius
        y1 = event.y - radius
        x2 = event.x + radius
        y2 = event.y + radius

        self.canvas.create_oval(
            x1, y1, x2, y2,
            fill="white",
            outline="white"
        )

        self.draw.ellipse(
            [x1, y1, x2, y2],
            fill=255
        )

    def clear_canvas(self):

        self.canvas.delete("all")

        self.draw.rectangle(
            (0, 0, 280, 280),
            fill=0
        )

    def read_pending_messages(self):

        if not self.serial_port:
            return

        while self.serial_port.in_waiting:

            line = self.serial_port.readline().decode(
                errors="ignore"
            ).strip()

            if line:
                print("BOARD:", line)

    def preprocess_mnist(self):

        img = np.array(self.image)

        coords = np.argwhere(img > 20)

        if coords.size == 0:

            print("No digit drawn!")
            return None

        y_min, x_min = coords.min(axis=0)
        y_max, x_max = coords.max(axis=0)

        padding = 0

        x_min = max(0, x_min - padding)
        y_min = max(0, y_min - padding)

        x_max = min(279, x_max + padding)
        y_max = min(279, y_max + padding)

        cropped = self.image.crop(
            (x_min, y_min, x_max + 1, y_max + 1)
        )

        width, height = cropped.size

        scale = 20.0 / max(width, height)

        new_width = max(1, int(width * scale))
        new_height = max(1, int(height * scale))

        resized = cropped.resize(
            (new_width, new_height),
            Image.Resampling.LANCZOS
        )

        final_img = Image.new(
            "L",
            (28, 28),
            color=0
        )

        small = np.array(resized, dtype=float)
        ys, xs = np.indices(small.shape)
        x_offset = round(13.5 - (xs * small).sum() / small.sum())
        y_offset = round(13.5 - (ys * small).sum() / small.sum())
        x_offset = min(max(x_offset, 0), 28 - new_width)
        y_offset = min(max(y_offset, 0), 28 - new_height)

        final_img.paste(
            resized,
            (x_offset, y_offset)
        )

        return final_img

    def send_data(self):

        if not self.serial_port or not self.serial_port.is_open:

            print("UART NOT CONNECTED")
            return

        processed_image = self.preprocess_mnist()

        if processed_image is None:
            return

        pixel_array = np.array(
            processed_image,
            dtype=np.uint8
        ).flatten()

        if len(pixel_array) != IMAGE_SIZE:

            print("ERROR: Incorrect image size")
            return

        payload = pixel_array.tobytes()

        print("\n============================")
        print("MNIST HARDWARE TRANSMISSION")
        print("============================")

        print("Payload size:", len(payload))

        # Save image data for simulation
        with open("sim_test_digit.txt", "w") as file:

            for pixel in pixel_array:
                file.write(format(int(pixel), "08b") + "\n")

        # ASCII preview
        for row in range(28):

            line = ""

            for col in range(28):

                pixel = pixel_array[row * 28 + col]

                if pixel > 128:
                    line += "##"
                elif pixel > 40:
                    line += ".."
                else:
                    line += "  "

            print(line)

        # Clear previous UART messages
        self.serial_port.reset_input_buffer()

        print("\nSending image to board...")

        try:

            written = self.serial_port.write(payload)

            self.serial_port.flush()

            print("Bytes transmitted:", written)

            if written != IMAGE_SIZE:

                print("ERROR: Incomplete transmission")
                return

        except serial.SerialException as error:

            print("TRANSMISSION ERROR:", error)
            return

        # Wait for board response
        deadline = time.monotonic() + 15

        messages = []
        received_ok = False

        print("\nWaiting for board response...")

        while time.monotonic() < deadline:

            try:

                raw = self.serial_port.readline()

            except serial.SerialException as error:

                print("READ ERROR:", error)
                break

            if not raw:
                continue

            response = raw.decode(
                errors="ignore"
            ).strip()

            if not response:
                continue

            print("BOARD:", response)

            messages.append(response)
            if response.startswith("DIGIT"):
                self.root.title("FPGA says: " + response.split()[1])
            if response == "OK":

                received_ok = True
                break

        print("\n============================")

        if received_ok:

            print("SUCCESS: UART COMMUNICATION WORKING")

        else:

            print("NO OK RESPONSE RECEIVED")
            print("Messages received:", messages)

        print("============================")

        preview = processed_image.resize(
            (280, 280),
            Image.Resampling.NEAREST
        )

        preview.show()


if __name__ == "__main__":

    root = tk.Tk()

    app = MNIST_GUI(root)

    root.mainloop()
