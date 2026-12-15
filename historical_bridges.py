#This code fetches and reads information regarding bridges on NJ then filters to Mercer County

import requests
import pandas as pd
from pathlib import Path



file_path = "/Users/jenniferokwara/Desktop/CEE420_project/njdot-bridges.csv"

df = pd.read_csv(file_path)

# Step 2: Inspect the data
print(df.columns.tolist())
print(df.head())
print(df.shape)

# Step 3: Filter for Mercer County
# First check the exact county column name from Step 2
df_mercer = df[df["County Name"] == "Mercer"].copy()

# Step 4: Save the filtered dataset
output_path = Path("/Users/jenniferokwara/Desktop/CEE420_project/data/raw")
output_path.mkdir(parents=True, exist_ok=True)

df_mercer.to_csv(output_path / "mercer_bridges.csv", index=False)

print(f"Saved {len(df_mercer)} Mercer bridges records!")
