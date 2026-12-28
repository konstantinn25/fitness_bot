import asyncio
import logging
import sys
from config import TOKEN
from aiogram import Bot, Dispatcher
from aiogram.filters import Command, CommandObject
from aiogram.types import Message, BufferedInputFile
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from database import (
    init_db, save_user, get_user, add_water,
    add_food, add_workout, get_daily_stats, get_weekly_stats
)
from food import get_food_info
from weather import get_water_goal
from middlewares import LoggingMiddleware
from graphs import create_graphs


dp = Dispatcher()
dp.message.middleware(LoggingMiddleware())

WORKOUTS = {
    "бег": 10,
    "ходьба": 4,
    "плавание": 8,
    "велосипед": 7,
    "йога": 3,
    "силовая": 6
}


class Profile(StatesGroup):
    weight = State()
    height = State()
    age = State()
    activity = State()
    city = State()
    calorie_goal = State()


class Food(StatesGroup):
    choice = State()
    grams = State()


async def calculate_water_goal(user, stats):
    water_goal, temperature = await get_water_goal(
        user["city"], user["water_goal"]
    )

    water_goal += (stats["workout_minutes"] // 30) * 200

    return water_goal, temperature


@dp.message(Command("start"))
async def cmd_start(message: Message):
    await message.answer(
        "Привет! Я бот для учёта воды, питания и тренировок.\n"
        "Используй /help для просмотра команд."
    )


@dp.message(Command("help"))
async def cmd_help(message: Message):
    await message.answer(
        "Доступные команды:\n"
        "/start — запуск бота\n"
        "/help — список команд\n"
        "/set_profile — настройка профиля\n"
        "/profile — просмотр профиля\n"
        "/log_water <мл> — записать выпитую воду\n"
        "/log_food <продукт> — записать съеденный продукт\n"
        "/log_workout <тип> <минуты> — записать тренировку\n"
        "/check_progress — прогресс за сегодня\n"
        "/show_graphs — графики прогресса за 7 дней\n"
        "/recommendations — персональные рекомендации\n"
    )


@dp.message(Command("profile"))
async def cmd_profile(message: Message):
    user = await get_user(message.from_user.id)

    if user is None:
        await message.answer(
            "Профиль не найден. Используйте /set_profile."
        )
        return

    stats = await get_daily_stats(message.from_user.id)
    water_goal, temperature = await calculate_water_goal(user, stats)
    weather = f"{temperature} °C" if temperature is not None else "Нет данных"

    await message.answer(
        "Ваш профиль:\n\n"
        f"Вес: {user['weight']} кг\n"
        f"Рост: {user['height']} см\n"
        f"Возраст: {user['age']}\n"
        f"Активность: {user['activity']} мин/день\n"
        f"Город: {user['city']}\n\n"
        f"Температура: {weather}\n"
        f"Норма воды: {water_goal} мл\n"
        f"Норма калорий: {user['calorie_goal']} ккал"
    )


@dp.message(Command("log_water"))
async def log_water(message: Message, command: CommandObject):
    user = await get_user(message.from_user.id)

    if user is None:
        await message.answer(
            "Сначала настройте профиль с помощью /set_profile."
        )
        return

    try:
        amount = int(command.args)
        if not 1 <= amount <= 10000:
            raise ValueError
    except (ValueError, TypeError):
        await message.answer(
            "Введите количество воды от 1 до 10000 мл. "
            "Например: /log_water 250"
        )
        return

    logged_water = await add_water(message.from_user.id, amount)

    stats = await get_daily_stats(message.from_user.id)
    water_goal, _ = await calculate_water_goal(user, stats)
    remaining = max(water_goal - logged_water, 0)

    await message.answer(
        f"Записано: {amount} мл\n"
        f"Выпито за сегодня: {logged_water} из {water_goal} мл\n"
        f"Осталось: {remaining} мл"
    )


async def ask_food_grams(message: Message, state: FSMContext, food):
    await state.update_data(calories=food["calories"])
    await state.set_state(Food.grams)

    await message.answer(
        f"{food['name']} — {food['calories']:g} ккал на 100 г.\n\n"
        "Сколько грамм вы съели?"
    )


@dp.message(Command("log_food"))
async def log_food(message: Message, command: CommandObject, state: FSMContext):
    user = await get_user(message.from_user.id)

    if user is None:
        await message.answer(
            "Сначала настройте профиль с помощью /set_profile."
        )
        return

    if not command.args:
        await message.answer("Укажите продукт. Например: /log_food банан")
        return

    await state.clear()

    product_name = command.args.strip()
    
    products = await get_food_info(product_name)

    if products is None:
        await message.answer(
            "Сервис поиска продуктов временно недоступен. "
            "Попробуйте позже."
        )
        return

    if not products:
        await message.answer(
            "Не удалось найти продукт. Попробуйте другое название."
        )
        return

    exact_matches = [
        food for food in products
        if food["name"].casefold() == product_name.casefold()
    ]

    if len(exact_matches) == 1:
        await ask_food_grams(message, state, exact_matches[0])
        return

    await state.update_data(products=products)
    await state.set_state(Food.choice)

    text = "Выберите продукт:\n\n"

    for number, food in enumerate(products, start=1):
        text += f"{number}. {food['name']}\n"

    text += "\nВведите номер продукта:"

    await message.answer(text)


@dp.message(Command("log_workout"))
async def log_workout(message: Message, command: CommandObject):
    user = await get_user(message.from_user.id)

    if user is None:
        await message.answer(
            "Сначала настройте профиль с помощью /set_profile."
        )
        return

    try:
        workout, minutes = (command.args or "").lower().split()
        minutes = int(minutes)

        if not 1 <= minutes <= 1440:
            raise ValueError
    except ValueError:
        await message.answer(
            "Введите тип тренировки и продолжительность от 1 до 1440 минут. "
            "Например: /log_workout бег 30"
        )
        return

    if workout not in WORKOUTS:
        await message.answer(
            f"Доступные тренировки: {', '.join(WORKOUTS)}."
        )
        return

    calories = WORKOUTS[workout] * minutes

    total_minutes = await add_workout(
        message.from_user.id, calories, minutes
    )

    previous_minutes = total_minutes - minutes
    extra_water = (total_minutes // 30 - previous_minutes // 30) * 200

    text = f"{workout.capitalize()} {minutes} мин — {calories} ккал."

    if extra_water > 0:
        text += f"\nДополнительно: выпейте {extra_water} мл воды."

    await message.answer(text)


@dp.message(Command("check_progress"))
async def check_progress(message: Message):
    user = await get_user(message.from_user.id)

    if user is None:
        await message.answer(
            "Сначала настройте профиль с помощью /set_profile."
        )
        return

    stats = await get_daily_stats(message.from_user.id)
    water_goal, _ = await calculate_water_goal(user, stats)

    logged_water = stats["logged_water"]
    logged_calories = stats["logged_calories"]
    burned_calories = stats["burned_calories"]
    calorie_goal = user["calorie_goal"]

    remaining_water = max(water_goal - logged_water, 0)
    balance = logged_calories - burned_calories
    remaining_calories = max(calorie_goal - balance, 0)

    await message.answer(
        "📊 Прогресс:\n\n"
        "Вода:\n"
        f"- Выпито: {logged_water} мл из {water_goal} мл.\n"
        f"- Осталось: {remaining_water} мл.\n\n"
        "Калории:\n"
        f"- Потреблено: {logged_calories:g} ккал из {calorie_goal} ккал.\n"
        f"- Сожжено: {burned_calories:g} ккал.\n"
        f"- Калории с учётом тренировок: {balance:g} ккал.\n"
        f"- Осталось до цели: {remaining_calories:g} ккал."
    )


@dp.message(Command("show_graphs"))
async def show_graphs(message: Message):
    user = await get_user(message.from_user.id)

    if user is None:
        await message.answer(
            "Сначала настройте профиль с помощью /set_profile."
        )
        return

    stats = await get_weekly_stats(message.from_user.id)

    if not stats:
        await message.answer("За последние 7 дней нет данных.")
        return

    image = await asyncio.to_thread(create_graphs, stats)

    photo = BufferedInputFile(image, filename="progress.png")

    await message.answer_photo(
        photo=photo,
        caption="Ваш прогресс за последние 7 дней.\n"
                "Прочерк под датой означает отсутствие записей."
    )


@dp.message(Command("recommendations"))
async def recommendations(message: Message):
    user = await get_user(message.from_user.id)

    if user is None:
        await message.answer(
            "Сначала настройте профиль с помощью /set_profile."
        )
        return

    stats = await get_daily_stats(message.from_user.id)
    water_goal, _ = await calculate_water_goal(user, stats)

    remaining_water = water_goal - stats["logged_water"]
    balance = stats["logged_calories"] - stats["burned_calories"]
    remaining_calories = user["calorie_goal"] - balance

    if remaining_calories > 500:
        food_advice = (
            "Можно выбрать полноценный приём пищи: "
            "куриную грудку с гречкой и овощами или рыбу с рисом."
        )
    elif remaining_calories >= 200:
        food_advice = (
            "Для лёгкого перекуса подойдут творог с ягодами, "
            "натуральный йогурт или фрукты."
        )
    elif remaining_calories > 0:
        food_advice = (
            "Из низкокалорийных продуктов можно выбрать "
            "огурцы, помидоры или овощной салат."
        )
    else:
        food_advice = "Вы достигли дневной нормы калорий."

    if remaining_water > 0:
        water_advice = f"До дневной нормы осталось {remaining_water} мл воды."
    else:
        water_advice = "Дневная норма воды достигнута."

    await message.answer(
        "Персональные рекомендации:\n\n"
        f"Питание:\n{food_advice}\n\n"
        f"Вода:\n{water_advice}"
    )


@dp.message(Command("set_profile"))
async def set_profile(message: Message, state: FSMContext):
    await state.clear()
    await message.answer("Введите ваш вес (в кг):")
    await state.set_state(Profile.weight)


@dp.message(Profile.weight)
async def process_weight(message: Message, state: FSMContext):
    try:
        weight = float(message.text.replace(",", "."))
        if not 1 <= weight <= 500:
            raise ValueError
    except (ValueError, AttributeError):
        await message.answer("Введите вес от 1 до 500 кг:")
        return

    await state.update_data(weight=weight)
    await message.answer("Введите ваш рост (в см):")
    await state.set_state(Profile.height)


@dp.message(Profile.height)
async def process_height(message: Message, state: FSMContext):
    try:
        height = int(message.text)
        if not 30 <= height <= 300:
            raise ValueError
    except (ValueError, TypeError):
        await message.answer("Введите рост от 30 до 300 см:")
        return

    await state.update_data(height=height)
    await message.answer("Введите ваш возраст:")
    await state.set_state(Profile.age)


@dp.message(Profile.age)
async def process_age(message: Message, state: FSMContext):
    try:
        age = int(message.text)
        if not 1 <= age <= 120:
            raise ValueError
    except (ValueError, TypeError):
        await message.answer("Введите возраст от 1 до 120 лет:")
        return

    await state.update_data(age=age)
    await message.answer("Сколько минут активности у вас в день?")
    await state.set_state(Profile.activity)


@dp.message(Profile.activity)
async def process_activity(message: Message, state: FSMContext):
    try:
        activity = int(message.text)
        if not 0 <= activity <= 1440:
            raise ValueError
    except (ValueError, TypeError):
        await message.answer("Введите количество минут от 0 до 1440:")
        return

    await state.update_data(activity=activity)
    await message.answer("В каком городе вы находитесь?")
    await state.set_state(Profile.city)


@dp.message(Profile.city)
async def process_city(message: Message, state: FSMContext):
    city = (message.text or "").strip()

    if not city:
        await message.answer("Введите название города:")
        return

    await state.update_data(city=city)
    await message.answer(
        "Введите желаемую норму калорий в день.\n"
        "Или отправьте 0 для автоматического расчёта:"
    )
    await state.set_state(Profile.calorie_goal)


@dp.message(Profile.calorie_goal)
async def process_calorie_goal(message: Message, state: FSMContext):
    try:
        manual_goal = int(message.text)
        if not 0 <= manual_goal <= 20000:
            raise ValueError
    except (ValueError, TypeError):
        await message.answer(
            "Введите норму от 1 до 20000 ккал "
            "или 0 для автоматического расчёта:"
        )
        return

    data = await state.get_data()

    weight = data["weight"]
    height = data["height"]
    age = data["age"]
    activity = data["activity"]

    water_goal = weight * 30 + (activity // 30) * 500

    if activity == 0:
        activity_calories = 0
    elif activity < 30:
        activity_calories = 200
    elif activity < 60:
        activity_calories = 300
    else:
        activity_calories = 400

    auto_calories = round(
        10 * weight + 6.25 * height - 5 * age + activity_calories
    )

    calorie_goal = manual_goal if manual_goal > 0 else auto_calories

    await save_user(message.from_user.id, {
        "weight": weight,
        "height": height,
        "age": age,
        "activity": activity,
        "city": data["city"],
        "water_goal": round(water_goal),
        "calorie_goal": calorie_goal
    })

    await state.clear()

    await message.answer("Профиль сохранён!")
    await cmd_profile(message)


@dp.message(Food.choice)
async def process_food_choice(message: Message, state: FSMContext):
    data = await state.get_data()
    products = data["products"]

    try:
        number = int(message.text)

        if not 1 <= number <= len(products):
            raise ValueError

    except (ValueError, TypeError):
        await message.answer(
            f"Введите номер продукта от 1 до {len(products)}:"
        )
        return

    food = products[number - 1]

    await ask_food_grams(message, state, food)


@dp.message(Food.grams)
async def process_food_grams(message: Message, state: FSMContext):
    try:
        grams = float(message.text.replace(",", "."))
        if not 0 < grams <= 10000:
            raise ValueError
    except (ValueError, AttributeError):
        await message.answer(
            "Введите количество граммов больше 0 и не более 10000:"
        )
        return

    data = await state.get_data()

    calories = round(data["calories"] * grams / 100, 1)

    await add_food(message.from_user.id, calories)
    await state.clear()

    await message.answer(
        f"Записано: {calories:g} ккал.\n"
    )


async def main():
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        stream=sys.stdout
    )

    await init_db()

    bot = Bot(token=TOKEN)
    logging.info("Бот запущен!")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
