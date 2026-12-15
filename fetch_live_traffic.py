#This code fetches live traffic using TOMTOM API
import requests
import pandas as pd
import os

from datetime import datetime, timezone

API_KEY = "FrVzuVWB2IqMNNjZVbkQvUKbfmuNj8xD"

def fetch_live_traffic(lat, lon):

    if not API_KEY:
        raise ValueError("Missing TomTom API key")

    url = (
        "https://api.tomtom.com/traffic/services/4/"
        "flowSegmentData/absolute/18/json"
    )

    params = {
        "key": API_KEY,
        "point": f"{lat},{lon}",
        "unit": "mph"
    }

    response = requests.get(
        url, params=params, timeout=30
    )

    if response.status_code != 200:
        print("Status Code:", response.status_code)
        print("Response:", response.text.replace(API_KEY, "[REDACTED]"))
        raise RuntimeError("TomTom API request failed")

    data = response.json()["flowSegmentData"]

    return {
        "Timestamp": datetime.now(timezone.utc).isoformat(),
        "Latitude": lat,
        "Longitude": lon,
        "Current Speed": data["currentSpeed"],
        "Free Flow Speed": data["freeFlowSpeed"],
        "Current Travel Time": data["currentTravelTime"],
        "Free Flow Travel Time": data["freeFlowTravelTime"],
        "Confidence": data["confidence"],
        "Road Closure": data["roadClosure"],
        "Segment Coordinates": data["coordinates"]["coordinate"]
    }


if __name__ == "__main__":

    result = fetch_live_traffic(40.35, -74.66)

    print(result)



