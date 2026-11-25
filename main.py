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
def condition_color(value):
    """Match condition labels loosely: case-insensitive, trims whitespace."""
    if pd.isna(value):
        return "#757575"
    v = str(value).strip().lower()
    if v.startswith(("good", "g")):
        return "#2e7d32"   # green
    if v.startswith(("fair", "f")):
        return "#f9a825"   # yellow
    if v.startswith(("poor", "p")):
        return "#c62828"   # red
    return "#757575"       # unknown -> gray

# ---- Helpers ----
def filter_princeton(df):
    return df[
        df["Latitude"].between(LAT_MIN, LAT_MAX)
        & df["Longitude"].between(LON_MIN, LON_MAX)
    ].copy()

def to_num(series):
    """Strip commas/whitespace and convert to numbers; bad values become NaN."""
    return pd.to_numeric(
        series.astype(str).str.replace(",", "", regex=False).str.strip(),
        errors="coerce",
    )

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

princeton_bridges["Average Daily Traffic Quantity"] = to_num(
    princeton_bridges["Average Daily Traffic Quantity"]
)
princeton_traffic["Annual Average Daily Traffic"] = to_num(
    princeton_traffic["Annual Average Daily Traffic"]
)
princeton_traffic["Year"] = to_num(princeton_traffic["Year"])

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
max_adt = princeton_bridges["Average Daily Traffic Quantity"].max()
max_adt = max_adt if pd.notna(max_adt) and max_adt > 0 else 1

for _, row in princeton_bridges.iterrows():
    condition = row["Condition Category"]
    adt = row["Average Daily Traffic Quantity"]
    radius = 5 + 7 * (adt / max_adt) if pd.notna(adt) else 5

    folium.CircleMarker(
        location=[row["Latitude"], row["Longitude"]],
        radius=radius,
        color="white",
        weight=1,
        fill=True,
        fill_color=condition_color(condition),
        fill_opacity=0.85,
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

m.save("princeton_traffic_map.html")
print("Saved princeton_traffic_map.html")