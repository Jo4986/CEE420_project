# The code below is the primarly/main code in regard to final dynamic and static route reconmendations
# The output is the html file: dynamic_route_comparison.html
import osmnx as ox
import networkx as nx
import pandas as pd
import numpy as np
import folium

#import other code files
from fetch_live_traffic import fetch_live_traffic
from fetch_weather import fetch_weather


# LOAD ROAD NETWORK AND BRIDGE DATA
G = ox.load_graphml("princeton_network.graphml")

bridges = pd.read_csv(
    "bridge_candidates.csv",
    dtype={"Bridge ID": str}
)

# Preserve original graph for baseline comparison*****
G_dynamic = G.copy()

# Initialize dynamic travel times and weights
for u, v, key, data in G_dynamic.edges(
    keys=True, data=True
):
    data["dynamic_travel_time"] = data["travel_time"]
    data["bridge_weight"] = 1.0
    data["weather_weight"] = 1.0


# 8 PRIORITY BRIDGES

priority_ids = [
    "3000156",
    "1100037",
    "1107612",
    "1103158",
    "1100065",
    "3000155",
    "1100008",
    "3000157"
]

priority_bridges = bridges[
    bridges["Bridge ID"].isin(priority_ids)
].copy()

print("Priority bridges:", len(priority_bridges))


# FETCH REAL-TIME TRAFFIC

live_results = []

for _, bridge in priority_bridges.iterrows():

    try:
        traffic = fetch_live_traffic(
            bridge["Latitude"],
            bridge["Longitude"]
        )

        traffic["Bridge ID"] = bridge["Bridge ID"]
        traffic["u"] = int(bridge["u"])
        traffic["v"] = int(bridge["v"])
        traffic["key"] = int(bridge["key"])
        traffic["Matched Road"] = bridge["Matched Road"]

        live_results.append(traffic)

    except Exception as e:

        print(
            f"Failed for bridge {bridge['Bridge ID']}: "
            f"{type(e).__name__}"
        )

live_df = pd.DataFrame(live_results)

live_df.to_csv(
    "priority_bridge_traffic.csv",
    index=False
)

if live_df.empty:

    print(
        "WARNING: No live traffic data retrieved. "
        "Using estimated road speeds."
    )

else:

    print(live_df[[
        "Bridge ID",
        "Matched Road",
        "Current Speed",
        "Free Flow Speed",
        "Confidence",
        "Road Closure"
    ]].to_string(index=False))


# UPDATE REAL-TIME TRAFFIC WEIGHTS

def update_edge_traffic(
    graph,
    u,
    v,
    key,
    speed_mph,
    road_closure,
    confidence
):

    if not graph.has_edge(u, v, key):
        return False

    # Ignore low-confidence measurements
    if pd.isna(confidence) or confidence < 0.8:
        return False

    # Remove reported closed road segments
    if (
        isinstance(road_closure, (bool, np.bool_))
        and road_closure
    ):
        graph.remove_edge(u, v, key)
        return True

    # Ignore invalid speeds
    if (
        pd.isna(speed_mph)
        or not np.isfinite(speed_mph)
        or speed_mph <= 0
    ):
        return False

    length = graph[u][v][key]["length"]

    # Convert miles per hour to meters per second
    speed_mps = speed_mph * 0.44704

    dynamic_time = length / speed_mps

    graph[u][v][key]["dynamic_travel_time"] = (
        dynamic_time
    )

    graph[u][v][key]["live_speed_mph"] = speed_mph

    return True


# Provisional matches for prototype testing.
# Replace with independently verified bridge IDs.
verified_ids = set(priority_ids)

updated_edges = 0

for _, row in live_df.iterrows():

    if row["Bridge ID"] not in verified_ids:
        continue

    success = update_edge_traffic(
        G_dynamic,
        int(row["u"]),
        int(row["v"]),
        int(row["key"]),
        row["Current Speed"],
        row["Road Closure"],
        row["Confidence"]
    )

    if success:
        updated_edges += 1

print("Updated road edges:", updated_edges)


# BRIDGE CONDITION WEIGHTS

condition_weights = {
    "GOOD": 1.00,
    "FAIR": 1.05,
    "POOR": 1.15
}

# Apply condition weights to matched bridges
for _, bridge in bridges.iterrows():

    u = int(bridge["u"])
    v = int(bridge["v"])
    key = int(bridge["key"])

    condition = str(
        bridge["Condition Category"]
    ).strip().upper()

    multiplier = condition_weights.get(
        condition, 1.0
    )

    if G_dynamic.has_edge(u, v, key):

        edge = G_dynamic[u][v][key]

        # Retain the highest condition penalty
        # if multiple bridge records match an edge
        if (
            "bridge_condition" not in edge
            or multiplier > edge["bridge_weight"]
        ):

            edge["bridge_weight"] = multiplier
            edge["bridge_condition"] = condition

