# base structure used to visual bridges of inspection alongside their infomration
#also matches and maps traffic stations alongside bridges, allowing us to view congestion levels
import numpy as np
import pandas as pd
import folium
from folium.plugins import MarkerCluster, Fullscreen, MiniMap

bridges = pd.read_csv("data/raw/mercer_bridges.csv")
traffic = pd.read_csv("data/raw/mercer_traffic.csv")

bridge_columns = [
    "Bridge ID",
    "Pontis Standard Route ID",
    "Pontis Begin Milepost Number",
    "Pontis End Milepost Number",
    "Average Daily Traffic Quantity",
    "Average Daily Traffic Year Number",
    "Condition Category",
    "Deck Condition",
    "Substructure Condition",
    "Superstructure Condition",
    "Structurally Deficient Flag",
    "Functionally Obsolete Flag",
    "Structure Built Year Number",
    "Latitude",
    "Longitude"
]

bridges = bridges[bridge_columns].copy()

bridges = bridges.dropna(
    subset=["Latitude", "Longitude"]
)

print(bridges.head())
print(bridges.shape)

traffic_columns = [
    "Station Number",
    "Standard Route Identifier",
    "Mile Marker",
    "Municipality",
    "Annual Average Daily Traffic",
    "Year",
    "Latitude",
    "Longitude"
]

traffic = traffic[traffic_columns].copy()

traffic = traffic.dropna(
    subset=["Latitude", "Longitude"]
)

print(traffic.head())
print(traffic.shape)


# Princeton-area study boundaries

LAT_MIN, LAT_MAX = 40.28, 40.42
LON_MIN, LON_MAX = -74.76, -74.56
CENTER = [(LAT_MIN + LAT_MAX) / 2, (LON_MIN + LON_MAX) / 2]

# Adjust keys to match the actual values in your "Condition Category" column
condition_colors = {
    "GOOD": "#2e7d32",
    "FAIR": "#f9a825",
    "POOR": "#c62828"
}

def bridge_radius(adt):
    if pd.isna(adt):
        return 4
    return max(4, min(18, np.sqrt(max(0, adt)) / 20))

# ---- Helpers ----
def filter_princeton(df):
    return df[
        df["Latitude"].between(LAT_MIN, LAT_MAX)
        & df["Longitude"].between(LON_MIN, LON_MAX)
    ].copy()



def fmt_num(x):
    return f"{x:,.0f}" if pd.notna(x) else "n/a"

def fmt_year(y):
    return str(int(y)) if pd.notna(y) else "n/a"

def popup_html(title, fields):
    """Consistent, styled popup card."""
    rows = "".join(
        f"<tr><td style='color:#666;padding-right:10px'>{k}</td>"
        f"<td><b>{v}</b></td></tr>"
        for k, v in fields.items()
    )
    return folium.Popup(
        f"""
        <div style="font-family:Helvetica,Arial,sans-serif;font-size:12px">
            <div style="font-size:13px;font-weight:600;margin-bottom:4px">{title}</div>
            <table>{rows}</table>
        </div>
        """,
        max_width=260,
    )

# ---- Filter and clean data ----
princeton_bridges = filter_princeton(bridges)
princeton_traffic = filter_princeton(traffic)

princeton_traffic["Year"] = pd.to_datetime(
    princeton_traffic["Year"],
    format="%m/%d/%Y",
    errors="coerce"
).dt.year


princeton_traffic["Annual Average Daily Traffic"] = pd.to_numeric(
    princeton_traffic["Annual Average Daily Traffic"]
    .astype(str)
    .str.replace(",", "", regex=False),
    errors="coerce"
)

princeton_bridges["Average Daily Traffic Quantity"] = pd.to_numeric(
    princeton_bridges["Average Daily Traffic Quantity"]
    .astype(str)
    .str.replace(",", "", regex=False),
    errors="coerce"
)

print(f"Princeton bridges: {len(princeton_bridges)}")
print(f"Princeton traffic records: {len(princeton_traffic)}")
print(princeton_traffic["Municipality"].value_counts())

# ---- Map ----
m = folium.Map(
    location=CENTER,
    zoom_start=12,
    tiles=None,
    control_scale=True,
)

# Key-free light gray basemap (replaces CartoDB, which now needs an API key)
folium.TileLayer(
    tiles="https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Base/MapServer/tile/{z}/{y}/{x}",
    attr="Tiles &copy; Esri",
    name="Light gray basemap",
    control=False,
).add_to(m)

