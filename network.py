import osmnx as ox  #Download actual road networks from OpenStreetMap
import networkx as nx

# princeton study area
NORTH = 40.42
SOUTH = 40.28
EAST = -74.56
WEST = -74.76

# Download roads accessible to vehicles
G = ox.graph_from_bbox(
    bbox=(WEST, SOUTH, EAST, NORTH),
    network_type="drive"
)

# Estimate speed limits where unavailable
G = ox.routing.add_edge_speeds(G)

# Calculate baseline travel times in seconds
G = ox.routing.add_edge_travel_times(G)

print("Number of nodes:", G.number_of_nodes())
print("Number of edges:", G.number_of_edges())

# Save locally to avoid repeatedly downloading
ox.save_graphml(G, filepath="princeton_network.graphml")

for u, v, key, data in list(
    G.edges(keys=True, data=True)
)[:5]:

    print("Start Node:", u)
    print("End Node:", v)
    print("Road Name:", data.get("name"))
    print("Length:", data.get("length"))
    print("Speed:", data.get("speed_kph"))
    print("Travel Time:", data.get("travel_time"))
    print("Bridge:", data.get("bridge"))
    print("--------------------")