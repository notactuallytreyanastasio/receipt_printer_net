"""Run from the project root with .venv/bin/python -m examples.hello"""

from paperpal import Printer

printer = Printer()
printer.print("Image test", image="paperpal/static/moon.png")