m.fit_bounds([[LAT_MIN, LON_MIN], [LAT_MAX, LON_MAX]])

bridge_layer = folium.FeatureGroup(name="Bridges (colored by condition)")
traffic_layer = folium.FeatureGroup(name="Traffic stations", show=False)
traffic_cluster = MarkerCluster().add_to(traffic_layer)

# ---- Bridges: color by condition, size by traffic volume ----
for _, row in princeton_bridges.iterrows():
    condition = row["Condition Category"]
    adt = row["Average Daily Traffic Quantity"]

    folium.CircleMarker(
        location=[row["Latitude"], row["Longitude"]],
        radius=bridge_radius(adt),
        color="white",
        weight=1,
        fill=True,
        fill_color=condition_colors.get(str(condition).strip().upper(), "#757575"),
        fill_opacity=0.7,
        tooltip=f"Bridge {row['Bridge ID']} ({condition})",
        popup=popup_html(
            f"Bridge {row['Bridge ID']}",
            {
                "Condition": condition,
                "Daily traffic": fmt_num(adt),
            },
        ),
    ).add_to(bridge_layer)

# ---- Traffic stations: clustered ----
for _, row in princeton_traffic.iterrows():
    folium.CircleMarker(
        location=[row["Latitude"], row["Longitude"]],
        radius=4,
        color="#ef6c00",
        weight=1,
        fill=True,
        fill_opacity=0.7,
        tooltip=f"Station {row['Station Number']}",
        popup=popup_html(
            f"Station {row['Station Number']}",
            {
                "Municipality": row["Municipality"],
                "AADT": fmt_num(row["Annual Average Daily Traffic"]),
                "Year": fmt_year(row["Year"]),
            },
        ),
    ).add_to(traffic_cluster)

bridge_layer.add_to(m)
traffic_layer.add_to(m)

# ---- Legend ----
legend_html = """
<div style="position:fixed;bottom:30px;left:30px;z-index:9999;background:white;
            padding:10px 14px;border-radius:6px;box-shadow:0 1px 5px rgba(0,0,0,.3);
            font-family:Helvetica,Arial,sans-serif;font-size:12px">
  <b>Bridge condition</b><br>
  <span style="color:#2e7d32">●</span> Good<br>
  <span style="color:#f9a825">●</span> Fair<br>
  <span style="color:#c62828">●</span> Poor<br>
  <span style="color:#ef6c00">●</span> Traffic station
  <div style="color:#888;margin-top:4px">Bridge size = daily traffic</div>
</div>
"""
m.get_root().html.add_child(folium.Element(legend_html))

Fullscreen().add_to(m)
MiniMap(toggle_display=True, position="bottomright").add_to(m)
folium.LayerControl(collapsed=False).add_to(m)

#m.save("princeton_traffic_map.html")
#print("Saved princeton_traffic_map.html")


print("BRIDGE ROUTE IDENTIFIERS")
print(
    princeton_bridges["Pontis Standard Route ID"]
    .head(15).tolist()
)

print("\nTRAFFIC ROUTE IDENTIFIERS")
print(
    princeton_traffic["Standard Route Identifier"]
    .head(15).tolist()
)

print("\nBRIDGE CONDITION CATEGORIES")
print(
    princeton_bridges["Condition Category"]
    .value_counts(dropna=False)
)

print("\nTRAFFIC YEARS")
print(princeton_traffic["Year"].value_counts())

print("\nBRIDGE TRAFFIC YEARS")
print(
    princeton_bridges["Average Daily Traffic Year Number"]
    .value_counts()
)

latest_traffic = (
    princeton_traffic
    .dropna(subset=["Year"])
    .sort_values("Year", ascending=False)
    .drop_duplicates(subset=["Station Number"])
    .copy()
)

print("Unique traffic stations:", len(latest_traffic))


print(princeton_traffic["Year"].value_counts())


def euclidean_distance(lat1, lon1, lat2, lon2):

    mean_lat = np.radians((lat1 + lat2) / 2)

#converting to cordinates into kilometers
    dy = (lat2 - lat1) * 111.195
    dx = (lon2 - lon1) * 111.195 * np.cos(mean_lat)

    return np.sqrt(dx**2 + dy**2)

