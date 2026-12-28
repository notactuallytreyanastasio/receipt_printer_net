import random

from paperpal import Printer

fortunes = [
    "Your next bug will be a missing comma.",
    "A tiny adventure is waiting outside.",
    "Someone is thinking of you right now.",
]
Printer().text(random.choice(fortunes), size=42)
