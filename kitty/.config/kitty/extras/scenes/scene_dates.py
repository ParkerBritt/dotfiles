# Which scene plays on which days
from datetime import date, timedelta

# This one moves every year: (month, day)
LUNAR_NEW_YEAR = {
    2027: (2, 6),
    2028: (1, 26),
    2029: (2, 13),
    2030: (2, 3),
    2031: (1, 23),
    2032: (2, 11),
    2033: (1, 31),
    2034: (2, 19),
    2035: (2, 8),
    2036: (1, 28),
}


# The scene, named after its file in designs/, with its first and last day. Where two overlap, the upper one plays
def schedule(year):
    def day(month, number):
        return date(year, month, number)

    # The day itself wins over Lunar New Year, the week before it doesn't
    yield "valentines", day(2, 14), day(2, 14)
    if year in LUNAR_NEW_YEAR:
        new_year = day(*LUNAR_NEW_YEAR[year])
        yield "lunar_new_year", new_year, new_year + timedelta(days=14)

    yield "new_year", day(1, 1), day(1, 5)
    yield "penguins", day(1, 18), day(1, 21)
    yield "fireplace", day(1, 6), day(1, 31)
    yield "valentines", day(2, 7), day(2, 13)
    yield "birthday", day(3, 6), day(3, 6)
    yield "march", day(3, 1), day(3, 31)
    yield "spring", day(4, 1), day(4, 30)
    yield "pride", day(6, 1), day(6, 1)
    yield "pride", day(6, 22), day(6, 28)
    yield "july", day(7, 1), day(7, 31)
    yield "campfire", day(8, 1), day(8, 31)
    yield "halloween", day(10, 1), day(10, 31)
    yield "fox", day(11, 1), day(11, 30)
    yield "christmas", day(12, 1), day(12, 30)
    yield "new_year", day(12, 31), day(12, 31)


def scene_on(today):
    return next((scene for scene, first, last in schedule(today.year) if first <= today <= last), None)
