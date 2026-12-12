"""Grade levels, level groups, detector colors, portraits and the fallback quiz."""

GRADE_LEVELS = ["Preschool", "Kindergarten"] + [f"Grade {n}" for n in range(1, 7)]

# Preschool covers Preschool + Kindergarten; Elementary covers Grades 1-6
LEVEL_GROUPS = ["Preschool", "Elementary"]

PRESCHOOL_GRADES = ["Preschool", "Kindergarten"]
ELEMENTARY_GRADES = [f"Grade {n}" for n in range(1, 7)]

PASSING_SCORE = 60


def level_group_for_grade(grade):
    return "Preschool" if grade in PRESCHOOL_GRADES else "Elementary"


# Colors the webcam detector recognizes. Used as a visual tag per student.
COLOR_PALETTE = [
    ("Red", "#E8493C"), ("Blue", "#3B7CB0"), ("Green", "#5DBB8E"), ("Yellow", "#F2C94C"),
    ("Purple", "#9B6FDE"), ("Orange", "#F2994A"), ("Teal", "#4DAEB0"), ("Pink", "#E8887A"),
    ("Brown", "#A97155"), ("Cyan", "#5BA9C4"), ("Lime", "#9ABF5C"), ("Magenta", "#C1558B"),
]

MALE_FACES = ["male1.png", "male2.png", "male3.png"]
FEMALE_FACES = ["female1.png", "female2.png", "female3.png"]

DEFAULT_QUESTIONS_FALLBACK = [
    {"text": "What is 1/2 + 1/4?", "options": ["3/4", "2/6", "1/6", "2/4"], "correct": 0},
    {"text": "Which fraction is the largest?", "options": ["1/8", "1/2", "1/4", "1/5"], "correct": 1},
    {"text": "True or False: 2/4 is the same as 1/2.", "options": ["True", "False", "Maybe", "Never"], "correct": 0},
    {"text": "If a pizza is cut into 8 equal slices and you eat 2, what fraction did you eat?",
     "options": ["2/6", "2/8", "8/2", "6/8"], "correct": 1},
]

# Sample data for the logged-out marketing homepage only.
HOME_WEEKLY_LEADERS = [
    {"name": "John Cabornay", "pts": 30, "init": "JC", "color": "#E8493C"},
    {"name": "Jade Felicidario", "pts": 29, "init": "JF", "color": "#4DAEB0"},
    {"name": "Rose Rama", "pts": 28, "init": "RR", "color": "#E8887A"},
]

NUM_QUESTION_CHOICES = [5, 10, 15, 20, 25]
SECONDS_CHOICES = [10, 15, 20, 30, 45, 60]
PER_TURN_CHOICES = [1, 2, 3, 4, 5]
# The same 12 animals, in the same order, as the game (StudentAnimal.gd). A student's animal is their
# position in the class list (sorted by name) modulo 12, so the dashboard and the game show the same one.
PLAYER_EMOJIS = [
    "\U0001F418",  # elephant
    "\U0001F992",  # giraffe
    "\U0001F435",  # monkey
    "\U0001F430",  # rabbit
    "\U0001F981",  # lion
    "\U0001F43C",  # panda
    "\U0001F42F",  # tiger
    "\U0001F438",  # frog
    "\U0001F428",  # koala
    "\U0001F427",  # penguin
    "\U0001F98A",  # fox
    "\U0001F437",  # pig
]