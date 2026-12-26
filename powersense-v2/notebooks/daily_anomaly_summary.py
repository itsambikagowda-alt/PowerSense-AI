import pandas as pd

# Load cleaned dataset
df = pd.read_csv(
    "dataset/powersense_cleaned.csv",
    parse_dates=["timestamp"]
)

# Load detected anomalies
anomalies = pd.read_csv(
    "dataset/detected_anomalies.csv",
    parse_dates=["timestamp"]
)

# Create date column
df["date"] = df["timestamp"].dt.date
anomalies["date"] = anomalies["timestamp"].dt.date

# Count total readings for each day
daily_total = (
    df.groupby("date")
    .size()
    .reset_index(name="total_readings")
)

# Count anomalies for each day
daily_anomaly = (
    anomalies.groupby("date")
    .size()
    .reset_index(name="anomaly_count")
)

# Combine total readings and anomaly counts
daily_summary = daily_total.merge(
    daily_anomaly,
    on="date",
    how="left"
)

# Days with no anomalies should have 0
daily_summary["anomaly_count"] = (
    daily_summary["anomaly_count"]
    .fillna(0)
    .astype(int)
)

# Calculate anomaly percentage
daily_summary["anomaly_rate"] = (
    daily_summary["anomaly_count"]
    / daily_summary["total_readings"]
) * 100

# Define alert level
def get_alert_level(rate):

    if rate <= 1:
        return "Normal"

    elif rate <= 2:
        return "Attention"

    else:
        return "Alert"


daily_summary["alert_level"] = (
    daily_summary["anomaly_rate"]
    .apply(get_alert_level)
)

# Sort by date
daily_summary = daily_summary.sort_values("date")

# Display results
print("===== DAILY ANOMALY SUMMARY =====")
print(
    daily_summary.head(20).to_string(index=False)
)

# Alert summary
print("\n===== ALERT SUMMARY =====")

print(
    daily_summary["alert_level"]
    .value_counts()
)

# Display days requiring attention
alert_days = daily_summary[
    daily_summary["alert_level"] != "Normal"
]

print("\n===== DAYS WITH ALERTS =====")

print(
    alert_days.head(20).to_string(index=False)
)

# Save daily summary
output_path = "dataset/daily_anomaly_summary.csv"

daily_summary.to_csv(
    output_path,
    index=False
)

print("\nDaily summary saved to:")
print(output_path)