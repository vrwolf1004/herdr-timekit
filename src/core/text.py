"""화면 문자열 계산의 순수 부분: 칸 수 세기, 줄 맞추기, 단축키 색칠. 그리기와 출력은 extend 가 맡는다."""

import re
import unicodedata


def display_width(text):
    """터미널에서 차지하는 칸 수. 한글과 전각 문자는 두 칸으로 세고, 색 코드는 세지 않는다."""
    text = re.sub(r"\x1b\[[0-9;]*m", "", text)
    return sum(2 if unicodedata.east_asian_width(char) in ("W", "F") else 1 for char in text)


def dim_keys(text):
    """줄마다 첫 [ 부터 끝까지, 단축키 안내를 회색으로 한다."""
    lines = []
    for line in text.split("\n"):
        index = line.find("[")
        lines.append(line if index < 0 else line[:index] + "\x1b[2m" + line[index:] + "\x1b[0m")
    return "\n".join(lines)


def pad_to(text, width):
    return text + " " * max(0, width - display_width(text))


def panel_row(text):
    """패널 한 줄. 양쪽 테두리 사이를 PANEL_INNER 칸으로 맞춘다."""
    return "│ " + pad_to(text, PANEL_INNER - 1) + "│"


def center(text, width):
    space = width - display_width(text)
    left = space // 2
    return " " * left + text + " " * (space - left)


PANEL_INNER = 46
