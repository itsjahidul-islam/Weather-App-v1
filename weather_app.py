"""Weather app: ask a weather API, show the answer, keep a saved copy."""

import argparse
import json
import os
import sys
from datetime import datetime
from pathlib import Path

import requests

GEO_URL = os.environ.get("GEO_URL", "https://geocoding-api.open-meteo.com/v1/search")
FORECAST_URL = os.environ.get("FORECAST_URL", "https://api.open-meteo.com/v1/forecast")
CACHE_FILE = Path("weather_cache.json")
TIMEOUT = 8          # seconds. Never wait forever for a server.


WEATHER_CODES = {
    0: "Clear sky", 1: "Mainly clear", 2: "Partly cloudy", 3: "Overcast",
    45: "Fog", 48: "Freezing fog",
    51: "Light drizzle", 53: "Drizzle", 55: "Heavy drizzle",
    61: "Light rain", 63: "Rain", 65: "Heavy rain",
    71: "Light snow", 73: "Snow", 75: "Heavy snow",
    80: "Rain showers", 81: "Heavy showers", 82: "Violent showers",
    95: "Thunderstorm", 96: "Thunderstorm with hail", 99: "Severe thunderstorm with hail",
}


def describe(code):
    """Turn a weather code (a number) into words."""
    return WEATHER_CODES.get(code, f"Unknown (code {code})")


class WeatherError(Exception):
    """One error type for every problem, always with a message a human can read."""


def get_json(url, params):
    """Ask a server a question and return its answer as Python data."""
    try:
        response = requests.get(url, params=params, timeout=TIMEOUT)
        response.raise_for_status()
        return response.json()
    except requests.exceptions.ConnectionError:
        raise WeatherError("Cannot reach the weather server. Check your internet.")
    except requests.exceptions.Timeout:
        raise WeatherError("The weather server took too long to answer.")
    except requests.exceptions.HTTPError as err:
        raise WeatherError(f"The server returned an error: {err.response.status_code}")
    except ValueError:
        raise WeatherError("The server sent something that is not JSON.")


def find_city(name):
    """City name -> latitude and longitude (this is called geocoding)."""
    data = get_json(GEO_URL, {"name": name, "count": 1, "language": "en"})
    results = data.get("results")
    if not results:
        raise WeatherError(f"I could not find a city called '{name}'.")
    place = results[0]
    return {"name": place["name"], "country": place.get("country", ""),
            "lat": place["latitude"], "lon": place["longitude"]}


def get_weather(lat, lon):
    """Latitude + longitude -> current weather and a 5-day forecast."""
    params = {
        "latitude": lat, "longitude": lon, "timezone": "auto", "forecast_days": 5,
        "current": "temperature_2m,relative_humidity_2m,apparent_temperature,precipitation,weather_code,wind_speed_10m",
        "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max",
    }
    data = get_json(FORECAST_URL, params)
    if "current" not in data or "daily" not in data:
        raise WeatherError("The answer is missing weather data.")
    return data


def to_unit(celsius, fahrenheit=False):
    """Celsius -> Fahrenheit if asked."""
    return celsius * 9 / 5 + 32 if fahrenheit else celsius


def advice(temp_c, rain_chance, wind_kmh):
    """Simple, friendly tips from the numbers."""
    tips = []
    if rain_chance >= 50:
        tips.append("Take an umbrella.")
    if temp_c >= 32:
        tips.append("It is hot. Drink water and avoid the midday sun.")
    elif temp_c <= 18:
        tips.append("It is cool. Wear a jacket.")
    if wind_kmh >= 30:
        tips.append("Strong wind. Hold your umbrella tight!")
    return tips or ["Nice weather. Enjoy your day!"]


def format_report(city, data, fahrenheit=False):
    """Build the text we show on the screen."""
    unit = "F" if fahrenheit else "C"
    now, daily = data["current"], data["daily"]

    def temp(celsius):
        return f"{to_unit(celsius, fahrenheit):.0f}°{unit}"

    lines = [f"Weather in {city['name']}, {city['country']}",
             f"Now: {describe(now['weather_code'])}, {temp(now['temperature_2m'])} "
             f"(feels like {temp(now['apparent_temperature'])})",
             f"Humidity {now['relative_humidity_2m']}%   Wind {now['wind_speed_10m']:.0f} km/h   "
             f"Rain now {now['precipitation']} mm",
             "", "5-day forecast"]
    for i, day in enumerate(daily["time"]):
        name = datetime.strptime(day, "%Y-%m-%d").strftime("%a %d %b")
        lines.append(f"  {name}  {temp(daily['temperature_2m_min'][i]):>5} to {temp(daily['temperature_2m_max'][i]):>5}"
                     f"  rain {daily['precipitation_probability_max'][i]:>3}%  {describe(daily['weather_code'][i])}")
    lines.append("")
    for tip in advice(now["temperature_2m"], daily["precipitation_probability_max"][0], now["wind_speed_10m"]):
        lines.append("Tip: " + tip)
    return "\n".join(lines)


def save_cache(query, city, data):
    """Keep the last answer on disk, so the app still works offline."""
    saved = {"saved": datetime.now().isoformat(timespec="minutes"),
             "query": query.lower(), "city": city, "data": data}
    CACHE_FILE.write_text(json.dumps(saved), encoding="utf-8")


def load_cache(query):
    """Return the saved answer if it is for the same city, else None."""
    if not CACHE_FILE.exists():
        return None
    saved = json.loads(CACHE_FILE.read_text(encoding="utf-8"))
    return saved if saved["query"] == query.lower() else None


def main(argv=None):
    parser = argparse.ArgumentParser(description="A simple weather app")
    parser.add_argument("city", nargs="+", help="city name, for example: Dhaka")
    parser.add_argument("--fahrenheit", action="store_true", help="show temperatures in F")
    args = parser.parse_args(argv)
    query = " ".join(args.city)
    try:
        city = find_city(query)
        data = get_weather(city["lat"], city["lon"])
        save_cache(query, city, data)
    except WeatherError as err:
        print("Problem:", err)
        saved = load_cache(query)
        if saved is None:
            return 1
        print(f"Showing saved data from {saved['saved']} (it may be old).\n")
        city, data = saved["city"], saved["data"]
    print(format_report(city, data, args.fahrenheit))
    return 0


if __name__ == "__main__":
    sys.exit(main())
