
import matplotlib.pyplot as plt
import numpy as np

# Actual model evaluation results
models = ["Linear Regression", "Random Forest"]

mae = [4.7633, 4.3930]
rmse = [6.5357, 6.1249]
r2 = [0.3861, 0.4608]

# Graph 1: MAE and RMSE comparison
x = np.arange(len(models))
width = 0.35

plt.figure(figsize=(9, 6))

plt.bar(x - width/2, mae, width, label="MAE")
plt.bar(x + width/2, rmse, width, label="RMSE")

plt.title("Forecasting Model Error Comparison")
plt.xlabel("Machine Learning Models")
plt.ylabel("Error Value")
plt.xticks(x, models)
plt.legend()
plt.grid(axis="y", alpha=0.3)
plt.tight_layout()

plt.savefig(
    "forecasting_error_comparison.png",
    dpi=300,
    bbox_inches="tight"
)

plt.show()

# Graph 2: R2 score comparison
plt.figure(figsize=(9, 6))

plt.bar(models, r2)

plt.title("Forecasting Model R² Score Comparison")
plt.xlabel("Machine Learning Models")
plt.ylabel("R² Score")
plt.ylim(0, 1)
plt.grid(axis="y", alpha=0.3)
plt.tight_layout()

plt.savefig(
    "forecasting_r2_comparison.png",
    dpi=300,
    bbox_inches="tight"
)

plt.show()
