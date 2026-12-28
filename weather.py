import asyncio
import aiohttp


async def get_temperature(city):
    geo_url = "https://geocoding-api.open-meteo.com/v1/search"
    weather_url = "https://api.open-meteo.com/v1/forecast"

    async with aiohttp.ClientSession() as session:
        try:
            params = {"name": city, "count": 1, "language": "ru"}

            async with session.get(geo_url, params=params, timeout=10) as response:
                response.raise_for_status()
                data = await response.json()

            if not data.get("results"):
                return None

            location = data["results"][0]

            params = {
                "latitude": location["latitude"],
                "longitude": location["longitude"],
                "current": "temperature_2m"
            }

            async with session.get(weather_url, params=params, timeout=10) as response:
                response.raise_for_status()
                data = await response.json()

            return data["current"]["temperature_2m"]

        except (aiohttp.ClientError, asyncio.TimeoutError):
            return None


async def get_water_goal(city, water_goal):
    temperature = await get_temperature(city)

    if temperature is not None and temperature > 25:
        water_goal += 500

    return water_goal, temperature