print("Bridge condition weights applied")


# WEATHER CONDITION WEIGHTS

def get_weather_weight(forecast):

    forecast = str(forecast).lower()

    if any(term in forecast for term in [
        "freezing rain", "ice", "sleet"
    ]):
        return 1.35

    elif any(term in forecast for term in [
        "snow", "blizzard"
    ]):
        return 1.25

    elif any(term in forecast for term in [
        "heavy rain", "thunderstorm"
    ]):
        return 1.15

    elif any(term in forecast for term in [
        "rain", "showers", "drizzle"
    ]):
        return 1.05

    return 1.00


weather_weight = 1.0
weather_available = False

try:

    weather_df = fetch_weather()

    if not weather_df.empty:

        current_weather = weather_df.iloc[0]

        forecast = current_weather["Forecast"]

        weather_weight = get_weather_weight(
            forecast
        )

        weather_available = True

        print("\nWEATHER CONDITIONS")

        print(
            "Forecast time:",
            current_weather["Time"]
        )

        print("Forecast:", forecast)

        print(
            "Temperature:",
            current_weather["Temperature"],
            current_weather["Temperature Unit"]
        )

        print(
            "Precipitation probability:",
            current_weather["Precipitation Probability"]
        )

        print(
            "Wind speed:",
            current_weather["Wind Speed"]
        )

        print(
            "Weather multiplier:",
            weather_weight
        )

except Exception as e:

    print(
        "Weather data unavailable:",
        type(e).__name__
    )


# Apply experimental weather exposure penalties
# specifically to bridge road segments

for u, v, key, data in G_dynamic.edges(
    keys=True, data=True
):

    bridge_tag = str(
        data.get("bridge", "")
    ).lower()

    if (
        "bridge_condition" in data
        or bridge_tag == "yes"
    ):
        data["weather_weight"] = weather_weight


# COMBINED DYNAMIC EDGE WEIGHTS

for u, v, key, data in G_dynamic.edges(
    keys=True, data=True
):

    data["combined_weight"] = (
        data["dynamic_travel_time"]
        * data["bridge_weight"]
        * data["weather_weight"]
    )

print("\nCombined dynamic weights calculated")


# WEIGHTING SUMMARY

bridge_count = sum(
    data["bridge_weight"] > 1.0
    for _, _, _, data in G_dynamic.edges(
        keys=True, data=True
    )
)

weather_count = sum(
    data["weather_weight"] > 1.0
    for _, _, _, data in G_dynamic.edges(
        keys=True, data=True
    )
)

print("\nWEIGHTING SUMMARY")

print(
    "Edges with bridge condition penalties:",
    bridge_count
)

print(
    "Edges with weather penalties:",
    weather_count
)

print(
    "Weather data available:",
    weather_available
)


# ORIGIN AND DESTINATION

# Princeton Junction
start_lat = 40.3163
start_lon = -74.6237

# Princeton University
end_lat = 40.3431
end_lon = -74.6551

start_node = ox.distance.nearest_nodes(
    G,
    X=start_lon,
    Y=start_lat
)

end_node = ox.distance.nearest_nodes(
    G,
    X=end_lon,
    Y=end_lat
)


# BASELINE AND DYNAMIC ROUTING

try:

    # Baseline: static estimated travel time
    baseline_route = nx.shortest_path(
        G,
        source=start_node,
        target=end_node,
        weight="travel_time",
        method="dijkstra"
    )

    # Dynamic: traffic, infrastructure and weather
    dynamic_route = nx.shortest_path(
        G_dynamic,
        source=start_node,
        target=end_node,
        weight="combined_weight",
        method="dijkstra"
    )

except nx.NetworkXNoPath:

    raise SystemExit(
        "No available route between origin "
        "and destination."
    )


# EXTRACT ROAD SEGMENTS

baseline_edges = ox.routing.route_to_gdf(
    G,
    baseline_route,
    weight="travel_time"
)

dynamic_edges = ox.routing.route_to_gdf(
    G_dynamic,
    dynamic_route,
    weight="combined_weight"
)


# CALCULATE ROUTE METRICS

baseline_time = baseline_edges[
    "travel_time"
].sum()

dynamic_time = dynamic_edges[
    "dynamic_travel_time"
].sum()

dynamic_cost = dynamic_edges[
    "combined_weight"
].sum()

baseline_distance = baseline_edges[
    "length"
].sum() / 1000

dynamic_distance = dynamic_edges[
    "length"
].sum() / 1000


# ROUTE COMPARISON

print("\nROUTE COMPARISON")

print(
    "Baseline travel time:",
    round(baseline_time / 60, 2),
    "minutes"
)

print(
    "Dynamic travel time:",
    round(dynamic_time / 60, 2),
    "minutes"
)

print(
    "Baseline distance:",
    round(baseline_distance, 2),
    "km"
)

print(
    "Dynamic distance:",
    round(dynamic_distance, 2),
    "km"
)

