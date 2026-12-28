"""Send through the locally running, paired Paperpal app."""

from urllib.request import Request, urlopen

from paperpal import render
from paperpal.printout import png

note = render("Greetings from Python!")
request = Request(
    "http://127.0.0.1:8765/send",
    data=png(note),
    headers={"X-Paperpal": "1", "Content-Type": "image/png"},
)
with urlopen(request, timeout=15) as response:
    print("Sent to your pal!")
