from datetime import date, timedelta
from io import BytesIO

from matplotlib.figure import Figure


def create_graphs(stats):
    today = date.today()
    days = [today - timedelta(days=i) for i in range(6, -1, -1)]

    labels = []
    water = []
    calories = []
    burned = []

    for day in days:
        data = stats.get(day.isoformat())
        label = day.strftime("%d.%m")

        if data is None:
            labels.append(label + "\n—")
            water.append(0)
            calories.append(0)
            burned.append(0)
        else:
            labels.append(label)
            water.append(data["logged_water"])
            calories.append(data["logged_calories"])
            burned.append(data["burned_calories"])

    fig = Figure(figsize=(9, 7), layout="constrained")
    ax1, ax2 = fig.subplots(2, 1)

    ax1.bar(labels, water, color="steelblue")
    ax1.set_title("Потребление воды за 7 дней")
    ax1.set_ylabel("Вода, мл")
    ax1.grid(axis="y", alpha=0.3)
    ax1.set_axisbelow(True)

    x = range(len(days))

    ax2.bar(
        [i - 0.2 for i in x], calories,
        width=0.4, label="Потреблено", color="seagreen"
    )

    ax2.bar(
        [i + 0.2 for i in x], burned,
        width=0.4, label="Сожжено", color="darkorange"
    )

    ax2.set_title("Потребление и расход калорий за 7 дней")
    ax2.set_ylabel("Калории, ккал")
    ax2.set_xticks(list(x), labels)
    ax2.grid(axis="y", alpha=0.3)
    ax2.set_axisbelow(True)
    ax2.legend()

    buffer = BytesIO()
    fig.savefig(buffer, format="png", dpi=150)

    return buffer.getvalue()