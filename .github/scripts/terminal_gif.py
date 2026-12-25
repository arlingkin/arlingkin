"""Render an animated terminal GIF listing the owner's latest public repos.

Input: GitHub REST API (optional GITHUB_TOKEN). Output: path given as argv[1].
Requires Pillow and the DejaVu Sans Mono font (python3-pil, fonts-dejavu).
"""
import json
import os
import sys
import urllib.request

from PIL import Image, ImageDraw, ImageFont

OWNER = os.environ.get("GITHUB_REPOSITORY_OWNER", "arlingkin")
FONT_DIR = "/usr/share/fonts/truetype/dejavu/"
WIDTH, HEIGHT, LINE_HEIGHT, MAX_REPOS = 800, 360, 30, 6
BG, BAR, TEXT, LIME, CYAN, BLUE = "#071433", "#0f2150", "#e6edf7", "#d9ff59", "#8ee8ff", "#78a6ff"


def fetch_repos():
    """Return the newest-pushed public repos, without forks and the profile repo."""
    url = f"https://api.github.com/users/{OWNER}/repos?per_page=100&sort=pushed&type=owner"
    headers = {"Accept": "application/vnd.github+json", "User-Agent": OWNER}
    if os.environ.get("GITHUB_TOKEN"):
        headers["Authorization"] = f"Bearer {os.environ['GITHUB_TOKEN']}"
    # Any failure must fail the job, so the previously published GIF stays in place.
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=30) as res:
        repos = json.load(res)
    shown = [r for r in repos if not r["fork"] and not r["private"] and r["name"].lower() != OWNER.lower()]
    return shown[:MAX_REPOS]


def render(repos, path):
    """Draw the typing animation and save it as a looping GIF."""
    font = ImageFont.truetype(FONT_DIR + "DejaVuSansMono.ttf", 18)
    bold = ImageFont.truetype(FONT_DIR + "DejaVuSansMono-Bold.ttf", 18)
    frames, durations, done = [], [], []

    def frame(current, duration):
        image = Image.new("RGB", (WIDTH, HEIGHT), BG)
        draw = ImageDraw.Draw(image)
        draw.rectangle((0, 0, WIDTH, 40), fill=BAR)
        for i, color in enumerate(("#ff5f56", "#ffbd2e", "#27c93f")):
            draw.ellipse((16 + i * 24, 13, 30 + i * 24, 27), fill=color)
        draw.text((WIDTH // 2, 20), f"{OWNER}@github: ~", font=font, fill=BLUE, anchor="mm")
        y = 58
        for segments in done + [current]:
            x = 24
            for text, color, face in segments:
                draw.text((x, y), text, font=face, fill=color)
                x += draw.textlength(text, font=face)
            y += LINE_HEIGHT
        draw.rectangle((x + 3, y - LINE_HEIGHT + 2, x + 13, y - LINE_HEIGHT + 21), fill=LIME)
        frames.append(image)
        durations.append(duration)

    def type_command(command):
        for end in range(0, len(command) + 1, 2):
            frame([("$ ", LIME, bold), (command[:end], TEXT, font)], 70)
        done.append([("$ ", LIME, bold), (command, TEXT, font)])

    type_command("whoami")
    done.append([("Arlingga · web dev · vibe code with human sense", CYAN, font)])
    type_command("ls ~/projects --sort=latest")
    for repo in repos:
        line = [(f"{repo['name'][:22]:<24}", BLUE, bold), (repo["language"] or "Markdown", TEXT, font)]
        frame(line, 260)
        done.append(line)
    frame([("$ ", LIME, bold)], 3500)
    frames[0].save(path, save_all=True, append_images=frames[1:], duration=durations, loop=0, optimize=True)


if __name__ == "__main__":
    render(fetch_repos(), sys.argv[1])
