import asyncio
import aiohttp
from config import FOOD_API_KEY


async def get_food_info(product_name):
    url = "https://perek.us/api/v1/foods/search"

    params = {
        "q": product_name,
        "type": "food",
        "limit": 5
    }

    headers = {"X-Api-Key": FOOD_API_KEY}

    async with aiohttp.ClientSession() as session:
        try:
            async with session.get(
                url, params=params, headers=headers, timeout=10
            ) as response:
                response.raise_for_status()
                data = await response.json()

            products = []

            for food in data.get("foods", []):
                name = food.get("name")
                per100 = food.get("per100") or {}
                calories = per100.get("kcal")

                if food.get("unit") == "г" and name and calories is not None:
                    products.append({
                        "name": name,
                        "calories": calories
                    })

            return products

        except (aiohttp.ClientError, asyncio.TimeoutError, ValueError) as error:
            print(f"Ошибка API: {error}")
            return None