import pandas as pd
import matplotlib.pyplot as plt

# Load detected anomalies
anomalies = pd.read_csv(
    "dataset/detected_anomalies.csv",
    parse_dates=["timestamp"]
)

# Load original cleaned data
df = pd.read_csv(
    "dataset/powersense_cleaned.csv",
    parse_dates=["timestamp"]
)

# Plot a manageable time period
start_date = anomalies["timestamp"].min()
end_date = start_date + pd.Timedelta(days=7)

period = df[
    (df["timestamp"] >= start_date) &
    (df["timestamp"] <= end_date)
].copy()

# Find anomalies within this period
period_anomalies = anomalies[
    (anomalies["timestamp"] >= start_date) &
    (anomalies["timestamp"] <= end_date)
]

# Create plot
plt.figure(figsize=(14, 6))

# Normal/overall energy consumption
plt.plot(
    period["timestamp"],
    period["energy_kwh"],
    label="Energy Consumption"
)


# Anomaly points highlighted in red
plt.scatter(
    period_anomalies["timestamp"],
    period_anomalies["energy_kwh"],
    color="red",
    label="Detected Anomaly",
    marker="o",
    s=35,
    zorder=3
)

plt.title("Energy Consumption with Detected Anomalies")
plt.xlabel("Date and Time")
plt.ylabel("Energy Consumption (kWh)")
plt.legend()
plt.grid(True)
plt.tight_layout()
plt.savefig("energy_anomaly_detection.png", dpi=300, bbox_inches="tight")

plt.show()