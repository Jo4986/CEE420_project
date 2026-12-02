import osmnx as ox
import networkx as nx

G = ox.load_graphml("princeton_network.graphml")

# Approximate starting location: Princeton University
start_lat = 40.3431
start_lon = -74.6551

# Approximate destination: Princeton Junction Station
end_lat = 40.3163
end_lon = -74.6237

# Find closest road network nodes
start_node = ox.distance.nearest_nodes(
    G, X=start_lon, Y=start_lat
)

end_node = ox.distance.nearest_nodes(
    G, X=end_lon, Y=end_lat
)

# Dijkstra's algorithm
route = nx.shortest_path(
    G,
    source=start_node,
    target=end_node,
    weight="travel_time",
    method="dijkstra"
)

travel_time = nx.shortest_path_length(
    G,
    source=start_node,
    target=end_node,
    weight="travel_time",
    method="dijkstra"
)

print("Number of nodes in route:", len(route))

print(
    "Estimated travel time:",
    round(travel_time / 60, 2),
    "minutes"
)


import folium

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
    name="Street Map",
    overlay=False,
    control=True
).add_to(m)


route_edges = ox.routing.route_to_gdf(
    G,
    route,
    weight="travel_time"
)

folium.GeoJson(
    route_edges.geometry.to_json(),
    style_function=lambda feature: {
        "color": "blue",
        "weight": 5,
        "opacity": 0.8
    },
    name="Baseline Route"
).add_to(m)

folium.Marker(
    [start_lat, start_lon],
    popup="Princeton University",
    icon=folium.Icon(color="green")
).add_to(m)

folium.Marker(
    [end_lat, end_lon],
    popup="Princeton Junction Station",
    icon=folium.Icon(color="red")
).add_to(m)

folium.LayerControl().add_to(m)

m.save("princeton_route.html")

route_edges = ox.routing.route_to_gdf(
    G,
    route,
    weight="travel_time"
)

columns = [
    "name",
    "length",
    "speed_kph",
    "travel_time",
    "bridge"
]

available_columns = [
    col for col in columns
    if col in route_edges.columns
]

print("\nBASELINE ROUTE")
print(route_edges[available_columns].to_string())

print(
    "\nTotal distance (km):",
    round(route_edges["length"].sum() / 1000, 2)
)