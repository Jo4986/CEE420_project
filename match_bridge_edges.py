#This code matches bridge to edges, which we later use for Dijkstra's algo
import osmnx as ox
import pandas as pd

G = ox.load_graphml("princeton_network.graphml")

bridges = pd.read_csv("princeton_bridges.csv")

bridges = bridges.dropna(
    subset=["Latitude", "Longitude"]
).copy()

# Project the graph into a metric coordinate system
G_projected = ox.project_graph(G)

# Project bridge coordinates into the same system
import geopandas as gpd

bridge_points = gpd.GeoDataFrame(
    bridges,
    geometry=gpd.points_from_xy(
        bridges["Longitude"],
        bridges["Latitude"]
    ),
    crs="EPSG:4326"
).to_crs(G_projected.graph["crs"])

# Find the closest edge to each bridge
edges, distances = ox.distance.nearest_edges(
    G_projected,
    X=bridge_points.geometry.x.to_numpy(),
    Y=bridge_points.geometry.y.to_numpy(),
    return_dist=True
)

bridges["Edge"] = list(edges)
bridges["Match Distance (m)"] = distances


road_names = []
bridge_tags = []

for edge in bridges["Edge"]:

    u, v, key = edge

    data = G[u][v][key]

    road_names.append(data.get("name"))
    bridge_tags.append(data.get("bridge"))

bridges["Matched Road"] = road_names
bridges["OSM Bridge Tag"] = bridge_tags

bridges["u"] = bridges["Edge"].apply(lambda x: x[0])
bridges["v"] = bridges["Edge"].apply(lambda x: x[1])
bridges["key"] = bridges["Edge"].apply(lambda x: x[2])

print(bridges[[
    "Bridge ID",
    "Condition Category",
    "Matched Road",
    "OSM Bridge Tag",
    "Match Distance (m)"
]].to_string(index=False))

bridges.to_csv(
    "bridge_edge_matches.csv",
    index=False
)


print("\nMATCH DISTANCE STATISTICS")

print(bridges["Match Distance (m)"].describe())

print("\nOSM BRIDGE TAGS")

print(
    bridges["OSM Bridge Tag"]
    .value_counts(dropna=False)
)

print("\nBRIDGES WITHIN 30 METERS OF AN EDGE")

print(
    (bridges["Match Distance (m)"] <= 30).sum()
)

verified_candidates = bridges[
    (bridges["Match Distance (m)"] <= 30)
    & (bridges["OSM Bridge Tag"] == "yes")
].copy()

print(
    "Higher-confidence candidates:",
    len(verified_candidates)
)

verified_candidates.to_csv(
    "bridge_candidates.csv",
    index=False
)