import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from sklearn.datasets import fetch_openml

mnist = fetch_openml('mnist_784', version=1, parser='auto', as_frame=False)
X = mnist.data.astype(np.int32)
y = mnist.target.astype(int)

with open("trained_weights.txt") as f:
    w = [int(l, 2) for l in f.read().split()]
w = np.array([v - 256 if v > 127 else v for v in w], dtype=np.int32)
assert len(w) == 7840, "weights file should have 7840 lines"
w = w.reshape(10, 784)

X_test, y_test = X[60000:], y[60000:]
pred = np.argmax(X_test @ w.T, axis=1)

cm = np.zeros((10, 10), dtype=int)
for t, p in zip(y_test, pred):
    cm[t, p] += 1

print("Accuracy:", (pred == y_test).mean() * 100, "%")

fig, ax = plt.subplots(figsize=(7, 6))
ax.imshow(cm, cmap="Blues")
ax.set_xlabel("Predicted digit")
ax.set_ylabel("True digit")
ax.set_title("Confusion matrix: deployed INT8 weights, MNIST test split")
ax.set_xticks(range(10))
ax.set_yticks(range(10))
for i in range(10):
    for j in range(10):
        ax.text(j, i, cm[i, j], ha="center", va="center",
                color="white" if cm[i, j] > cm.max() / 2 else "black", fontsize=8)
fig.tight_layout()
fig.savefig("confusion_matrix.png", dpi=200)
print("Saved confusion_matrix.png")