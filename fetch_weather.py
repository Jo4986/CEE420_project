#This code fetches weather information
import requests
import pandas as pd

HEADERS = {
    "User-Agent": "(PrincetonTrafficProject, jo4986@princeton.edu)",
    "Accept": "application/geo+json"
}

def fetch_weather(lat=40.35, lon=-74.66):

    url = f"https://api.weather.gov/points/{lat},{lon}"

    response = requests.get(
        url, headers=HEADERS, timeout=30
    )
    response.raise_for_status()

    hourly_url = response.json()["properties"]["forecastHourly"]

    response = requests.get(
        hourly_url, headers=HEADERS, timeout=30
    )
    response.raise_for_status()

    periods = response.json()["properties"]["periods"]

    weather = []

    for period in periods:
        weather.append({
            "Time": period["startTime"],
            "Temperature": period["temperature"],
            "Temperature Unit": period["temperatureUnit"],
            "Precipitation Probability": (
                period.get("probabilityOfPrecipitation", {})
                or {}
            ).get("value"),
            "Wind Speed": period["windSpeed"],
            "Wind Direction": period["windDirection"],
            "Forecast": period["shortForecast"]
        })

    return pd.DataFrame(weather)


if __name__ == "__main__":
    weather_df = fetch_weather()

    print(weather_df.head(10).to_string(index=False))

    weather_df.to_csv("princeton_weather.csv", index=False)



def fetch_weather_alerts(lat=40.35, lon=-74.66):

    url = "https://api.weather.gov/alerts/active"

    response = requests.get(
        url,
        params={"point": f"{lat},{lon}"},
        headers=HEADERS,
        timeout=30
    )

    response.raise_for_status()

    alerts = []

    for feature in response.json()["features"]:
        properties = feature["properties"]

        alerts.append({
            "Event": properties["event"],
            "Severity": properties["severity"],
            "Headline": properties["headline"],
            "Expires": properties["expires"]
        })

    return pd.DataFrame(
        alerts,
        columns=["Event", "Severity", "Headline", "Expires"]
    )