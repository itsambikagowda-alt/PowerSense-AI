import pandas as pd
import matplotlib.pyplot as plt

# Load daily anomaly summary
df = pd.read_csv(
    "dataset/daily_anomaly_summary.csv",
    parse_dates=["date"]
)
print("===== DAILY ANOMALY RATE CHECK =====")
print(df["anomaly_rate"].describe())
print(df["anomaly_rate"].head(10))

# Plot anomaly rate
plt.figure(figsize=(14, 6))

plt.plot(
    df["date"],
    df["anomaly_rate"],
    label="Daily Anomaly Rate"
)

# Alert thresholds
plt.axhline(
    y=1,
    linestyle="--",
    label="Attention Threshold (1%)"
)

plt.axhline(
    y=2,
    linestyle="--",
    label="Alert Threshold (2%)"
)

plt.title("Daily Anomaly Rate")
plt.xlabel("Date")
plt.ylabel("Anomaly Rate (%)")
plt.legend()
plt.grid(True)
plt.tight_layout()
plt.savefig(
    "daily_anomaly_rate.png",
    dpi=300,
    bbox_inches="tight"
)

plt.show()