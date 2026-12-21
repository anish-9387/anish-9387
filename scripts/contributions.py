"""Draw the public GitHub calendar as a weekly line graph, using only Python's standard library."""

import re
from collections import defaultdict
from datetime import date, timedelta
from html.parser import HTMLParser
from pathlib import Path
from urllib.request import Request, urlopen

USERNAME = "anish-9387"
OUTPUT = Path(__file__).resolve().parents[1] / "assets" / "contributions.svg"


class Calendar(HTMLParser):
    """GitHub serves the dates in table cells and the counts in linked tooltips."""

    def __init__(self):
        super().__init__()
        self.dates = {}
        self.counts = {}
        self.tooltip = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "td" and "data-date" in attrs:
            self.dates[attrs["id"]] = date.fromisoformat(attrs["data-date"])
        elif tag == "tool-tip":
            self.tooltip = attrs.get("for")

    def handle_data(self, data):
        if self.tooltip:
            match = re.match(r"(No|[\d,]+) contributions?\b", data.strip())
            if match:
                value = match[1].replace(",", "")
                self.counts[self.tooltip] = 0 if value == "No" else int(value)

    def handle_endtag(self, tag):
        if tag == "tool-tip":
            self.tooltip = None


def read_calendar(html):
    calendar = Calendar()
    calendar.feed(html)
    days = {day: calendar.counts[key] for key, day in calendar.dates.items()}
    # Never replace a good image with a partial response or a login/error page.
    if not 365 <= len(days) <= 372 or (max(days) - min(days)).days != len(days) - 1:
        raise ValueError("Expected a full year of consecutive dates from GitHub")
    total = re.search(r"([\d,]+)\s+contributions?\s+in the last year", html)
    if not total or sum(days.values()) != int(total[1].replace(",", "")):
        raise ValueError("Daily counts do not match GitHub's contribution total")
    return days


def draw(days):
    # Match the Sunday columns on GitHub, including the partial current week.
    weeks = defaultdict(int)
    for day in sorted(days):
        sunday = day - timedelta(days=(day.weekday() + 1) % 7)
        weeks[sunday] += days[day]

    first, last = min(days), max(days)
    period = f"{first:%d %b %Y} – {last:%d %b %Y}"
    total = sum(days.values())
    peak = max(weeks.values())
    unit = 5 if peak > 20 else 1
    step = max(1, (peak + 4 * unit - 1) // (4 * unit)) * unit
    grid = []
    for i in range(5):
        y = 216 - 32 * i
        grid.append(f'<path d="M60 {y}H962"/><text x="46" y="{y+5}" text-anchor="end">{i*step}</text>')

    points, labels = [], []
    for i, (week, count) in enumerate(weeks.items()):
        x = round(60 + i * 902 / (len(weeks) - 1))
        y = 216 - round(32 * count / step)
        points.append(f"{x},{y}")
        if week.day <= 7 and 76 < x < 951:
            labels.append(f'<text x="{x}" y="248">{week:%b}</text>')

    line = " ".join(points)
    latest_y = y
    indent = "\n    "
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="270" viewBox="0 0 1000 270" role="img" aria-labelledby="title">
  <title id="title">{USERNAME} · {total:,} contributions by week · {period}</title>
  <style>
    text {{ font-family: "Segoe UI", Helvetica, Arial, sans-serif; font-size: 17px; stroke: none; fill: #a6bbd0 }}
    #total {{ font-size: 25px; font-weight: 600; fill: #f0f6fc }}
    #period {{ font-size: 18px }}
    @media (max-width: 560px) {{
      text {{ font-size: 27px }}
      #total {{ font-size: 32px }}
      #period {{ font-size: 30px }}
    }}
  </style>
  <defs>
    <linearGradient id="area" x1="0" y1="88" x2="0" y2="216" gradientUnits="userSpaceOnUse">
      <stop stop-color="#55d8c1" stop-opacity=".32"/>
      <stop offset="1" stop-color="#55d8c1" stop-opacity=".03"/>
    </linearGradient>
  </defs>
  <rect width="1000" height="270" rx="14" fill="#0d1624"/>
  <text id="total" x="30" y="47">{total:,} contributions</text>
  <text id="period" x="962" y="46" text-anchor="end">{period}</text>
  <g stroke="#293b50">
    {indent.join(grid)}
  </g>
  <g text-anchor="middle">{"".join(labels)}</g>
  <polygon points="60,216 {line} 962,216" fill="url(#area)"/>
  <polyline points="{line}" fill="none" stroke="#69e1cd" stroke-width="3" stroke-linejoin="round"/>
  <circle cx="962" cy="{latest_y}" r="10" fill="#69e1cd" opacity=".18"/>
  <circle cx="962" cy="{latest_y}" r="5" fill="#69e1cd"/>
</svg>
'''


if __name__ == "__main__":
    request = Request(f"https://github.com/users/{USERNAME}/contributions",
                      headers={"Accept-Language": "en", "User-Agent": "GitHub-profile-calendar"})
    with urlopen(request, timeout=30) as response:
        days = read_calendar(response.read().decode("utf-8"))
    OUTPUT.write_text(draw(days), encoding="utf-8", newline="\n")