matches = []

MAX_DISTANCE_KM = 1.0

for _, bridge in princeton_bridges.iterrows():

    route_id = bridge["Pontis Standard Route ID"]

    # Find stations on the same road
    candidates = latest_traffic[
        latest_traffic["Standard Route Identifier"]
        == route_id
    ].copy()

    if candidates.empty:
        continue

    # Calculate distance to each candidate
    candidates["Distance_km"] = euclidean_distance(
        bridge["Latitude"],
        bridge["Longitude"],
        candidates["Latitude"],
        candidates["Longitude"]
    )

    candidates = candidates.dropna(subset=["Distance_km"])

    if candidates.empty:
        continue

    # Select the closest traffic station
    closest = candidates.loc[
        candidates["Distance_km"].idxmin()
    ]

    # Reject stations that are too far away
    if closest["Distance_km"] > MAX_DISTANCE_KM:
        continue

    matches.append({
        "Bridge ID": bridge["Bridge ID"],
        "Route ID": route_id,
        "Condition": bridge["Condition Category"],
        "Bridge ADT": bridge["Average Daily Traffic Quantity"],
        "Bridge ADT Year": bridge["Average Daily Traffic Year Number"],
        "Station Number": closest["Station Number"],
        "Station AADT": closest["Annual Average Daily Traffic"],
        "Station Year": closest["Year"],
        "Distance_km": closest["Distance_km"],
        "Latitude": bridge["Latitude"],
        "Longitude": bridge["Longitude"]
    })

matched_df = pd.DataFrame(matches)

print("Matched bridges:", len(matched_df))
print("Total bridges:", len(princeton_bridges))
print(matched_df.head())

matched_df.to_csv(
    "matched_bridges_traffic.csv",
    index=False
)

poor_bridges = princeton_bridges[
    princeton_bridges["Condition Category"] == "POOR"
].copy()

poor_bridges = poor_bridges.sort_values(
    "Average Daily Traffic Quantity",
    ascending=False
)

print(poor_bridges[[
    "Bridge ID",
    "Pontis Standard Route ID",
    "Average Daily Traffic Quantity",
    "Average Daily Traffic Year Number",
    "Structure Built Year Number",
    "Latitude",
    "Longitude"
]].to_string(index=False))


import matplotlib.pyplot as plt

plt.figure(figsize=(10, 5))

plt.barh(
    poor_bridges["Bridge ID"].astype(str),
    poor_bridges["Average Daily Traffic Quantity"]
)

plt.gca().invert_yaxis()
plt.xlabel("Average Daily Traffic")
plt.ylabel("Bridge ID")
plt.title("Traffic Volume on Poor-Condition Bridges")
plt.tight_layout()
plt.show()

from fetch_live_traffic import fetch_live_traffic

live_results = []

for _, bridge in princeton_bridges.head(5).iterrows():

    try:
        result = fetch_live_traffic(
            bridge["Latitude"],
            bridge["Longitude"]
        )

        result["Bridge ID"] = bridge["Bridge ID"]

        live_results.append(result)

    except Exception as e:
        print(
            f"Request failed for bridge {bridge['Bridge ID']}: "
            f"{type(e).__name__}"
        )

live_traffic = pd.DataFrame(live_results)

print(live_traffic.head())

live_traffic.to_csv(
    "princeton_live_traffic.csv",
    index=False
)


import numpy as np

live_traffic["Congestion Score"] = (
    1 - live_traffic["Current Speed"]
    / live_traffic["Free Flow Speed"].replace(0, np.nan)
).clip(lower=0, upper=1) * 100

live_traffic["Delay Minutes"] = (
    live_traffic["Current Travel Time"]
    - live_traffic["Free Flow Travel Time"]
).clip(lower=0) / 60

def congestion_level(score):
    if pd.isna(score):
        return "Unknown"

    if score >= 50:
        return "Heavy"

    elif score >= 25:
        return "Moderate"

    else:
        return "Light"


live_traffic["Congestion Level"] = (
live_traffic["Congestion Score"]
.apply(congestion_level)
)

combined_df = princeton_bridges.merge(
    live_traffic,
    on="Bridge ID",
    how="left",
    suffixes=("", "_live"),
    validate="one_to_one"
)

print(combined_df.head())

princeton_bridges.to_csv(
    "princeton_bridges.csv",
    index=False
)