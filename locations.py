"""Ordered locations and specific Wikimedia Commons file IDs, not generic scenery."""

from dataclasses import dataclass

from art import text


@dataclass(frozen=True)
class Location:
    name: str
    english: str
    subject: str
    pages: tuple[int, ...]
    weather: str


def place(hu, en, subject="", pages=(), weather="glow"):
    return Location(text(hu, en), en, subject, pages, weather)


YEARS = (
    (
        place("Abszol út", "Diagon Alley", text("Díszlet · Abszol út", "Set · Diagon Alley"),
              (112390941, 102041066, 101872015, 101872017)),
        place("Edevis tükre", "Mirror of Erised", text("Kellék · Edevis tükre", "Prop · Mirror of Erised"),
              (32242692, 30481812, 30481810, 101014689)),
    ),
    (
        place("Tiltott Rengeteg", "Forbidden Forest", text("Forgatási hely · Black Park", "Filming site · Black Park"),
              (15778130, 73009085, 105389168), "mist"),
        place("Kviddicspálya", "Quidditch Pitch", text("Stúdió · Kviddicstorony", "Studio · Quidditch tower"),
              (30482549, 30482046)),
        place("Titkok Kamrája", "Chamber of Secrets", text("Díszlet · A kamra ajtaja", "Set · Chamber door"),
              (32242758, 112390996, 112390979, 32242747), "mist"),
    ),
    (
        place("Roxfort Expressz", "Hogwarts Express", text("Filmes mozdony · Olton Hall", "Film locomotive · Olton Hall"),
              (172413288, 8634321, 11124154, 8703489, 9951821, 32079120), "mist"),
        place("Roxmorts", "Hogsmeade Village", text("Makett · Roxmorts", "Scale model · Hogsmeade"),
              (32242741, 32242728, 32242740, 32242731), "snow"),
        place("Szellemszállás", "Shrieking Shack", weather="snow"),
    ),
    (
        place("Kviddics Világkupa", "Quidditch World Cup", text("Forgatási hely · Seven Sisters", "Filming site · Seven Sisters"),
              (9430570, 41598963, 55299269, 56713886)),
        place("Trimágus Tusa", "Triwizard Tournament", text("Kellék · A Tűz Serlege", "Prop · Goblet of Fire"),
              (23360565,), "mist"),
        place("Temető", "Graveyard", text("Díszlet · A Denem család sírja", "Set · Riddle family grave"),
              (101034927, 32242662, 32242660, 141640282), "rain"),
    ),
    (
        place("Azkaban", "Azkaban", weather="rain"),
        place("Jóslatok Terme", "Hall of Prophecy"),
        place("Mágiaügyi Minisztérium", "Ministry of Magic", text("Díszlet · Minisztérium", "Set · Ministry of Magic"),
              (101146693, 101146689, 32242669, 101146700, 101146706, 101146712)),
    ),
    (
        place("Zsebpiszok köz", "Knockturn Alley", weather="rain"),
        place("Az Odú", "The Burrow", text("Díszlet · Az Odú", "Set · The Burrow"),
              (32242675, 32242672, 112390972)),
        place("Csillagvizsgáló torony", "Astronomy Tower"),
    ),
    (
        place("Godric's Hollow", "Godric's Hollow", text("Díszlet · A Potter-ház", "Set · Potter cottage"),
              (103455290, 32242659, 28010539), "snow"),
        place("Gringotts", "Gringotts", text("Díszlet · Gringotts bank", "Set · Gringotts Bank"),
              (105370797, 105370795, 105370799, 28002005, 32242719)),
        place("Szükség Szobája", "Room of Requirement"),
        place("Roxfort kastélya", "Hogwarts Castle", text("Makett · Roxfort kastélya", "Scale model · Hogwarts Castle"),
              (32242636, 32242638, 32242642, 32242640, 112390939, 137156423), "rain"),
    ),
)

PLACES = tuple(location for year in YEARS for location in year)


def position(index):
    """Convert the flat, zero-based index to (year, card), also zero-based."""
    for number, year in enumerate(YEARS):
        if 0 <= index < len(year):
            return number, index
        index -= len(year)
    raise IndexError(index)


def first(year):
    return sum(len(cards) for cards in YEARS[:year])
