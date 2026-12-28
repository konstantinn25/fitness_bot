from datetime import date, timedelta
import aiosqlite
from config import DB_PATH


async def init_db():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                weight REAL NOT NULL,
                height INTEGER NOT NULL,
                age INTEGER NOT NULL,
                activity INTEGER NOT NULL,
                city TEXT NOT NULL,
                water_goal INTEGER NOT NULL,
                calorie_goal INTEGER NOT NULL
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS daily_stats (
                user_id INTEGER NOT NULL,
                day TEXT NOT NULL,
                logged_water INTEGER DEFAULT 0,
                logged_calories REAL DEFAULT 0,
                burned_calories REAL DEFAULT 0,
                PRIMARY KEY (user_id, day)
            )
        """)
        cursor = await db.execute("PRAGMA table_info(daily_stats)")
        columns = await cursor.fetchall()

        if "workout_minutes" not in [column[1] for column in columns]:
            await db.execute("""
                ALTER TABLE daily_stats
                ADD COLUMN workout_minutes INTEGER NOT NULL DEFAULT 0
            """)
        await db.commit()


async def save_user(user_id, data):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            INSERT INTO users (
                user_id, weight, height, age, activity,
                city, water_goal, calorie_goal
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(user_id) DO UPDATE SET
                weight = excluded.weight,
                height = excluded.height,
                age = excluded.age,
                activity = excluded.activity,
                city = excluded.city,
                water_goal = excluded.water_goal,
                calorie_goal = excluded.calorie_goal
        """, (
            user_id,
            data["weight"],
            data["height"],
            data["age"],
            data["activity"],
            data["city"],
            data["water_goal"],
            data["calorie_goal"]
        ))
        await db.commit()


async def get_user(user_id):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row

        async with db.execute(
            "SELECT * FROM users WHERE user_id = ?",
            (user_id,)
        ) as cursor:
            row = await cursor.fetchone()

        return dict(row) if row else None


async def add_water(user_id, amount):
    today = date.today().isoformat()

    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute("""
            INSERT INTO daily_stats (user_id, day, logged_water)
            VALUES (?, ?, ?)
            ON CONFLICT(user_id, day)
            DO UPDATE SET logged_water = logged_water + excluded.logged_water
            RETURNING logged_water
        """, (user_id, today, amount))

        row = await cursor.fetchone()
        await cursor.close()
        await db.commit()

        return row[0]


async def add_food(user_id, calories):
    today = date.today().isoformat()

    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            INSERT INTO daily_stats (user_id, day, logged_calories)
            VALUES (?, ?, ?)
            ON CONFLICT(user_id, day)
            DO UPDATE SET logged_calories = logged_calories + excluded.logged_calories
        """, (user_id, today, calories))

        await db.commit()


async def add_workout(user_id, calories, minutes):
    today = date.today().isoformat()

    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute("""
            INSERT INTO daily_stats (
                user_id, day, burned_calories, workout_minutes
            )
            VALUES (?, ?, ?, ?)
            ON CONFLICT(user_id, day)
            DO UPDATE SET
                burned_calories = burned_calories + excluded.burned_calories,
                workout_minutes = workout_minutes + excluded.workout_minutes
            RETURNING workout_minutes
        """, (user_id, today, calories, minutes))

        row = await cursor.fetchone()
        await cursor.close()
        await db.commit()

        return row[0]


async def get_daily_stats(user_id):
    today = date.today().isoformat()

    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row

        cursor = await db.execute("""
            SELECT * FROM daily_stats
            WHERE user_id = ? AND day = ?
        """, (user_id, today))

        row = await cursor.fetchone()

        if row:
            return dict(row)

        return {
            "logged_water": 0,
            "logged_calories": 0,
            "burned_calories": 0,
            "workout_minutes": 0
        }


async def get_weekly_stats(user_id):
    today = date.today()
    start_date = today - timedelta(days=6)

    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row

        cursor = await db.execute("""
            SELECT day, logged_water, logged_calories, burned_calories
            FROM daily_stats
            WHERE user_id = ? AND day BETWEEN ? AND ?
            ORDER BY day
        """, (user_id, start_date.isoformat(), today.isoformat()))

        rows = await cursor.fetchall()

        return {row["day"]: dict(row) for row in rows}