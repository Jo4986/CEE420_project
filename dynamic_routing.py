import osmnx as ox
import networkx as nx
import pandas as pd
import numpy as np
import folium

from fetch_live_traffic import fetch_live_traffic

G = ox.load_graphml("princeton_network.graphml")

bridges = pd.read_csv(
    "bridge_candidates.csv",
    dtype={"Bridge ID": str}
)

# Preserve the original graph for comparison
G_dynamic = G.copy()

# Initialize dynamic travel times
for u, v, key, data in G_dynamic.edges(
    keys=True, data=True
):
    data["dynamic_travel_time"] = data["travel_time"]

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
    raise RuntimeError("No live traffic data retrieved")

print(live_df[[
    "Bridge ID",
    "Matched Road",
    "Current Speed",
    "Free Flow Speed",
    "Confidence",
    "Road Closure"
]].to_string(index=False))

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

    # Ignore low-confidence traffic measurements
    if pd.isna(confidence) or confidence < 0.8:
        return False

    # Remove confirmed closed road segments
    if road_closure is True:
        graph.remove_edge(u, v, key)
        return True

    # Ignore invalid speeds
    if pd.isna(speed_mph) or speed_mph <= 0:
        return False

    length = graph[u][v][key]["length"]

    speed_mps = speed_mph * 0.44704

    dynamic_time = length / speed_mps

    graph[u][v][key]["dynamic_travel_time"] = (
        dynamic_time
    )

    graph[u][v][key]["live_speed_mph"] = speed_mph

    return True

# Populate after inspecting the returned segments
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




# ====================================
# BASELINE AND DYNAMIC ROUTING
# ====================================

# Princeton Junction
start_lat = 40.3163
start_lon = -74.6237

# Princeton University
end_lat = 40.3431
end_lon = -74.6551

start_node = ox.distance.nearest_nodes(
    G, X=start_lon, Y=start_lat
)

end_node = ox.distance.nearest_nodes(
    G, X=end_lon, Y=end_lat
)

# Baseline shortest path
baseline_route = nx.shortest_path(
    G,
    source=start_node,
    target=end_node,
    weight="travel_time",
    method="dijkstra"
)

# Dynamic shortest path
dynamic_route = nx.shortest_path(
    G_dynamic,
    source=start_node,
    target=end_node,
    weight="dynamic_travel_time",
    method="dijkstra"
)

# Extract road segments for visualization
baseline_edges = ox.routing.route_to_gdf(
    G,
    baseline_route,
    weight="travel_time"
)

dynamic_edges = ox.routing.route_to_gdf(
    G_dynamic,
    dynamic_route,
    weight="dynamic_travel_time"
)

# Calculate travel times
baseline_time = baseline_edges["travel_time"].sum()

dynamic_time = dynamic_edges[
    "dynamic_travel_time"
].sum()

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
    round(baseline_edges["length"].sum() / 1000, 2),
    "km"
)

print(
    "Dynamic distance:",
    round(dynamic_edges["length"].sum() / 1000, 2),
    "km"
)

print(
    "Route changed:",
    baseline_route != dynamic_route
)


m = folium.Map(
    location=[40.33, -74.64],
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

folium.GeoJson(
    baseline_edges.geometry.to_json(),
    name="Baseline Route",
    style_function=lambda feature: {
        "color": "blue",
        "weight": 5,
        "dashArray": "8, 6"
    }
).add_to(m)

folium.GeoJson(
    dynamic_edges.geometry.to_json(),
    name="Dynamic Route",
    style_function=lambda feature: {
        "color": "green",
        "weight": 5
    }
).add_to(m)

folium.Marker(
    [start_lat, start_lon],
    popup="Princeton University"
).add_to(m)

folium.Marker(
    [end_lat, end_lon],
    popup="Princeton Junction"
).add_to(m)

folium.LayerControl().add_to(m)

m.save("dynamic_route_comparison.html")
