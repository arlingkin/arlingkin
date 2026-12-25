"""Render the terminal GIF and refresh the project tables from public repo data.

Input: GitHub REST API (optional GITHUB_TOKEN). Output: GIF at argv[1], plus the
table between the PROJECTS markers in README.md and Indonesia.md.
Requires Pillow and the DejaVu Sans Mono font (python3-pil, fonts-dejavu).
"""
import html
import json
import os
import sys
import time
import urllib.request
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

OWNER = os.environ.get("GITHUB_REPOSITORY_OWNER", "arlingkin")
FONT_DIR = "/usr/share/fonts/truetype/dejavu/"
WIDTH, LINE_HEIGHT, MAX_REPOS = 800, 30, 20
BG, BAR, TEXT, LIME, CYAN, BLUE = "#071433", "#0f2150", "#e6edf7", "#d9ff59", "#8ee8ff", "#78a6ff"
FETCH_ATTEMPTS = 3
DOT = "\0dot"
LANGUAGE_COLORS = {
    "HTML": "#e34c26", "JavaScript": "#f1e05a", "Kotlin": "#a97bff", "Rust": "#dea584",
    "CSS": "#8a63d2", "Python": "#3572a5", "Java": "#b07219",
}
# Hand-written (English, Indonesian) text; other repos use their GitHub description.
DESCRIPTIONS = {
    "mdstudio": ("Markdown interpreter, editor and previewer with Drive sync", "Interpreter, editor, dan previewer Markdown dengan sinkron Drive"),
    "Lontar": ("Indonesian-language programming language with Rust-like syntax", "Bahasa pemrograman berbahasa Indonesia dengan sintaks mirip Rust"),
    "about": ("My personal site: learning to code without AI", "Situs pribadi saya: belajar ngoding tanpa AI"),
    "Webmap": ("Lightweight live world monitor on one map", "Pantauan dunia ringan dan langsung di satu peta"),
    "DT": ("Trading dashboard for market information", "Dashboard trading untuk informasi pasar"),
    "dalim": ("Android app that limits data usage", "Aplikasi Android pembatas kuota data"),
    "androidapp": ("Building a full Android APK", "Latihan membuat APK Android utuh"),
    "Snake-game": ("Modern take on the classic retro Snake", "Snake retro klasik dengan sentuhan modern"),
    "snake-matrix": ("Retro Snake with a hacker style", "Snake retro bergaya hacker"),
    "prompting": ("Prompts for working with AI", "Kumpulan prompt untuk AI"),
    "masak": ("Cooking guide", "Panduan memasak"),
}

def last_activity(repo):
    """Latest of code push and repo update, as an ISO 8601 string."""
    return max(repo["pushed_at"] or "", repo["updated_at"] or "")


def fetch_repos():
    """Return public repos, latest activity first, without forks and the profile repo."""
    url = f"https://api.github.com/users/{OWNER}/repos?per_page=100&type=owner"
    headers = {"Accept": "application/vnd.github+json", "User-Agent": OWNER}
    if os.environ.get("GITHUB_TOKEN"):
        headers["Authorization"] = f"Bearer {os.environ['GITHUB_TOKEN']}"
    for attempt in range(1, FETCH_ATTEMPTS + 1):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=30) as res:
                repos = json.load(res)
            break
        except OSError as error:
            # The last failure must fail the job, so published files stay as they are.
            if attempt == FETCH_ATTEMPTS:
                raise RuntimeError(f"Cannot list repos of {OWNER}: {error}") from error
            time.sleep(5 * attempt)
    shown = [r for r in repos if not r["fork"] and not r["private"] and r["name"].lower() != OWNER.lower()]
    return sorted(shown, key=last_activity, reverse=True)


def project_table(repos, lang):
    """Build the Markdown table; lang is 0 for English and 1 for Indonesian."""
    head = [("Project", "Proyek"), ("What it is", "Deskripsi"), ("Stack", "Stack"), ("Last activity", "Aktivitas terakhir"), ("Demo", "Demo")]
    rows = ["| " + " | ".join(h[lang] for h in head) + " |", "| :-- | :-- | :-: | :-: | :-: |"]
    for repo in repos:
        name = repo["name"]
        text = DESCRIPTIONS.get(name, (repo["description"],) * 2)[lang] or "-"
        # Descriptions are free text: keep them from breaking the table or adding HTML.
        text = html.escape(" ".join(text.split()), quote=False).replace("|", "&#124;")
        homepage = (repo["homepage"] or "").strip()
        demo = f"[{('Open', 'Buka')[lang]}]({homepage})" if homepage.startswith("https://") and " " not in homepage and ")" not in homepage else "-"
        stack = f"`{repo['language'] or 'Markdown'}`"
        rows.append(f"| [**{name}**]({repo['html_url']}) | {text} | {stack} | {last_activity(repo)[:10]} | {demo} |")
    return "\n".join(rows)