print(
    "Route changed:",
    list(baseline_edges.index)
    != list(dynamic_edges.index)
)

print(
    "Infrastructure and weather-adjusted cost:",
    round(dynamic_cost / 60, 2),
    "weighted minutes"
)


# COMPARE ROUTES UNDER SAME CONDITIONS

baseline_current_time = 0.0
baseline_combined_cost = 0.0
baseline_available = True

for u, v, key in baseline_edges.index:

    if not G_dynamic.has_edge(u, v, key):

        baseline_available = False
        break

    edge = G_dynamic[u][v][key]

    baseline_current_time += edge[
        "dynamic_travel_time"
    ]

    baseline_combined_cost += edge[
        "combined_weight"
    ]

print("\nCOMPARISON UNDER CURRENT CONDITIONS")

if baseline_available:

    print(
        "Baseline route under current traffic:",
        round(baseline_current_time / 60, 2),
        "minutes"
    )

    print(
        "Baseline combined routing cost:",
        round(baseline_combined_cost / 60, 2),
        "weighted minutes"
    )

    print(
        "Dynamic combined routing cost:",
        round(dynamic_cost / 60, 2),
        "weighted minutes"
    )

    print(
        "Estimated travel time savings:",
        round(
            (baseline_current_time - dynamic_time) / 60,
            2
        ),
        "minutes"
    )

    print(
        "Combined routing cost reduction:",
        round(
            (baseline_combined_cost - dynamic_cost) / 60,
            2
        ),
        "weighted minutes"
    )

else:

    print(
        "Baseline route unavailable due to "
        "a reported road closure."
    )


# BRIDGES ON DYNAMIC ROUTE

print("\nBRIDGES ON DYNAMIC ROUTE")

if "bridge_condition" in dynamic_edges.columns:

    route_bridges = dynamic_edges[
        dynamic_edges["bridge_condition"].notna()
    ]

else:

    route_bridges = pd.DataFrame()

if not route_bridges.empty:

    print(route_bridges[[
        "bridge_condition",
        "bridge_weight",
        "weather_weight",
        "dynamic_travel_time",
        "combined_weight"
    ]].to_string())

else:

    print("No condition-matched bridges on route")


# MAP VISUALIZATION

m = folium.Map(
    location=[
        (start_lat + end_lat) / 2,
        (start_lon + end_lon) / 2
    ],
    zoom_start=13,
    tiles=None
)

folium.TileLayer(
    tiles=(
        "https://server.arcgisonline.com/ArcGIS/rest/"
        "services/World_Street_Map/MapServer/tile/{z}/{y}/{x}"
    ),
    attr="Tiles &copy; Esri",
    name="Street Map"
).add_to(m)


# Baseline route
folium.GeoJson(
    baseline_edges.geometry.to_json(),
    name="Baseline Route",
    style_function=lambda feature: {
        "color": "blue",
        "weight": 8,
        "dashArray": "8, 6",
        "opacity": 0.8
    }
).add_to(m)


# Dynamic route
folium.GeoJson(
    dynamic_edges.geometry.to_json(),
    name="Dynamic Route",
    style_function=lambda feature: {
        "color": "green",
        "weight": 4,
        "opacity": 0.9
    }
).add_to(m)


# BRIDGE CONDITION MAP MARKERS

bridge_layer = folium.FeatureGroup(
    name="Bridge Conditions",
    show=False
)

condition_colors = {
    "GOOD": "green",
    "FAIR": "orange",
    "POOR": "red"
}

for _, bridge in bridges.iterrows():

    condition = str(
        bridge["Condition Category"]
    ).strip().upper()

    if pd.isna(bridge["Latitude"]) or pd.isna(
        bridge["Longitude"]
    ):
        continue

    color = condition_colors.get(
        condition, "gray"
    )

    folium.CircleMarker(
        location=[
            bridge["Latitude"],
            bridge["Longitude"]
        ],
        radius=5,
        color=color,
        fill=True,
        fill_color=color,
        fill_opacity=0.8,
        popup=(
            f"Bridge ID: {bridge['Bridge ID']}<br>"
            f"Condition: {condition}<br>"
            f"Condition multiplier: "
            f"{condition_weights.get(condition, 1.0)}"
        )
    ).add_to(bridge_layer)

bridge_layer.add_to(m)


# ORIGIN AND DESTINATION MARKERS

folium.Marker(
    [start_lat, start_lon],
    popup="Princeton Junction",
    tooltip="Origin: Princeton Junction",
    icon=folium.Icon(color="blue")
).add_to(m)

folium.Marker(
    [end_lat, end_lon],
    popup="Princeton University",
    tooltip="Destination: Princeton University",
    icon=folium.Icon(color="red")
).add_to(m)

folium.LayerControl().add_to(m)

m.save("dynamic_route_comparison.html")

print("\nMap saved: dynamic_route_comparison.html")
