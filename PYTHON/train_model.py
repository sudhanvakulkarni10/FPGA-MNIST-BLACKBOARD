import numpy as np
from sklearn.datasets import fetch_openml
from sklearn.linear_model import LogisticRegression

print("Downloading MNIST data...")
mnist = fetch_openml('mnist_784', version=1, parser='auto')
X, y = mnist.data.to_numpy(), mnist.target.to_numpy().astype(int)

# Normalize pixels
X = X / 255.0

# Train with fit_intercept=False so Python math perfectly matches FPGA math
print("Training classifier (give it a moment)...")
clf = LogisticRegression(max_iter=300, solver='lbfgs', n_jobs=-1, fit_intercept=False)
clf.fit(X, y)

# SANITY CHECK: Test it against your actual drawing file exactly as you originally wrote it
try:
    with open("sim_test_digit.txt", "r") as f:
        lines = f.readlines()
        # Convert binary text lines back to normalized float pixels without color inversion!
        test_pixel = np.array([int(line.strip(), 2) for line in lines], dtype=float) / 255.0
        test_pixel = test_pixel.reshape(1, -1)
        py_pred = clf.predict(test_pixel)
        print(f"\n >>> PYTHON PREDICTION FOR YOUR DRAWING: {py_pred[0]} <<<\n")
except Exception as e:
    print(f"Skipping local check (file check note: {e})")

# Quantize weights into hardware-friendly 8-bit integers (-128 to 127)
print("Quantizing weights into 8-bit signed integers...")
weights = clf.coef_  # Shape (10, 784)
max_weight = np.max(np.abs(weights))
scale_factor = 127.0 / max_weight
quantized_weights = np.round(weights * scale_factor).astype(np.int8)

# Export fresh weights
with open("trained_weights.txt", "w") as f:
    for digit_class in range(10):
        for pixel_weight in quantized_weights[digit_class]:
            binary_val = format(int(pixel_weight) & 0xFF, '08b')
            f.write(f"{binary_val}\n")
            
print("Successfully generated and saved properly trained weights!")