def update_readmes(repos):
    """Replace the text between the PROJECTS markers; fail if a marker is missing."""
    start, end = "<!-- PROJECTS:START -->", "<!-- PROJECTS:END -->"
    for lang, name in enumerate(("README.md", "Indonesia.md")):
        path = Path(name)
        before, found_start, rest = path.read_text(encoding="utf-8").partition(start)
        _, found_end, after = rest.partition(end)
        if not (found_start and found_end):
            raise RuntimeError(f"PROJECTS markers missing in {name}")
        path.write_text(f"{before}{start}\n\n{project_table(repos, lang)}\n\n{end}{after}", encoding="utf-8")


def summarize(repos):
    """Return (total stars, [(language, repo count)] with the most used first)."""
    counts = Counter(r["language"] for r in repos if r["language"])
    return sum(r["stargazers_count"] for r in repos), counts.most_common(5)


def render(repos, path):
    """Draw the typing animation and save it as a looping GIF."""
    font = ImageFont.truetype(FONT_DIR + "DejaVuSansMono.ttf", 17)
    bold = ImageFont.truetype(FONT_DIR + "DejaVuSansMono-Bold.ttf", 17)
    listed = repos[:MAX_REPOS]
    stars, languages = summarize(repos)
    # Fixed lines: 3 commands, intro, table head, totals, 5 languages, prompt.
    height = 76 + LINE_HEIGHT * (len(listed) + len(languages) + 8)
    frames, durations, done = [], [], []

    def frame(current, duration):
        image = Image.new("RGB", (WIDTH, height), BG)
        draw = ImageDraw.Draw(image)
        draw.rectangle((0, 0, WIDTH, 40), fill=BAR)
        for i, color in enumerate(("#ff5f56", "#ffbd2e", "#27c93f")):
            draw.ellipse((16 + i * 24, 13, 30 + i * 24, 27), fill=color)
        draw.text((WIDTH // 2, 20), f"{OWNER}@github: ~", font=font, fill=BLUE, anchor="mm")
        y = 58
        for segments in done + [current]:
            x = 24
            for text, color, face in segments:
                if text == DOT:
                    draw.ellipse((x, y + 5, x + 11, y + 16), fill=color)
                    x += 22
                    continue
                draw.text((x, y), text, font=face, fill=color)
                x += draw.textlength(text, font=face)
            y += LINE_HEIGHT
        draw.rectangle((x + 3, y - LINE_HEIGHT + 1, x + 12, y - LINE_HEIGHT + 20), fill=LIME)
        frames.append(image)
        durations.append(duration)

    def type_command(command):
        for end in range(0, len(command) + 1, 3):
            frame([("$ ", LIME, bold), (command[:end], TEXT, font)], 70)
        done.append([("$ ", LIME, bold), (command, TEXT, font)])

    def output(segments, duration=160):
        frame(segments, duration)
        done.append(segments)

    type_command("whoami")
    output([("Arlingga · web dev · vibe code with human sense", CYAN, font)])
    type_command("ls ~/projects --sort=last-activity")
    output([(f"  {'NAME':<24}{'LANGUAGE':<14}{'STARS':<8}LAST ACTIVITY", CYAN, bold)])
    for repo in listed:
        output([
            (DOT, LANGUAGE_COLORS.get(repo["language"], TEXT), font),
            (f"{repo['name'][:22]:<24}", BLUE, bold),
            (f"{(repo['language'] or '-')[:12]:<14}{repo['stargazers_count']:<8}{last_activity(repo)[:10]}", TEXT, font),
        ])
    type_command("stats --languages")
    hidden = len(repos) - len(listed)
    extra = f" (+{hidden} not listed)" if hidden else ""
    output([(f"{len(repos)} public repos · {stars} stars{extra}", TEXT, font)])
    most = languages[0][1] if languages else 1
    for name, count in languages:
        output([(f"{name[:12]:<14}", TEXT, font), ("■" * round(24 * count / most), LANGUAGE_COLORS.get(name, LIME), font), (f" {count}", CYAN, font)])
    output([(f"synced {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC", BLUE, font)])
    frame([("$ ", LIME, bold)], 5000)
    frames[0].save(path, save_all=True, append_images=frames[1:], duration=durations, loop=0, optimize=True)


if __name__ == "__main__":
    repositories = fetch_repos()
    render(repositories, sys.argv[1])
    update_readmes(repositories)
