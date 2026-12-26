import pandas as pd
import matplotlib.pyplot as plt

# Load cleaned dataset
df = pd.read_csv(
    "dataset/powersense_cleaned.csv",
    parse_dates=["timestamp"]
)

# Set timestamp as index
df = df.set_index("timestamp")

# Calculate daily energy consumption
daily_energy = df["energy_kwh"].resample("D").sum()

# Display basic information
print("===== VISUALIZATION DATA =====")
print("Number of days:", len(daily_energy))
print("\nFirst 10 daily values:")
print(daily_energy.head(10))

# Plot daily energy consumption
plt.figure(figsize=(14, 6))

plt.plot(
    daily_energy.index,
    daily_energy.values,
 label="Daily Energy Consumption"
)

plt.title("Daily Energy Consumption")
plt.xlabel("Date")
plt.ylabel("Energy Consumption (kWh)")
plt.legend()
plt.grid(True)
plt.tight_layout()

# Display graph
plt.savefig(
    "daily_energy_consumption.png",
    dpi=300,
    bbox_inches="tight"
)

plt.show()