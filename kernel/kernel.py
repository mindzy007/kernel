"""kernel - Windows 11 debloat & optimize tool. Build with build-installer.bat or build-portable.bat."""
import weakref
import base64
import ctypes
from ctypes import wintypes
import html
import json
import math
import os
import queue
import hashlib
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from urllib.parse import urlsplit

from PySide6.QtCore import (
    Property, QAbstractAnimation, QEasingCurve, QEvent, QObject, QParallelAnimationGroup, QPoint, QPointF, QVariantAnimation,
    QPropertyAnimation, QRect, QRectF, Qt, QTimer, QUrl, Signal, QSize, QSizeF, QLocale, QTime,
)
from PySide6.QtGui import (
    QBrush, QColor, QCursor, QDesktopServices, QFont, QFontDatabase, QGradient, QFontMetrics, QFontMetricsF, QIcon, QTransform, QImage, QLinearGradient,
    QKeySequence, QPainter, QPainterPath, QPainterPathStroker, QPen, QPixmap, QPolygonF, QRadialGradient, QRegion, QTextBlockFormat,
    QTextCharFormat, QTextCursor,
)
from PySide6.QtWidgets import (
    QAbstractButton, QApplication, QButtonGroup, QFileDialog, QFrame, QGraphicsBlurEffect, QGraphicsDropShadowEffect, QGraphicsEffect,
    QAbstractScrollArea, QGraphicsOpacityEffect, QLayout,
    QComboBox, QGridLayout, QGraphicsPixmapItem, QGraphicsScene, QHBoxLayout, QLabel, QLineEdit,
    QPlainTextEdit, QPushButton, QScrollArea, QSlider, QTextEdit, QStackedWidget, QStyle, QStyledItemDelegate, QSizePolicy,
    QVBoxLayout, QWidget,
)
from shiboken6 import isValid

sys.dont_write_bytecode = True
import apps
import display_controls
import specs
from version import VERSION
UPDATE_REPO = "mindzy007/kernel"
from jobs import ACTIVE, Job, JobManager
from tweaks import TASKS, ONE_SHOT, IRREVERSIBLE, ALWAYS_APPLY, HEADER_MARK, is_active, revert_tweak, stop_running_tools, use_log

ISSUES_URL = f"https://github.com/{UPDATE_REPO}/issues/new"
DONATE_URL = "https://ko-fi.com/mindzy"
GITHUB_USER = UPDATE_REPO.split("/")[0]
GITHUB_URL = f"https://github.com/{GITHUB_USER}"
SPONSORS_URL = f"https://github.com/sponsors/{GITHUB_USER}"


def whats_new_arg():
    if "--whats-new" not in sys.argv:
        return None
    at = sys.argv.index("--whats-new") + 1
    value = sys.argv[at] if at < len(sys.argv) else ""
    return "" if value.startswith("--") else value


WHATS_NEW = whats_new_arg()


def release_notes(allow_latest):
    import urllib.request
    from urllib.parse import quote
    headers = {"User-Agent": "Kernel-Updater", "Accept": "application/vnd.github+json"}
    base = f"https://api.github.com/repos/{UPDATE_REPO}/releases"
    urls = [f"{base}/tags/{quote(tag)}" for tag in (f"v{VERSION}", str(VERSION))]
    if allow_latest:
        urls.append(f"{base}/latest")
    for url in urls:
        try:
            with apps._open(urllib.request.Request(url, headers=headers), 8) as r:
                return str(json.loads(r.read().decode("utf-8")).get("body") or "").strip()
        except Exception:
            continue
    return None
BUG_HINT = "A free GitHub account is needed to submit."
SIDEBAR_BG = "#080808"
BG, BORDER, TEXT, MUTED = "#0b0b0b", "#1a1a1a", "#ffffff", "#7a7a7a"
ROW_ACTION_BUTTON_WIDTH = 96
PROGRESS_STYLE = "inset"
CUSTOM_TITLEBAR = True
TITLEBAR_H, CAPTION_W, TITLEBAR_SOFT, SOFT_HOLD, SIDE_FADE = 40, 46 * 3, 2, 0, 56
TINT = 140
BAND = 2
CACHE_MARGIN = 120
BAR_TRACK_COLOR = "#1e1e22"
UI_SCALES = ((0.9, "90%"), (1.0, "100%"), (1.1, "110%"), (1.25, "125%"), (1.5, "150%"))
UI_SCALE = 1.0

QSS = f"""
* {{ font-family: 'Segoe UI Variable Text', 'Segoe UI'; color: {TEXT}; }}
QWidget#window, QWidget#content {{ background: {BG}; }}
QScrollArea {{ border: none; background: {BG}; }}
QLabel {{ background: transparent; }}
#muted {{ color: {MUTED}; font-size: 13px; }}
#h1 {{ font-size: 22px; font-weight: 500; }}
#title {{ font-size: 30px; font-weight: 500; padding-left: 13px; }}
#section {{ color: {MUTED}; font-size: 13px; padding-left: 13px; }}
#sidebar {{ background: {SIDEBAR_BG}; border: none; }}
#footer {{ background: {BG}; border-top: 1px solid {BORDER}; }}
QLineEdit#search {{ background: #141414; border: 1px solid #1a1a1a; border-radius: 12px;
                   padding: 13px 16px; font-size: 15px; selection-background-color: #444444; }}
QLineEdit#search:focus {{ border-color: #4a4a4a; }}
#row {{ background: transparent; border: none; border-radius: 14px; }}
QPlainTextEdit, QTextEdit#logView {{ background: transparent; border: 1px solid transparent; padding: 12px;
                 font-family: 'Cascadia Mono', Consolas; font-size: 13px; color: #bdbdbd; }}
QTextEdit#logView {{ padding: 10px; selection-background-color: #4a4a4a; selection-color: #ffffff; }}
#metric {{ background: transparent; border: none; }}
#metricValue {{ font-size: 22px; font-weight: 500; }}
#attention {{ background: transparent; border: none; }}
QScrollBar:vertical {{ background: transparent; width: 12px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: #1f1f1f; border-radius: 3px; min-height: 40px; margin: 0 3px; }}
QScrollBar::handle:vertical:hover {{ background: #2e2e2e; }}
QScrollBar::handle:vertical:pressed {{ background: #3b3b3b; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
QComboBox {{ background: transparent; border: none; padding: 10px 4px 10px 18px;
            font-size: 15px; }}
QComboBox::drop-down {{ border: none; width: 34px; subcontrol-origin: padding; subcontrol-position: center right; }}
QComboBox::down-arrow {{ image: none; width: 0; height: 0; }}
QComboBox QAbstractItemView {{ background: transparent; border: none; padding: 10px; outline: none; }}
"""

TWEAKS, APPS, GAMING, STORAGE, SPECS, ACTIVITY, SETTINGS = range(7)
GLYPH = {"storage": "\uEDA2", "tweaks": "\uE9E9", "apps": "\uF0E2", "gaming": "\uE7FC", "specs": "\uE770", "downloads": "\uE896", "activity": "\uE9D9",
         "settings": "\uE713"}


NAV_ICON_NAMES = {GLYPH[k]: k for k in ("storage", "tweaks", "apps", "gaming", "specs", "activity", "settings")}


NAV_FILLED = {
    "settings": ["M20.1 9.22006C18.29 9.22006 17.55 7.94006 18.45 6.37006C18.97 5.46006 18.66 4.30006 17.75 3.78006L16.02 2.79006C15.23 2.32006 14.21 2.60006 13.74 3.39006L13.63 3.58006C12.73 5.15006 11.25 5.15006 10.34 3.58006L10.23 3.39006C9.78 2.60006 8.76 2.32006 7.97 2.79006L6.24 3.78006C5.33 4.30006 5.02 5.47006 5.54 6.38006C6.45 7.94006 5.71 9.22006 3.9 9.22006C2.86 9.22006 2 10.0701 2 11.1201V12.8801C2 13.9201 2.85 14.7801 3.9 14.7801C5.71 14.7801 6.45 16.0601 5.54 17.6301C5.02 18.5401 5.33 19.7001 6.24 20.2201L7.97 21.2101C8.76 21.6801 9.78 21.4001 10.25 20.6101L10.36 20.4201C11.26 18.8501 12.74 18.8501 13.65 20.4201L13.76 20.6101C14.23 21.4001 15.25 21.6801 16.04 21.2101L17.77 20.2201C18.68 19.7001 18.99 18.5301 18.47 17.6301C17.56 16.0601 18.3 14.7801 20.11 14.7801C21.15 14.7801 22.01 13.9301 22.01 12.8801V11.1201C22 10.0801 21.15 9.22006 20.1 9.22006ZM12 15.2501C10.21 15.2501 8.75 13.7901 8.75 12.0001C8.75 10.2101 10.21 8.75006 12 8.75006C13.79 8.75006 15.25 10.2101 15.25 12.0001C15.25 13.7901 13.79 15.2501 12 15.2501Z"],
    "gaming": ["M16.65 5.72H7.35C4.4 5.72 2 8.12 2 11.07V16.65C2 19.6 4.4 22 7.35 22H16.65C19.6 22 22 19.6 22 16.65V11.07C22 8.12 19.6 5.72 16.65 5.72ZM14.5 12.02C14.5 11.47 14.95 11.02 15.5 11.02C16.05 11.02 16.5 11.47 16.5 12.02C16.5 12.57 16.05 13.03 15.5 13.03C14.95 13.03 14.5 12.59 14.5 12.04V12.02ZM10.13 16.07C9.98 16.22 9.79 16.29 9.6 16.29C9.41 16.29 9.22 16.22 9.07 16.07L8.04 15.04L7.05 16.03C6.9 16.18 6.71 16.25 6.52 16.25C6.33 16.25 6.14 16.18 5.99 16.03C5.7 15.74 5.7 15.26 5.99 14.97L6.98 13.98L6.02 13.02C5.73 12.73 5.73 12.25 6.02 11.96C6.31 11.67 6.79 11.67 7.08 11.96L8.04 12.92L9.03 11.93C9.32 11.64 9.8 11.64 10.09 11.93C10.38 12.22 10.38 12.7 10.09 12.99L9.1 13.98L10.13 15.01C10.42 15.3 10.42 15.78 10.13 16.07ZM13.54 15C12.99 15 12.53 14.55 12.53 14C12.53 13.45 12.97 13 13.52 13H13.54C14.09 13 14.54 13.45 14.54 14C14.54 14.55 14.1 15 13.54 15ZM15.5 16.97C14.95 16.97 14.5 16.53 14.5 15.98V15.96C14.5 15.41 14.95 14.96 15.5 14.96C16.05 14.96 16.5 15.41 16.5 15.96C16.5 16.51 16.06 16.97 15.5 16.97ZM17.48 15C16.93 15 16.47 14.55 16.47 14C16.47 13.45 16.91 13 17.46 13H17.48C18.03 13 18.48 13.45 18.48 14C18.48 14.55 18.04 15 17.48 15Z", "M13.64 2.71L13.63 3.65C13.62 4.53 12.89 5.26 12 5.26C11.85 5.26 11.76 5.36 11.76 5.49C11.76 5.62 11.86 5.72 11.99 5.72H10.38C10.37 5.65 10.36 5.57 10.36 5.49C10.36 4.59 11.09 3.86 11.98 3.86C12.13 3.86 12.23 3.76 12.23 3.63L12.24 2.69C12.25 2.31 12.56 2 12.94 2H12.95C13.34 2 13.64 2.32 13.64 2.71Z"],
    "apps": ["M18.6699 2H16.7699C14.5899 2 13.4399 3.15 13.4399 5.33V7.23C13.4399 9.41 14.5899 10.56 16.7699 10.56H18.6699C20.8499 10.56 21.9999 9.41 21.9999 7.23V5.33C21.9999 3.15 20.8499 2 18.6699 2Z", "M7.24 13.4301H5.34C3.15 13.4301 2 14.5801 2 16.7601V18.6601C2 20.8501 3.15 22.0001 5.33 22.0001H7.23C9.41 22.0001 10.56 20.8501 10.56 18.6701V16.7701C10.57 14.5801 9.42 13.4301 7.24 13.4301Z", "M6.29 10.58C8.6593 10.58 10.58 8.6593 10.58 6.29C10.58 3.9207 8.6593 2 6.29 2C3.9207 2 2 3.9207 2 6.29C2 8.6593 3.9207 10.58 6.29 10.58Z", "M17.7099 22C20.0792 22 21.9999 20.0793 21.9999 17.71C21.9999 15.3407 20.0792 13.42 17.7099 13.42C15.3406 13.42 13.4199 15.3407 13.4199 17.71C13.4199 20.0793 15.3406 22 17.7099 22Z"],
    "storage": ["M17 2H8C5.79 2 4 3.79 4 6V13.25C4 13.8 4.45 14.25 5 14.25H20C20.55 14.25 21 13.8 21 13.25V6C21 3.79 19.21 2 17 2ZM8 12.75H7C6.59 12.75 6.25 12.41 6.25 12C6.25 11.59 6.59 11.25 7 11.25H8C8.41 11.25 8.75 11.59 8.75 12C8.75 12.41 8.41 12.75 8 12.75ZM8 10.25H7C6.59 10.25 6.25 9.91 6.25 9.5C6.25 9.09 6.59 8.75 7 8.75H8C8.41 8.75 8.75 9.09 8.75 9.5C8.75 9.91 8.41 10.25 8 10.25ZM8 7.75H7C6.59 7.75 6.25 7.41 6.25 7C6.25 6.59 6.59 6.25 7 6.25H8C8.41 6.25 8.75 6.59 8.75 7C8.75 7.41 8.41 7.75 8 7.75Z", "M4 16.75V18C4 20.21 5.79 22 8 22H17C19.21 22 21 20.21 21 18V16.75C21 16.2 20.55 15.75 20 15.75H5C4.45 15.75 4 16.2 4 16.75ZM17.71 19.46C17.52 19.64 17.26 19.75 17 19.75C16.74 19.75 16.48 19.64 16.29 19.46C16.11 19.27 16 19.01 16 18.75C16 18.49 16.11 18.23 16.29 18.04C16.66 17.67 17.33 17.67 17.71 18.04C17.89 18.23 18 18.49 18 18.75C18 19.01 17.89 19.27 17.71 19.46Z"],
    "specs": ["M17.56 2H6.41C3.98 2 2 3.98 2 6.41V12.91V13.11C2 15.55 3.98 17.52 6.41 17.52H10.25C10.8 17.52 11.25 17.97 11.25 18.52V19.49C11.25 20.04 10.8 20.49 10.25 20.49H7.83C7.42 20.49 7.08 20.83 7.08 21.24C7.08 21.65 7.41 22 7.83 22H16.18C16.59 22 16.93 21.66 16.93 21.25C16.93 20.84 16.59 20.5 16.18 20.5H13.76C13.21 20.5 12.76 20.05 12.76 19.5V18.53C12.76 17.98 13.21 17.53 13.76 17.53H17.57C20.01 17.53 21.98 15.55 21.98 13.12V12.92V6.42C21.97 3.98 19.99 2 17.56 2Z"],
    "activity": ["M16.19 2H7.81C4.17 2 2 4.17 2 7.81V16.18C2 19.83 4.17 22 7.81 22H16.18C19.82 22 21.99 19.83 21.99 16.19V7.81C22 4.17 19.83 2 16.19 2ZM9.94 13.27C9.26 14.29 8.32 15.12 7.22 15.67C7.12 15.72 7 15.75 6.89 15.75C6.61 15.75 6.35 15.6 6.22 15.34C6.03 14.97 6.18 14.52 6.56 14.33C7.43 13.9 8.17 13.24 8.7 12.44C8.88 12.17 8.88 11.83 8.7 11.56C8.16 10.76 7.42 10.1 6.56 9.67C6.18 9.49 6.03 9.04 6.22 8.66C6.4 8.29 6.85 8.14 7.22 8.33C8.32 8.88 9.26 9.71 9.94 10.73C10.46 11.5 10.46 12.5 9.94 13.27ZM17 15.75H13C12.59 15.75 12.25 15.41 12.25 15C12.25 14.59 12.59 14.25 13 14.25H17C17.41 14.25 17.75 14.59 17.75 15C17.75 15.41 17.41 15.75 17 15.75Z"],
}
NAV_BITMAPS = {"tweaks": "iVBORw0KGgoAAAANSUhEUgAAABgAAAAYCAYAAADgdz34AAAACXBIWXMAAAsTAAALEwEAmpwYAAAAAXNSR0IArs4c6QAAAARnQU1BAACxjwv8YQUAAAAOdEVYdFNvZnR3YXJlAEZpZ21hnrGWYwAAAaFJREFUeAHdVcFRwzAQPJlnPvnFT6UCQgdOCVQAVEA6IFRA6IAOyJcXoQNTQfSMZ/zIw1/b7M1IHkU+GRxesDOeKLrT7vpOkon+OlQ4kaZp1jTNjVIqw19NP4Np23aXJMnj4XAwUQGQr5H4QL8AjLHIuicAcg3yvbAmx7OI8IkxiCwhsuNx4iZRlp5zCG6LorjC0Ajkxsa2YYBL7MaJp5oJJEf6BjDRy/G5Em9e0zhsLNmnYERLAmOwQnmeeYDfDUSuY4mDAlio7XDq5rgkjtzBNjQfLQBks9ls7wtANNaX41gBg2dV1/UtdsWdR6D5MPqJvMXZjETSnQM4bU8CSs39U8mkKM87j7lMfKDw5BhfshEKNgnKqIYEdkhYUgBbLh28pSYBTkAsEVxNSUbY7DmboQGIAnj1RVhnuF+R0GwIGRorwEBjXy2pI3+iM+ALGD8Ah1PbQMY9jQDW5T0Bvs+F3FgvTowI052Af1132zB0wz2hiFMp5m/xCzdZVZWZTCa9WxX/U4q7l2J8T711OWGUTyV/G875ZGLdS1mWH/Sv8AW8gsVmJl6gpgAAAABJRU5ErkJggg=="}
NAV_BITMAP_IMAGES = {}
NAV_PATH_CACHE = {}


def nav_path(d):
    if d not in NAV_PATH_CACHE:
        NAV_PATH_CACHE[d] = svg_path(d)
    return NAV_PATH_CACHE[d]


def nav_bitmap(name, color):
    if name not in NAV_BITMAP_IMAGES:
        NAV_BITMAP_IMAGES[name] = QImage.fromData(base64.b64decode(NAV_BITMAPS[name]))
    base = NAV_BITMAP_IMAGES[name]
    tinted = QImage(base.size(), QImage.Format_ARGB32_Premultiplied)
    tinted.fill(Qt.transparent)
    q = QPainter(tinted)
    q.drawImage(0, 0, base)
    q.setCompositionMode(QPainter.CompositionMode_SourceIn)
    q.fillRect(tinted.rect(), color)
    q.end()
    return tinted


def draw_nav_icon(p, name, rect, color):
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    side = min(rect.width(), rect.height())
    p.translate(rect.center().x() - side / 2, rect.center().y() - side / 2)
    p.scale(side / 24.0, side / 24.0)
    if name in NAV_BITMAPS:
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        p.drawImage(QRectF(0, 0, 24, 24), nav_bitmap(name, color))
    elif name in NAV_FILLED:
        p.setPen(Qt.NoPen)
        p.setBrush(color)
        for d in NAV_FILLED[name]:
            p.drawPath(nav_path(d))
    p.restore()


def glyph_icon(ch, size=20, on_color=TEXT):
    """Segoe Fluent Icons glyph as a QIcon: muted normally, bright when checked or hovered."""
    icon = QIcon()
    variants = ((QIcon.Normal, QIcon.Off, TEXT), (QIcon.Normal, QIcon.On, on_color),
                (QIcon.Active, QIcon.Off, TEXT), (QIcon.Active, QIcon.On, on_color))
    for mode, state, c in variants:
        pm = QPixmap(size * 2, size * 2)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.TextAntialiasing)
        f = QFont("Segoe Fluent Icons")
        f.setPixelSize(size * 2 - 8)
        p.setFont(f)
        p.setPen(QColor(c))
        p.drawText(pm.rect(), Qt.AlignCenter, ch)
        p.end()
        icon.addPixmap(pm, mode, state)
    return icon




DOWNLOAD_ICON = (18, 20, "M1 13.2044L1 16.8925C1 17.4514 1.21071 17.9875 1.58579 18.3827C1.96086 18.778 2.46957 19 3 19H15C15.5304 19 16.0391 18.778 16.4142 18.3827C16.7893 17.9875 17 17.4514 17 16.8925V13.2044M9.00112 1V12.9425M4.42969 8.3793L9.00112 12.9425L13.5725 8.3793")
WRENCH_ICON = (20, 20, "M18.982 5.37503C18.9682 5.2148 18.6105 4.90708 18.4592 4.85219C18.3075 4.79697 18.1376 4.83456 18.0235 4.94809L15.7339 7.23769L12.7599 4.26374L15.0954 1.93712C15.2096 1.82337 15.2469 1.65413 15.1919 1.50324C15.1363 1.35205 14.7696 1.03175 14.6084 1.01787C13.1901 0.89613 11.8004 1.40061 10.7956 2.40174C9.41951 3.77278 9.05509 5.77488 9.7004 7.48143C9.62987 7.54063 9.56028 7.60336 9.49162 7.671L1.69603 14.9993C1.69328 15.002 1.69057 15.0049 1.68759 15.0075C0.770802 15.9209 0.770802 17.407 1.68759 18.3206C2.60453 19.2339 4.08537 19.2228 5.00201 18.3094C5.00596 18.3057 5.00958 18.302 5.01319 18.2979L12.305 10.4712C12.3715 10.4047 12.4332 10.3351 12.4914 10.2637C14.2049 10.9077 16.2158 10.5455 17.5931 9.1736C18.5977 8.1724 19.1044 6.78782 18.982 5.37503Z")


def svg_path(d):
    """A QPainterPath from SVG path data (M L H V C S Z, absolute or relative)."""
    path = QPainterPath()
    path.setFillRule(Qt.WindingFill)
    tokens = re.findall(r"[MmLlHhVvCcSsZz]|-?\d*\.?\d+(?:e-?\d+)?", d)
    i, cmd = 0, ""
    cur = start = QPointF(0, 0)
    last_ctrl = None

    def num():
        nonlocal i
        i += 1
        return float(tokens[i - 1])

    while i < len(tokens):
        if tokens[i].isalpha():
            cmd = tokens[i]
            i += 1
            if cmd in "Zz":
                path.closeSubpath()
                cur = start
                last_ctrl = None
                continue
        rel = cmd.islower()
        c = cmd.upper()
        ox, oy = (cur.x(), cur.y()) if rel else (0.0, 0.0)
        if c == "M":
            cur = start = QPointF(ox + num(), oy + num())
            path.moveTo(cur)
            cmd = "l" if rel else "L"
            last_ctrl = None
        elif c == "L":
            cur = QPointF(ox + num(), oy + num())
            path.lineTo(cur)
            last_ctrl = None
        elif c == "H":
            cur = QPointF(ox + num(), cur.y())
            path.lineTo(cur)
            last_ctrl = None
        elif c == "V":
            cur = QPointF(cur.x(), oy + num())
            path.lineTo(cur)
            last_ctrl = None
        elif c == "C":
            c1 = QPointF(ox + num(), oy + num())
            c2 = QPointF(ox + num(), oy + num())
            end = QPointF(ox + num(), oy + num())
            path.cubicTo(c1, c2, end)
            cur, last_ctrl = end, c2
        elif c == "S":
            c1 = QPointF(2 * cur.x() - last_ctrl.x(), 2 * cur.y() - last_ctrl.y()) if last_ctrl else cur
            c2 = QPointF(ox + num(), oy + num())
            end = QPointF(ox + num(), oy + num())
            path.cubicTo(c1, c2, end)
            cur, last_ctrl = end, c2
    return path


BUTTON_ICONS = {"Download": "download", "Repair": "repair", "Install": "install", "Downloads": "downloads"}
DOWNLOADS_ICON = (
    "M18.6902 11.53C18.1202 11.38 17.4502 11.3 16.6502 11.3C15.5402 11.3 15.1302 11.57 14.5602 12C14.5302 12.02 14.5002 12.05 14.4702 12.08L13.5202 13.09C12.7202 13.93 11.2802 13.94 10.4802 13.08L9.53018 12.08C9.50017 12.05 9.47018 12.02 9.44018 12C8.87017 11.57 8.46018 11.3 7.35018 11.3C6.55018 11.3 5.88018 11.38 5.31018 11.53C2.93018 12.17 2.93018 14.06 2.93018 15.72V16.65C2.93018 19.16 2.93018 22 8.28018 22H15.7202C19.2702 22 21.0702 20.2 21.0702 16.65V15.72C21.0702 14.06 21.0702 12.17 18.6902 11.53ZM14.3302 18.4H9.67018C9.29018 18.4 8.98018 18.09 8.98018 17.7C8.98018 17.31 9.29018 17 9.67018 17H14.3302C14.7102 17 15.0202 17.31 15.0202 17.7C15.0202 18.09 14.7102 18.4 14.3302 18.4Z",
    "M12.6701 2.67C12.6701 2.3 12.3701 2 12.0001 2C11.6301 2 11.3301 2.3 11.3301 2.67V4H12.6801V2.67H12.6701Z",
    "M19.21 8.42V10.12C19.17 10.1 19.12 10.09 19.08 10.08H19.07C18.36 9.89 17.57 9.8 16.65 9.8C15.11 9.8 14.38 10.25 13.72 10.75C13.58 10.85 13.48 10.95 13.38 11.05L12.43 12.06C12.33 12.16 12.17 12.22 12 12.22C11.92 12.22 11.72 12.21 11.57 12.05L10.59 11.02C10.49 10.91 10.37 10.82 10.34 10.8C9.62004 10.25 8.89004 9.8 7.35004 9.8C6.43004 9.8 5.64004 9.89 4.92004 10.08C4.88004 10.09 4.83004 10.1 4.79004 10.12V8.42C4.79004 6.35 4.79004 4 9.21004 4H11.33V7.45L10.68 6.8C10.41 6.53 9.99004 6.53 9.72004 6.8C9.46004 7.06 9.46004 7.49 9.72004 7.75L11.52 9.55C11.53 9.56 11.54 9.56 11.54 9.57C11.6 9.62 11.67 9.67 11.74 9.7C11.83 9.73 11.91 9.75 12 9.75C12.09 9.75 12.17 9.73 12.26 9.7C12.34 9.67 12.41 9.62 12.48 9.55L14.28 7.75C14.54 7.49 14.54 7.06 14.28 6.8C14.01 6.53 13.59 6.53 13.32 6.8L12.67 7.45V4H14.79C19.21 4 19.21 6.35 19.21 8.42Z",
)
BUTTON_ICON_CACHE = {}


def draw_button_icon(p, name, rect, color):
    """Icons for action buttons, on the same 24x24 grid, stroke and round caps as the sidebar icons."""
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    side = min(rect.width(), rect.height())
    p.translate(rect.center().x() - side / 2, rect.center().y() - side / 2)
    p.scale(side / 24.0, side / 24.0)
    pen = QPen(color, 1.9)
    pen.setCapStyle(Qt.RoundCap)
    pen.setJoinStyle(Qt.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.NoBrush)
    path = QPainterPath()
    if name in ("download", "repair"):
        w, h, d = DOWNLOAD_ICON if name == "download" else WRENCH_ICON
        k = 1.07  # about a 1.6px stroke at the 18px button size
        path = QTransform().translate(12 - w * k / 2, 12 - h * k / 2).scale(k, k).map(svg_path(d))
        pen.setWidthF(2 * k)  # outline icons, drawn with their own 2 unit stroke
        p.setPen(pen)
    elif name == "downloads":
        p.setPen(Qt.NoPen)
        p.setBrush(color)
        path.setFillRule(Qt.WindingFill)
        for d in DOWNLOADS_ICON:
            path.addPath(nav_path(d))
    elif name == "install":
        path.addRoundedRect(QRectF(4, 4, 16, 16), 3.6, 3.6)
        path.moveTo(12, 8)
        path.lineTo(12, 14.6)
        path.moveTo(8.9, 11.7)
        path.lineTo(12, 14.8)
        path.lineTo(15.1, 11.7)
    p.drawPath(path)
    p.restore()


def button_icon(label):
    name = BUTTON_ICONS.get(label)
    if name is None:
        return QIcon()
    if name not in BUTTON_ICON_CACHE:
        size = 48
        pm = QPixmap(size, size)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        draw_button_icon(p, name, QRectF(0, 0, size, size), QColor(226, 226, 226))
        p.end()
        BUTTON_ICON_CACHE[name] = QIcon(pm)
    return BUTTON_ICON_CACHE[name]


KNOWN_DOWNLOAD_EXTS = (".exe", ".msi", ".msix", ".msixbundle", ".appx", ".appxbundle", ".msu", ".zip", ".7z", ".iso")


def fix_extension(path):
    """Some download links end in a bare version number, which saves an installer Windows can't open. Read the
    file's first bytes and add the right extension. Returns the path to use."""
    if not path or not os.path.isfile(path) or path.lower().endswith(KNOWN_DOWNLOAD_EXTS):
        return path
    with open(path, "rb") as f:
        head = f.read(8)
    if head.startswith(b"MZ"):
        ext = ".exe"
    elif head == bytes.fromhex("d0cf11e0a1b11ae1"):  # Windows Installer package
        ext = ".msi"
    elif head.startswith(b"PK\x03\x04"):
        ext = ".zip"
    else:
        return path
    os.replace(path, path + ext)
    return path + ext


def refresh_shell(folder, path=""):
    """Tell Explorer a download changed, so the desktop redraws the finished file without a manual refresh."""
    if os.name != "nt":
        return
    notify = ctypes.windll.shell32.SHChangeNotify
    notify.argtypes = [ctypes.c_long, ctypes.c_uint, ctypes.c_wchar_p, ctypes.c_wchar_p]
    notify.restype = None
    flags = 0x0005 | 0x1000  # SHCNF_PATHW | SHCNF_FLUSH
    if path and os.path.exists(path):
        notify(0x00002000, flags, path, None)  # SHCNE_UPDATEITEM
        folder = os.path.dirname(path)
    notify(0x00001000, flags, str(folder), None)  # SHCNE_UPDATEDIR


def clock_text():
    """The current time with seconds, in the PC's own regional format (12-hour with AM/PM or 24-hour)."""
    try:
        loc = QLocale.system()
        fmt = loc.timeFormat(QLocale.LongFormat).rstrip()
        while fmt.endswith("t"):  # Qt's long format ends with the time zone; drop it
            fmt = fmt[:-1].rstrip()
        if "s" not in fmt:
            fmt = "h:mm:ss AP" if "AP" in fmt.upper() else "HH:mm:ss"
        return loc.toString(QTime.currentTime(), fmt)
    except Exception:
        return time.strftime("%H:%M:%S")


def draw_link_icon(p, name, rect, color):
    """Icons for the About links, on the same 24x24 grid, stroke and round caps as the sidebar icons."""
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    side = min(rect.width(), rect.height())
    p.translate(rect.center().x() - side / 2, rect.center().y() - side / 2)
    p.scale(side / 24.0, side / 24.0)
    pen = QPen(color, 1.75)
    pen.setCapStyle(Qt.RoundCap)
    pen.setJoinStyle(Qt.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.NoBrush)
    path = QPainterPath()
    if name == "github":
        path.moveTo(16, 22)
        path.lineTo(16, 18.13)
        path.cubicTo(16, 17.2, 15.65, 16.3, 15.06, 15.52)
        path.cubicTo(18.2, 15.17, 21.5, 13.98, 21.5, 8.52)
        path.cubicTo(21.5, 7.1, 21, 5.8, 20, 4.77)
        path.cubicTo(20.4, 3.5, 20.3, 2, 19.91, 1)
        path.cubicTo(19.52, 0, 18.73, 0.65, 16, 2.48)
        path.quadTo(12.5, 1.54, 9, 2.48)
        path.cubicTo(6.27, 0.65, 5.5, 0, 5.09, 1)
        path.cubicTo(4.6, 2, 4.7, 3.5, 5, 4.77)
        path.cubicTo(4, 5.8, 3.5, 7.1, 3.5, 8.55)
        path.cubicTo(3.5, 13.97, 6.8, 15.16, 9.94, 15.55)
        path.cubicTo(9.35, 16.3, 9, 17.2, 9, 18.13)
        path.lineTo(9, 22)
        path.moveTo(9, 19)
        path.cubicTo(4, 20.5, 4, 16.5, 2, 16)
    elif name == "heart":
        path.moveTo(12, 20)
        path.cubicTo(12, 20, 3.5, 14.5, 3.5, 8.8)
        path.cubicTo(3.5, 6.2, 5.5, 4.5, 7.7, 4.5)
        path.cubicTo(9.5, 4.5, 11.1, 5.4, 12, 6.8)
        path.cubicTo(12.9, 5.4, 14.5, 4.5, 16.3, 4.5)
        path.cubicTo(18.5, 4.5, 20.5, 6.2, 20.5, 8.8)
        path.cubicTo(20.5, 14.5, 12, 20, 12, 20)
        path.closeSubpath()
    elif name == "coffee":
        path.moveTo(3, 9)
        path.lineTo(17, 9)
        path.lineTo(17, 16)
        path.quadTo(17, 20, 13, 20)
        path.lineTo(7, 20)
        path.quadTo(3, 20, 3, 16)
        path.closeSubpath()
        path.moveTo(17, 10.5)
        path.lineTo(18, 10.5)
        path.cubicTo(21.5, 10.5, 21.5, 16.5, 18, 16.5)
        path.lineTo(17, 16.5)
        for x in (7, 10, 13):
            path.moveTo(x, 3)
            path.lineTo(x, 5.5)
    p.drawPath(path)
    p.restore()


TB_FROM = 10 * 1024 ** 4


def drive_size(n, ref=None):
    """A drive size in GB (773.0 GB) or, for a very large drive, TB (120.50 TB). `ref` (the drive's total) picks
    the unit, so used and total always share one and compare at a glance."""
    ref = n if ref is None else ref
    return f"{n / 1024 ** 4:.2f} TB" if ref >= TB_FROM else f"{n / 1024 ** 3:.1f} GB"


DRIVE_KINDS = {2: "Removable drive", 3: "Local disk", 4: "Network drive", 5: "Optical drive"}


class StoragePropertyQuery(ctypes.Structure):
    _fields_ = [("PropertyId", wintypes.DWORD), ("QueryType", wintypes.DWORD), ("Extra", ctypes.c_ubyte * 1)]


def drive_model(root):
    kernel32 = ctypes.windll.kernel32
    kernel32.CreateFileW.restype = wintypes.HANDLE
    kernel32.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p,
                                     wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
    handle = kernel32.CreateFileW(f"\\\\.\\{root[:2]}", 0, 3, None, 3, 0, None)
    if handle in (None, wintypes.HANDLE(-1).value):
        return ""
    try:
        query = StoragePropertyQuery(0, 0)
        buf = ctypes.create_string_buffer(1024)
        got = wintypes.DWORD()
        ok = kernel32.DeviceIoControl(wintypes.HANDLE(handle), 0x2D1400, ctypes.byref(query), ctypes.sizeof(query),
                                      buf, 1024, ctypes.byref(got), None)
        if not ok:
            return ""
        raw = buf.raw
        vendor_at = int.from_bytes(raw[12:16], "little")
        product_at = int.from_bytes(raw[16:20], "little")

        def text(at):
            if not at or at >= len(raw):
                return ""
            return raw[at:raw.index(b"\0", at)].decode("ascii", "ignore").strip()
        vendor, product = text(vendor_at), text(product_at)
        if vendor.upper() in ("ATA", "NVME", "SCSI", "USB"):
            vendor = ""
        return " ".join(f"{vendor} {product}".split())
    except (ValueError, OSError):
        return ""
    finally:
        kernel32.CloseHandle(wintypes.HANDLE(handle))


def windows_drives():
    drives = []
    mask = ctypes.windll.kernel32.GetLogicalDrives()
    for i in range(26):
        if not mask & (1 << i):
            continue
        root = f"{chr(65 + i)}:\\"
        kind = ctypes.windll.kernel32.GetDriveTypeW(root)
        if kind not in (2, 3):
            continue
        try:
            total, _used, free = shutil.disk_usage(root)
        except OSError:
            continue
        if not total:
            continue
        name = ctypes.create_unicode_buffer(261)
        ctypes.windll.kernel32.GetVolumeInformationW(root, name, 261, None, None, None, None, 0)
        drives.append((root, name.value or DRIVE_KINDS[kind], free, total, MODEL_CACHE.setdefault(root, drive_model(root)) or DRIVE_KINDS[kind]))
    return drives


def parse_nvme_log(raw):
    if len(raw) < 192:
        return None

    def counter(at):
        return int.from_bytes(raw[at:at + 16], "little")
    kelvin = int.from_bytes(raw[1:3], "little")
    return {"warning": raw[0], "temp": kelvin - 273 if kelvin else None, "spare": raw[3], "spare_min": raw[4],
            "used": raw[5], "written": counter(48) * 512000, "hours": counter(128), "unsafe": counter(144),
            "media_errors": counter(160)}


def nvme_health(root):
    lib = ctypes.WinDLL("kernel32", use_last_error=True)
    lib.CreateFileW.restype = wintypes.HANDLE
    lib.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p,
                                wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
    lib.DeviceIoControl.restype = wintypes.BOOL
    lib.DeviceIoControl.argtypes = [wintypes.HANDLE, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD,
                                    ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(wintypes.DWORD), ctypes.c_void_p]
    lib.CloseHandle.argtypes = [wintypes.HANDLE]
    invalid = wintypes.HANDLE(-1).value
    got = wintypes.DWORD()
    volume = lib.CreateFileW(f"\\\\.\\{root[:2]}", 0, 3, None, 3, 0, None)
    if volume in (None, invalid):
        return None
    try:
        number = (ctypes.c_ubyte * 12)()
        if not lib.DeviceIoControl(volume, 0x2D1080, None, 0, number, 12, ctypes.byref(got), None):
            return None
        disk = int.from_bytes(bytes(number)[4:8], "little")
    finally:
        lib.CloseHandle(volume)
    request = (50).to_bytes(4, "little") + (0).to_bytes(4, "little")
    request += b"".join(v.to_bytes(4, "little") for v in (3, 2, 2, 0, 40, 512, 0, 0, 0, 0))
    for access in (0, 0x80000000):
        handle = lib.CreateFileW(f"\\\\.\\PhysicalDrive{disk}", access, 3, None, 3, 0, None)
        if handle in (None, invalid):
            continue
        try:
            buf = (ctypes.c_ubyte * 560).from_buffer_copy(request + bytes(560 - len(request)))
            if not lib.DeviceIoControl(handle, 0x2D1400, buf, 560, buf, 560, ctypes.byref(got), None):
                continue
            data = bytes(buf)
            start = 8 + int.from_bytes(data[24:28], "little")
            info = parse_nvme_log(data[start:start + 512])
            if info:
                return info
        finally:
            lib.CloseHandle(handle)
    return None


def disk_health(roots):
    out = {}
    for root in roots:
        try:
            info = nvme_health(root)
        except Exception:
            info = None
        if info:
            out[root] = info
    return out


def powered_on(hours):
    if hours < 48:
        return f"{hours} hours"
    if hours < 24 * 365:
        return f"{hours // 24} days"
    return f"{hours / 8760:.1f} years"


def health_summary(d):
    parts, tip, warn = [], [], False
    temp = d.get("temp")
    if temp:
        parts.append(f"{temp} °C")
        tip.append(f"Temperature: {temp} °C")
        warn = warn or temp >= 70
    left = max(0, 100 - d["used"])
    tip.append(f"Life remaining: {left}%")
    tip.append(f"Available spare: {d['spare']}%")
    if d["written"]:
        tip.append(f"Data written: {d['written'] / 1e12:.1f} TB")
    if d["hours"]:
        tip.append(f"Powered on: {powered_on(d['hours'])}")
    tip.append(f"Unsafe shutdowns: {d['unsafe']}")
    tip.append(f"Media errors: {d['media_errors']}")
    if left <= 10 or d["spare"] < d["spare_min"]:
        warn = True
    if d["media_errors"] > 0:
        parts.append("Errors reported")
        warn = True
    if d["warning"]:
        parts.append("Warning")
        warn = True
    return "  ·  ".join(parts), f"({left}% life remaining)", warn, "\n".join(tip)


def usable_dir(path):
    if not path or not os.path.isdir(path) or not measurable(path):
        return False
    here = os.path.normcase(os.path.normpath(path))
    windir = os.path.normcase(os.path.normpath(os.environ.get("windir") or "C:\\Windows"))
    return not (here == windir or here.startswith(windir + os.sep))


def version_root(path):
    if re.match(r"app-[\d.]+$", os.path.basename(path), re.I) and usable_dir(os.path.dirname(path)):
        return os.path.dirname(path)
    return path


def guess_location(name, publisher, install, icon, command):
    install = install.strip().strip('"')
    if usable_dir(install):
        return version_root(install)
    icon_path = icon.split(",")[0].strip().strip('"')
    if icon_path and usable_dir(os.path.dirname(icon_path)):
        return version_root(os.path.dirname(icon_path))
    m = re.match(r'\s*"([^"]+\.exe)"', command, re.I) or re.match(r"\s*([A-Za-z]:\\[^\"]*?\.exe)", command, re.I)
    if m and usable_dir(os.path.dirname(m.group(1))):
        return os.path.dirname(m.group(1))
    roots = [os.environ.get(k) for k in ("ProgramFiles", "ProgramFiles(x86)", "ProgramData")]
    local = os.environ.get("LOCALAPPDATA")
    if local:
        roots.append(os.path.join(local, "Programs"))
    clean = re.sub(r"\s+[\d.]+(\s.*)?$", "", name).strip()
    words = [w for w in re.split(r"\s+", clean) if w]
    names = [name, clean, " ".join(words[:2]), words[0] if words else "", publisher.strip()]
    for root in roots:
        if not root:
            continue
        for candidate in dict.fromkeys(n for n in names if len(n) > 2):
            folder = os.path.join(root, candidate)
            if usable_dir(folder):
                return folder
    return ""


def uninstall_command(app):
    command = os.path.expandvars(app["command"])
    if app.get("user"):
        return ["runas", "/trustlevel:0x20000", command], False
    return command, True


def installed_apps():
    import winreg
    path = r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"
    views = ((winreg.HKEY_LOCAL_MACHINE, path, winreg.KEY_WOW64_64KEY),
             (winreg.HKEY_LOCAL_MACHINE, path, winreg.KEY_WOW64_32KEY),
             (winreg.HKEY_CURRENT_USER, path, 0))
    found = {}
    for hive, sub_path, view in views:
        try:
            key = winreg.OpenKey(hive, sub_path, 0, winreg.KEY_READ | view)
        except OSError:
            continue
        with key:
            for i in range(winreg.QueryInfoKey(key)[0]):
                try:
                    sub = winreg.OpenKey(key, winreg.EnumKey(key, i))
                except OSError:
                    continue
                with sub:
                    def value(name):
                        try:
                            return winreg.QueryValueEx(sub, name)[0]
                        except OSError:
                            return None
                    name = str(value("DisplayName") or "").strip()
                    command = str(value("UninstallString") or value("QuietUninstallString") or "").strip()
                    size = int(value("EstimatedSize") or 0) * 1024
                    if not name or not command or value("SystemComponent") == 1 or value("ParentKeyName"):
                        continue
                    location = guess_location(name, str(value("Publisher") or ""), str(value("InstallLocation") or ""),
                                              str(value("DisplayIcon") or ""), command)
                    if size <= 0 and not measurable(location):
                        continue
                    entry = {"name": name, "publisher": str(value("Publisher") or "").strip(), "location": location,
                             "size": size, "uwp": False, "game": False, "uri": "", "command": command,
                             "user": hive == winreg.HKEY_CURRENT_USER}
                    keep = apps.norm(name)
                    if keep not in found or found[keep]["size"] < size:
                        found[keep] = entry
    return list(found.values())


def install_stamp():
    """Cheap fingerprint of the Uninstall registry keys (name + last write time). Changes on install or removal."""
    import winreg
    path = r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"
    stamp = []
    for hive, view in ((winreg.HKEY_LOCAL_MACHINE, winreg.KEY_WOW64_64KEY),
                       (winreg.HKEY_LOCAL_MACHINE, winreg.KEY_WOW64_32KEY),
                       (winreg.HKEY_CURRENT_USER, 0)):
        try:
            with winreg.OpenKey(hive, path, 0, winreg.KEY_READ | view) as key:
                for i in range(winreg.QueryInfoKey(key)[0]):
                    name = winreg.EnumKey(key, i)
                    with winreg.OpenKey(key, name, 0, winreg.KEY_READ | view) as sub:
                        stamp.append((int(hive), view, name, winreg.QueryInfoKey(sub)[2]))
        except OSError:
            continue
    return hash(tuple(stamp))


SIZE_CACHE = {}
MODEL_CACHE = {}
APP_MIN_SIZE = 256 * 1024 ** 2


def measurable(path):
    if not path or not os.path.isdir(path):
        return False
    shared = {os.path.normcase(os.path.normpath(os.environ.get(k) or "")) for k in (
        "ProgramFiles", "ProgramFiles(x86)", "ProgramData", "windir", "SystemDrive", "USERPROFILE", "LOCALAPPDATA", "APPDATA")}
    here = os.path.normcase(os.path.normpath(path))
    return here not in shared and os.path.dirname(here) != here and len(here) > 3


def folder_size(path):
    hit = SIZE_CACHE.get(path)
    if hit and time.time() - hit[0] < 3600:
        return hit[1]
    total = 0
    stack = [path]
    seen = 0
    while stack:
        try:
            with os.scandir(stack.pop()) as entries:
                for entry in entries:
                    seen += 1
                    if seen % 300 == 0:
                        time.sleep(0.003)
                    try:
                        if entry.is_dir(follow_symlinks=False):
                            stack.append(entry.path)
                        elif entry.is_file(follow_symlinks=False):
                            total += entry.stat(follow_symlinks=False).st_size
                    except OSError:
                        continue
        except OSError:
            continue
    SIZE_CACHE[path] = (time.time(), total)
    return total


def publisher_cache_path():
    return os.path.join(os.environ.get("APPDATA") or os.path.expanduser("~"), "kernel", "steam_publishers.json")


def load_publishers():
    try:
        with open(publisher_cache_path(), encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def save_publishers(cache):
    try:
        os.makedirs(os.path.dirname(publisher_cache_path()), exist_ok=True)
        with open(publisher_cache_path(), "w", encoding="utf-8") as f:
            json.dump(cache, f)
    except OSError:
        pass


def fetch_steam_publisher(appid):
    data, _ = apps._get(f"https://store.steampowered.com/api/appdetails?appids={appid}")
    if not data:
        return None
    try:
        entry = json.loads(data.decode("utf-8", "replace")).get(str(appid)) or {}
    except ValueError:
        return None
    if not entry.get("success"):
        return ""
    names = (entry.get("data") or {}).get("publishers") or []
    return ", ".join(n.strip() for n in names if n and n.strip())


def steam_games():
    import winreg
    cache = load_publishers()
    roots = []
    for hive, key_path, name in ((winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam", "SteamPath"),
                                 (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Valve\Steam", "InstallPath")):
        try:
            with winreg.OpenKey(hive, key_path) as key:
                roots.append(os.path.normpath(str(winreg.QueryValueEx(key, name)[0])))
        except OSError:
            continue
    libraries = []
    for root in roots:
        libraries.append(root)
        try:
            with open(os.path.join(root, "steamapps", "libraryfolders.vdf"), encoding="utf-8", errors="ignore") as f:
                for found in re.findall(r'"path"\s+"([^"]+)"', f.read()):
                    libraries.append(os.path.normpath(found.replace("\\\\", "\\")))
        except OSError:
            continue
    games = []
    seen = set()
    for library in dict.fromkeys(libraries):
        steamapps = os.path.join(library, "steamapps")
        try:
            files = [f for f in os.listdir(steamapps) if f.startswith("appmanifest_") and f.endswith(".acf")]
        except OSError:
            continue
        for name in files:
            try:
                with open(os.path.join(steamapps, name), encoding="utf-8", errors="ignore") as f:
                    text = f.read()
            except OSError:
                continue

            def field(key):
                m = re.search(r'"' + key + r'"\s+"([^"]*)"', text)
                return m.group(1) if m else ""
            appid, title, folder = field("appid"), field("name"), field("installdir")
            size = int(field("SizeOnDisk") or 0)
            if not appid or not title or appid in seen or size <= 0 or title.startswith("Steamworks Common"):
                continue
            seen.add(appid)
            games.append({"name": title, "publisher": cache.get(appid) or "Steam", "appid": appid,
                          "location": os.path.join(steamapps, "common", folder),
                          "size": size, "uwp": False, "game": True, "uri": f"steam://uninstall/{appid}", "command": ""})
    return games


def same_folder(a, b):
    return bool(a) and bool(b) and os.path.normcase(os.path.normpath(a)) == os.path.normcase(os.path.normpath(b))


def collect_apps():
    merged = {apps.norm(a["name"]): a for a in installed_apps()}
    try:
        for game in steam_games():
            link = re.compile(r"steam://uninstall/" + re.escape(game["appid"]) + r"(?!\d)", re.I)
            twins = [k for k, a in merged.items() if link.search(a["command"]) or same_folder(a["location"], game["location"])]
            if twins and game["name"].lower().startswith("appid_"):
                game["name"] = merged[twins[0]]["name"]
            for k in twins:
                del merged[k]
            merged[apps.norm(game["name"])] = game
    except Exception:
        pass
    return list(merged.values())


def group_apps(roots, found):
    system = os.environ.get("SystemDrive", "C:").upper()
    grouped = {root: [] for root in roots}
    for app in found:
        letter = (app["location"][:2] if app["location"] else system).upper()
        for root in roots:
            if root[:2].upper() == letter:
                grouped[root].append(app)
                break
    return grouped


def total_fraction(total, free):
    return (total - free) / total if total else 0.0


def is_admin():
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def harden_subprocess():
    root = os.environ.get("SystemRoot", r"C:\Windows")
    system32 = os.path.join(root, "System32")
    tools = {"powershell": os.path.join(system32, "WindowsPowerShell", "v1.0", "powershell.exe"),
             "explorer": os.path.join(root, "explorer.exe")}
    for tool in ("taskkill", "tasklist", "sc", "powercfg", "icacls", "reg", "ping", "netsh", "dism", "sfc", "cmd",
                 "bcdedit", "schtasks", "wevtutil", "fsutil", "attrib", "net", "takeown", "runas"):
        tools[tool] = os.path.join(system32, tool + ".exe")
    original = subprocess.Popen.__init__

    def init(self, args, *a, **k):
        if isinstance(args, (list, tuple)) and args:
            first = str(args[0])
            key = first.lower()[:-4] if first.lower().endswith(".exe") else first.lower()
            if os.path.basename(first) == first and key in tools and os.path.isfile(tools[key]):
                args = [tools[key], *args[1:]]
        original(self, args, *a, **k)

    subprocess.Popen.__init__ = init


def relaunch_as_admin():
    extra = subprocess.list2cmdline(sys.argv[1:])
    args = extra if getattr(sys, "frozen", False) else f'"{os.path.abspath(__file__)}" {extra}'.strip()
    ctypes.windll.shell32.ShellExecuteW(None, "runas", sys.executable, args, None, 1)


class Config:
    def __init__(self):
        base = os.environ.get("APPDATA") or os.path.expanduser("~")
        self.dir = os.path.join(base, "kernel")
        self.path = os.path.join(self.dir, "settings.json")
        self.applied = {}
        self.smooth_scroll = True
        self.cpu_temp_mode = "average"
        self.caption_style = "windows"
        self.ui_scale = 1.0
        self.nvidia_displays = {}
        self.legacy_display = None
        self.win_size = None
        self.bug_times = []
        self.seen_version = ""
        self.download_dir = os.path.join(os.path.expanduser("~"), "Downloads", "kernel")
        self.fresh = not self.load(self.path)

    def load(self, path):
        try:
            with open(path, encoding="utf-8") as f:
                d = json.load(f)
        except (OSError, ValueError):
            return False
        if isinstance(d.get("applied"), dict):
            self.applied = {k: bool(v) for k, v in d["applied"].items()}
        else:
            self.applied = {}
        if isinstance(d.get("download_dir"), str) and d["download_dir"]:
            self.download_dir = d["download_dir"]
        if isinstance(d.get("seen_version"), str):
            self.seen_version = d["seen_version"]
        if isinstance(d.get("smooth_scroll"), bool):
            self.smooth_scroll = d["smooth_scroll"]
        if d.get("cpu_temp_mode") in ("average", "per_core"):
            self.cpu_temp_mode = d["cpu_temp_mode"]
        if d.get("caption_style") in ("windows", "mac"):
            self.caption_style = d["caption_style"]
        if isinstance(d.get("ui_scale"), (int, float)) and not isinstance(d["ui_scale"], bool) and 0.75 <= d["ui_scale"] <= 2.0:
            self.ui_scale = float(d["ui_scale"])
        gamma_ok = lambda g: type(g) is int and 40 <= g <= 280
        contrast_ok = lambda c: type(c) is int and 0 <= c <= 100
        if gamma_ok(d.get("nvidia_gamma")) and contrast_ok(d.get("nvidia_contrast")):
            self.legacy_display = (d["nvidia_gamma"], d["nvidia_contrast"])
        if isinstance(d.get("nvidia_displays"), dict):
            self.nvidia_displays = {
                k: {"gamma": v["gamma"], "contrast": v["contrast"],
                    "brightness": v["brightness"] if contrast_ok(v.get("brightness")) else 50}
                for k, v in d["nvidia_displays"].items()
                if isinstance(k, str) and isinstance(v, dict)
                and gamma_ok(v.get("gamma")) and contrast_ok(v.get("contrast"))}
        if isinstance(d.get("bug_times"), list):
            self.bug_times = [float(t) for t in d["bug_times"] if isinstance(t, (int, float))][-20:]
        ws = d.get("window")
        if isinstance(ws, list) and len(ws) == 2 and all(isinstance(x, int) for x in ws):
            self.win_size = ws
        return True

    def save(self, path=None):
        path = path or self.path
        try:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as f:
                json.dump({"applied": self.applied,
                           "download_dir": self.download_dir,
                           "smooth_scroll": self.smooth_scroll,
                           "cpu_temp_mode": self.cpu_temp_mode,
                           "ui_scale": self.ui_scale,
                           "caption_style": self.caption_style,
                           "nvidia_displays": self.nvidia_displays,
                           "bug_times": self.bug_times,
                           "seen_version": self.seen_version,
                           "window": self.win_size}, f, indent=2)
            return True
        except OSError:
            return False


def lerp(a, b, t):
    return a + (b - a) * t


CORNER_SMOOTHING = 1.0


def squircle(rect, radius, smoothing=CORNER_SMOOTHING):
    rect = QRectF(rect)
    w, h = rect.width(), rect.height()
    budget = min(w, h) / 2.0
    r = max(0.0, min(float(radius), budget))
    path = QPainterPath()
    if r <= 0.0:
        path.addRect(rect)
        return path
    s = max(0.0, min(smoothing, budget / r - 1.0))
    if s <= 0.0:
        path.addRoundedRect(rect, r, r)
        return path
    p = min((1.0 + s) * r, budget)
    m = math.radians(90.0 * (1.0 - s))
    arc = math.sin(m / 2.0) * r * math.sqrt(2.0)
    alpha = (math.pi / 2.0 - m) / 2.0
    c = r * math.tan(alpha / 2.0) * math.cos(math.radians(45.0 * s))
    beta = math.radians(45.0 * s)
    d = c * math.tan(beta)
    b = (p - arc - c - d) / 3.0
    a = 2.0 * b
    k = 4.0 / 3.0 * math.tan(m / 4.0) * r
    t1 = beta + m
    p2 = (a + b + c, d)
    p3 = (p2[0] + arc, p2[1] + arc)
    local = (
        ((a, 0.0), (a + b, 0.0), p2),
        ((p2[0] + k * math.cos(beta), p2[1] + k * math.sin(beta)),
         (p3[0] - k * math.cos(t1), p3[1] - k * math.sin(t1)), p3),
        ((p3[0] + d, p3[1] + c), (p3[0] + d, p3[1] + b + c), (p3[0] + d, p3[1] + a + b + c)),
    )
    x0, y0, x1, y1 = rect.left(), rect.top(), rect.right(), rect.bottom()
    starts = ((x1 - p, y0), (x1, y1 - p), (x0 + p, y1), (x0, y0 + p))
    turns = (lambda x, y: (x, y), lambda x, y: (-y, x), lambda x, y: (-x, -y), lambda x, y: (y, -x))
    path.moveTo(*starts[0])
    for i in range(4):
        sx, sy = starts[i]
        for curve in local:
            pts = [QPointF(sx + turns[i](x, y)[0], sy + turns[i](x, y)[1]) for x, y in curve]
            path.cubicTo(*pts)
        if i < 3:
            path.lineTo(*starts[i + 1])
    path.closeSubpath()
    return path


class SquircleOutline(QWidget):
    def __init__(self, host, radius, color=BORDER):
        super().__init__(host)
        self.radius = radius
        self.color = QColor(color)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        host.installEventFilter(self)
        host._outline = self
        self.setGeometry(host.rect())
        self.raise_()

    def eventFilter(self, obj, event):
        if event.type() in (QEvent.Resize, QEvent.Show):
            self.setGeometry(obj.rect())
            self.raise_()
        return False

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(self.color, 1))
        p.drawPath(squircle(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), self.radius - 0.5))


class SquircleLineEdit(QLineEdit):
    def __init__(self, radius=9, fill="#101010", border="#1a1a1a"):
        super().__init__()
        self.radius = radius
        self.fill, self.border = QColor(fill), QColor(border)

    def paint_frame(self):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        hair = 1.0 / self.devicePixelRatioF()
        line = device_snap(self, QRectF(self.rect()))
        p.fillPath(squircle(line.adjusted(-hair / 2, -hair / 2, hair / 2, hair / 2), self.radius), self.fill)
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(self.border, hair))
        p.drawPath(squircle(line, self.radius - 0.5))
        p.end()

    def paintEvent(self, e):
        self.paint_frame()
        super().paintEvent(e)


class CenteredLineEdit(SquircleLineEdit):
    """Draws its text, selection and caret itself, centred by the visible glyph shapes, so the digits keep one weight and sit in the middle of the box whether or not the field is being edited."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._blink = True
        self._blinker = QTimer(self)
        self._blinker.setInterval(max(200, QApplication.cursorFlashTime() // 2))
        self._blinker.timeout.connect(self._toggle_blink)
        self.cursorPositionChanged.connect(lambda *_: self._restart_blink())

    def _toggle_blink(self):
        self._blink = not self._blink
        self.update()

    def _restart_blink(self):
        self._blink = True
        if self.hasFocus():
            self._blinker.start()
        self.update()

    def focusInEvent(self, e):
        super().focusInEvent(e)
        self._restart_blink()

    def focusOutEvent(self, e):
        super().focusOutEvent(e)
        self._blinker.stop()
        self.update()

    def paintEvent(self, e):
        self.paint_frame()
        text = self.text()
        font = self.font()
        fm = QFontMetricsF(font)
        dpr = self.devicePixelRatioF()
        path = QPainterPath()
        path.addText(0, 0, font, text)
        ref = QPainterPath()
        ref.addText(0, 0, font, text or "0")
        ink = ref.boundingRect()
        if text:
            cx = self.width() / 2.0 - ink.center().x()
        else:
            cx = self.width() / 2.0
        x = round(cx * dpr) / dpr
        y = round((self.height() / 2.0 - ink.center().y()) * dpr) / dpr
        path.translate(x, y)
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        selected = self.hasSelectedText()
        if selected and self.hasFocus():
            start = self.selectionStart()
            end = start + len(self.selectedText())
            x1 = x + fm.horizontalAdvance(text[:start])
            x2 = x + fm.horizontalAdvance(text[:end])
            p.fillRect(QRectF(x1, 6, x2 - x1, self.height() - 12), QColor("#444444"))
        p.fillPath(path, QColor(TEXT))
        if self.hasFocus() and self._blink and not selected:
            cur = round((x + fm.horizontalAdvance(text[:self.cursorPosition()])) * dpr) / dpr
            half = fm.height() * 0.45
            p.setPen(QPen(QColor(TEXT), 1.0 / dpr))
            p.drawLine(QPointF(cur, self.height() / 2.0 - half), QPointF(cur, self.height() / 2.0 + half))
        p.end()


def draw_spotlight(p, path, rect, center, strength, radius, alpha):
    """Hover highlight: a soft white wash over the whole shape (clipped to `path`), faded by `strength` (0..1).
    Buttons, the closed dropdown and the dropdown rows all use this so they share one highlight look.
    `center` and `radius` are unused now (the old cursor-following glow) and kept so callers stay as they are."""
    if strength <= 0.001:
        return
    p.save()
    p.setClipPath(path)
    p.fillRect(rect, hover_color(strength))
    p.restore()


BUTTON_GLOW, DROPDOWN_GLOW = 17, 14
HOVER_WASH = 7
HOVER_IN_MS = 200
HOVER_OUT_MS = 340
HOVER_CURVE = QEasingCurve.OutCubic


HOVER_MAX_LIT = 3
HOVER_EVICT_MS = 140
HOVER_LIT = []


def hover_level(anim):
    try:
        v = anim.currentValue()
        return float(v) if v is not None else 0.0
    except (RuntimeError, TypeError, ValueError):
        return 0.0


def hover_end(anim):
    try:
        v = anim.endValue()
        return float(v) if v is not None else 0.0
    except (RuntimeError, TypeError, ValueError):
        return 0.0


def hover_go(anim, current, end, ms=None):
    anim.stop()
    if end > current:
        alive = []
        for a in HOVER_LIT:
            try:
                if a is not anim and (hover_level(a) > 0.003 or a.state() == QAbstractAnimation.Running):
                    alive.append(a)
            except RuntimeError:
                continue
        alive.append(anim)
        while len(alive) > HOVER_MAX_LIT:
            fading = [a for a in alive[:-1] if hover_end(a) <= 0.0]
            if not fading:
                break
            old = fading[0]
            alive.remove(old)
            try:
                hover_go(old, hover_level(old), 0.0, HOVER_EVICT_MS)
            except RuntimeError:
                pass
        HOVER_LIT[:] = alive
    anim.setDuration(ms if ms is not None else (HOVER_IN_MS if end > current else HOVER_OUT_MS))
    anim.setEasingCurve(HOVER_CURVE)
    anim.setStartValue(current)
    anim.setEndValue(end)
    anim.start()


def hover_color(level, scale=1.0):
    c = QColor("#101010")
    c.setAlphaF(max(0.0, min(1.0, scale * level)))
    return c


def paint_hover(p, shape, level, scale=1.0):
    if level <= 0.001:
        return
    if isinstance(shape, QPainterPath):
        p.fillPath(shape, hover_color(level, scale))
    else:
        p.fillRect(shape, hover_color(level, scale))


class HoverFade(QVariantAnimation):
    def __init__(self, owner):
        super().__init__(owner)
        self.owner = owner
        self.level = 0.0
        self.valueChanged.connect(self.step)

    def step(self, v):
        self.level = float(v)
        self.owner.update()

    def to(self, end):
        hover_go(self, self.level, end)

    def enter(self):
        self.to(1.0)

    def leave(self):
        self.to(0.0)


class AnimButton(QPushButton):
    """Base for custom-painted buttons: animated hover and a small press 'squish'."""

    def __init__(self, text=""):
        super().__init__(text)
        self._hover = 0.0
        self._press = 0.0
        self._cursor_pos = QPointF()
        self.setCursor(Qt.PointingHandCursor)
        self.setMouseTracking(True)
        self.a_hover = QPropertyAnimation(self, b"hover", self)
        self.a_press = QPropertyAnimation(self, b"press", self)
        self.a_cursor = QPropertyAnimation(self, b"cursorPosition", self)
        self.a_cursor.setDuration(100)
        self.a_cursor.setEasingCurve(QEasingCurve.OutCubic)
        self.pressed.connect(lambda: self.go(self.a_press, 1.0, 120, QEasingCurve.OutCubic))
        self.released.connect(lambda: self.go(self.a_press, 0.0, 280, QEasingCurve.OutCubic))

    def go(self, anim, end, ms, curve=QEasingCurve.OutCubic):
        anim.stop()
        anim.setDuration(ms)
        anim.setEasingCurve(curve)
        anim.setStartValue(self.property(bytes(anim.propertyName()).decode()))
        anim.setEndValue(end)
        anim.start()

    def get_hover(self):
        return self._hover

    def set_hover(self, v):
        self._hover = v
        self.update()

    def get_press(self):
        return self._press

    def set_press(self, v):
        self._press = v
        self.update()

    def get_cursor_position(self):
        return self._cursor_pos

    def set_cursor_position(self, pos):
        self._cursor_pos = pos
        self.update()

    hover = Property(float, get_hover, set_hover)
    press = Property(float, get_press, set_press)
    cursorPosition = Property(QPointF, get_cursor_position, set_cursor_position)

    def enterEvent(self, e):
        self.snap_cursor(e.position())
        hover_go(self.a_hover, self._hover, 1.0)
        super().enterEvent(e)

    def leaveEvent(self, e):
        hover_go(self.a_hover, self._hover, 0.0)
        super().leaveEvent(e)

    def mouseMoveEvent(self, e):
        self.go(self.a_cursor, QPointF(e.position()), 240, QEasingCurve.OutCubic)
        super().mouseMoveEvent(e)

    def snap_cursor(self, pos):
        self.a_cursor.stop()
        self.set_cursor_position(QPointF(pos))

    def spotlight(self, p, path, radius, alpha):
        draw_spotlight(p, path, self.rect(), self._cursor_pos, self._hover, radius, alpha)

    def squish(self, p, strength=0.035):
        c = QRectF(self.rect()).center()
        s = 1.0 - strength * max(self._press, 0.0)
        p.translate(c)
        p.scale(s, s)
        p.translate(-c)


class LogView(QTextEdit):
    """Log box. Task headers ("== Name"), their detail lines, failures and the "Completed @ HH:MM:SS" line that closes each are styled and spaced apart so
    each item reads as its own group. The Copy and Clear buttons are plain widgets: the page places them. It is
    a QTextEdit rather than a QPlainTextEdit because that one scrolls a whole line at a time, so wheel scrolling
    could not be eased."""
    HEADER, DETAIL, FAILED, DONE = (242, 242, 242), (160, 160, 160), (240, 124, 124), (122, 200, 146)
    PAD_X, PAD_Y, GAP, HINT_W, GUTTER = 16, 14, 6, 92, 10

    def __init__(self, clearable=True):
        super().__init__()
        self.setObjectName("logView")
        self.setAcceptRichText(False)
        SquircleOutline(self, 12)
        self.copy_btn = Button("Copy")
        self.clear_btn = Button("Clear")
        for b in (self.copy_btn, self.clear_btn):
            b.setCursor(Qt.PointingHandCursor)
            b.setFixedWidth(88)
        self.clear_btn.setVisible(clearable)
        self.copy_label = "Copy"
        self.copy_btn.clicked.connect(self.copy_all)
        self.clear_btn.clicked.connect(self.reset)
        self._hover, self._copied, self._copy_id = None, None, 0
        self._levels, self._anims = {}, {}
        self.hint_font = QFont(QApplication.font())
        self.hint_font.setPixelSize(13)
        self.setMouseTracking(True)
        self.viewport().setMouseTracking(True)
        self.document().setDocumentMargin(self.PAD_Y)
        self.verticalScrollBar().valueChanged.connect(lambda _=0: self.refresh_hover())

    # One log "item" is a task header with its detail lines and the "Completed @" / "Failed @" line that closes
    # it; loose lines after a closing line form an item of their own. Hovering an item lights it up with a
    # "Click to copy" hint, and clicking anywhere on it copies it.
    @staticmethod
    def is_closing(text):
        return text.startswith("Completed @") or text.startswith("Failed @")

    def is_item_start(self, block):
        if block.text().startswith((HEADER_MARK, "== ")):
            return True
        prev = block.previous()
        return (not prev.isValid()) or self.is_closing(prev.text())

    def item_range(self, block):
        start = block
        while not self.is_item_start(start):
            start = start.previous()
        end = block
        while not self.is_closing(end.text()):
            nxt = end.next()
            if not nxt.isValid() or self.is_item_start(nxt):
                break
            end = nxt
        return start.position(), end.position() + end.length() - 1

    def item_at(self, pos):
        """The item under a viewport point, or None over empty space below the text."""
        if self.document().isEmpty() or pos.y() + self.verticalScrollBar().value() > self.document().size().height():
            return None
        item = self.item_range(self.cursorForPosition(pos).block())
        r = self.box_rect(item)
        return item if r is not None and r.contains(QPointF(pos)) else None

    def fade(self, item, end, ms):
        old = self._anims.pop(item, None)
        if old is not None:
            old.stop()
        anim = QVariantAnimation(self)
        anim.setEasingCurve(QEasingCurve.OutCubic)
        anim.setDuration(ms)
        anim.setStartValue(self._levels.get(item, 0.0))
        anim.setEndValue(end)
        anim.valueChanged.connect(lambda v, item=item: self.set_level(item, float(v)))
        anim.finished.connect(lambda item=item, anim=anim: self.fade_done(item, anim))
        self._anims[item] = anim
        anim.start()

    def set_level(self, item, v):
        self._levels[item] = v
        self.viewport().update()

    def fade_done(self, item, anim):
        if self._anims.get(item) is anim:
            del self._anims[item]
            if self._levels.get(item, 0.0) <= 0.001:
                self._levels.pop(item, None)
        anim.deleteLater()

    def refresh_hover(self):
        if QApplication.mouseButtons() & Qt.LeftButton or not self.viewport().underMouse():
            return
        self.set_hover(self.item_at(self.viewport().mapFromGlobal(QCursor.pos())))

    def set_hover(self, item):
        if item != self._hover:
            prev, self._hover = self._hover, item
            self.viewport().setCursor(Qt.PointingHandCursor if item else Qt.IBeamCursor)
            if prev is not None:
                self.fade(prev, 0.0, 200 if item is not None else 240)
            if item is not None:
                self.fade(item, 1.0, 160)
            self.viewport().update()

    def reset(self):
        for anim in list(self._anims.values()):
            anim.stop()
        self._anims.clear()
        self._levels.clear()
        self._hover = self._copied = None
        self.clear()

    def _rect_at(self, pos):
        cur = QTextCursor(self.document())
        cur.setPosition(min(pos, max(0, self.document().characterCount() - 1)))
        return self.cursorRect(cur)

    def box_rect(self, item):
        """An item as one uniform rounded box spanning the full width, in viewport coordinates."""
        if item is None or item[1] > self.document().characterCount():
            return None
        top = self._rect_at(item[0]).top() - self.PAD_Y
        bottom = self._rect_at(item[1]).bottom() + self.PAD_Y
        bar = self.verticalScrollBar()
        gutter = self.GUTTER if bar.maximum() > bar.minimum() else 0
        return QRectF(0, top, self.viewport().width() - gutter, bottom - top)

    def paintEvent(self, e):
        p = QPainter(self.viewport())
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        for item, level in list(self._levels.items()):
            if level > 0.001:
                r = self.box_rect(item)
                if r is not None:
                    p.setBrush(hover_color(level))
                    p.drawPath(squircle(r, 14))
        p.end()
        super().paintEvent(e)
        hints = []
        if self._copied is not None:
            hints.append((self._copied, "Copied", QColor("#7ee0a0")))
        if self._hover is not None and self._hover != self._copied:
            hints.append((self._hover, "Click to copy", QColor(MUTED)))
        if hints:
            q = QPainter(self.viewport())
            q.setRenderHint(QPainter.TextAntialiasing)
            q.setFont(self.hint_font)
            for item, text, color in hints:
                r = self.box_rect(item)
                if r is None:
                    continue
                line = self._rect_at(item[0])
                q.setPen(color)
                q.drawText(QRectF(r.right() - self.PAD_X - self.HINT_W, line.top(), self.HINT_W, line.height()),
                           Qt.AlignRight | Qt.AlignVCenter, text)
            q.end()

    def copy_item(self, item=None):
        """Copy the given item, else the hovered one, and show "Copied" on it for a moment."""
        item = item if item is not None else self._hover
        if item is None:
            return
        cur = QTextCursor(self.document())
        cur.setPosition(item[0])
        cur.setPosition(min(item[1], max(0, self.document().characterCount() - 1)), QTextCursor.KeepAnchor)
        QApplication.clipboard().setText(cur.selection().toPlainText())
        self._copied = item
        self._copy_id += 1
        copy_id = self._copy_id
        self.fade(item, 1.0, 60)
        QTimer.singleShot(1200, lambda: self.copy_done(copy_id))
        self.viewport().update()

    def copy_done(self, copy_id):
        if isValid(self) and self._copy_id == copy_id:
            self._copied = None
            self.viewport().update()

    def keyPressEvent(self, e):
        if self._hover is not None and e.matches(QKeySequence.Copy) and not self.textCursor().hasSelection():
            self.copy_item()
            return
        super().keyPressEvent(e)

    def leaveEvent(self, e):
        self.set_hover(None)
        super().leaveEvent(e)

    def mouseMoveEvent(self, e):
        super().mouseMoveEvent(e)
        if not (e.buttons() & Qt.LeftButton):
            self.set_hover(self.item_at(e.position().toPoint()))

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            item = self.item_at(e.position().toPoint())
            if item is not None:
                self.copy_item(item)
                e.accept()
                return
        super().mousePressEvent(e)

    def mouseDoubleClickEvent(self, e):
        self.mousePressEvent(e)

    def line_formats(self, text, first, after_close=False):
        """Block and character format for one log line."""
        bf, cf = QTextBlockFormat(), QTextCharFormat()
        gap = 2 * self.PAD_Y + self.GAP
        side = self.PAD_X - self.PAD_Y
        lead = gap if after_close and not first else None
        bf.setRightMargin(side)
        if text.startswith((HEADER_MARK, "== ")):
            bf.setLeftMargin(side)
            bf.setRightMargin(side + self.HINT_W + 14)
            bf.setTopMargin(0 if first else gap)
            bf.setBottomMargin(5)
            cf.setForeground(QBrush(QColor(*self.HEADER)))
            cf.setFontWeight(QFont.DemiBold)
        elif text.startswith("FAILED"):
            bf.setLeftMargin(side + 14)
            bf.setTopMargin(lead if lead is not None else 2)
            bf.setBottomMargin(2)
            cf.setForeground(QBrush(QColor(*self.FAILED)))
        elif self.is_closing(text):
            bf.setLeftMargin(side + 14)
            bf.setTopMargin(lead if lead is not None else 4)
            bf.setBottomMargin(2)
            cf.setForeground(QBrush(QColor(*(self.DONE if text.startswith("Completed") else self.FAILED))))
        else:
            bf.setLeftMargin(side + 14)
            bf.setTopMargin(lead if lead is not None else 0)
            bf.setBottomMargin(2)
            cf.setForeground(QBrush(QColor(*self.DETAIL)))
        return bf, cf

    def appendPlainText(self, text):
        bar = self.verticalScrollBar()
        follow = bar.value() >= bar.maximum() - 4
        cursor = QTextCursor(self.document())
        cursor.movePosition(QTextCursor.End)
        for line in str(text).split("\n"):
            first = self.document().isEmpty()
            after_close = not first and self.is_closing(self.document().lastBlock().text())
            try:
                bf, cf = self.line_formats(line, first, after_close)
            except Exception:
                # Styling must never swallow a log line: fall back to plain text.
                if not first:
                    cursor.insertBlock()
                cursor.insertText(line)
                continue
            if first:
                cursor.setBlockFormat(bf)
            else:
                cursor.insertBlock(bf, cf)
            cursor.insertText(line, cf)
        if follow:
            bar.setValue(bar.maximum())
        self.refresh_hover()

    def flash_copied(self):
        self.copy_btn.setText("Copied")
        QTimer.singleShot(1200, lambda: self.copy_btn.setText(self.copy_label))

    def copy_all(self):
        QApplication.clipboard().setText(self.toPlainText())
        self.flash_copied()


ICON_INK_CACHE = {}


def icon_ink(icon):
    """(left, width) of the icon's visible pixels as fractions of its box, so layout ignores blank margins."""
    key = icon.cacheKey()
    if key not in ICON_INK_CACHE:
        img = icon.pixmap(QSize(48, 48)).toImage()
        cols = [x for x in range(img.width()) if any(img.pixelColor(x, y).alpha() > 40 for y in range(img.height()))]
        ICON_INK_CACHE[key] = ((cols[0] / img.width(), (cols[-1] + 1 - cols[0]) / img.width())
                               if cols else (0.0, 1.0))
    return ICON_INK_CACHE[key]


class Button(AnimButton):
    inert = False
    warns = False   # clickable, but shows the tip too
    TIP_TEXT = "Item cannot be reverted"
    KINDS = {
        "ghost": dict(base=(20, 20, 20), text=(226, 226, 226), size=15, weight=QFont.Normal,
                      px=22, py=11, r=11, dis=(13, 13, 13), dis_text=(90, 90, 90)),
    }
    KINDS["pill"] = KINDS["ghost"]

    def __init__(self, text, kind="ghost"):
        super().__init__(text)
        self.k = self.KINDS[kind]
        self.kind = kind
        self.backdrop = None
        f = QFont(self.font())
        f.setPixelSize(self.k["size"])
        f.setWeight(self.k["weight"])
        self.setFont(f)
        self.setIconSize(QSize(18, 18))
        self._enable = 1.0 if self.isEnabled() else 0.0
        self._busy, self._finishing = False, False
        self.lifted, self._applied_lift, self._prev_lift = False, False, False
        self._pending = None
        self._mix, self._known, self._fill = 0.0, 0.0, 0.0
        self._fill_target, self._hold_until, self._last_tick = None, 0.0, 0.0
        self.ticker = QTimer(self)
        self.ticker.setInterval(16)
        self.ticker.timeout.connect(self._tick)
        self.a_enable = QPropertyAnimation(self, b"enableMix", self)
        self._swap, self._prev = 1.0, None
        self.a_swap = QVariantAnimation(self)
        self.a_swap.setDuration(300)
        self.a_swap.setStartValue(0.0)
        self.a_swap.setEndValue(1.0)
        self.a_swap.setEasingCurve(QEasingCurve.InOutSine)
        self.a_swap.valueChanged.connect(self._set_swap)

    def _set_swap(self, v):
        self._swap = float(v)
        self.update()

    def set_inert(self, inert):
        self.inert = inert
        self.setFocusPolicy(Qt.NoFocus if inert else Qt.StrongFocus)
        self.setCursor(Qt.ArrowCursor if inert else Qt.PointingHandCursor)
        if inert:
            hover_go(self.a_hover, self._hover, 0.0)
        else:
            self.hide_tip()
        self.update()

    def show_tip(self):
        at = QCursor.pos()
        tip_for(self, "_tip", self.TIP_TEXT).show_at(at.x(), at.y())

    def hide_tip(self):
        tip = getattr(self, "_tip", None)
        if tip is not None and isValid(tip):
            tip.dismiss()

    def tip_due(self):
        if (self.inert or self.warns) and self.underMouse():
            self.show_tip()

    def enterEvent(self, e):
        if self.inert:
            QTimer.singleShot(150, self.tip_due)
            QPushButton.enterEvent(self, e)
            return
        if self.warns:
            QTimer.singleShot(150, self.tip_due)
        super().enterEvent(e)

    def leaveEvent(self, e):
        self.hide_tip()
        super().leaveEvent(e)

    def mouseMoveEvent(self, e):
        if self.inert:
            QPushButton.mouseMoveEvent(self, e)
            return
        super().mouseMoveEvent(e)

    def mousePressEvent(self, e):
        if self.inert:
            e.accept()
            return
        self.hide_tip()
        super().mousePressEvent(e)

    def _content_key(self):
        return (self.text(), self.icon().cacheKey())

    def _begin_swap(self, before):
        if not hasattr(self, "a_swap") or not self.isVisible() or before == self._content_key():
            return
        # setText and setIcon arrive back to back: keep the first "before". A later change restarts the swap.
        if self.a_swap.state() == QAbstractAnimation.Running and self.a_swap.currentTime() == 0:
            return
        self.a_swap.stop()
        self._prev, self._swap = (before[0], self._prev_icon), 0.0
        self.a_swap.start()

    def setText(self, text):
        if self._finishing and text != self.text():
            self._pending = (text, self.lifted)
            return
        before, self._prev_icon = (self.text(), self.icon().cacheKey()), self.icon()
        if text != before[0]:
            self._prev_lift, self._applied_lift = self._applied_lift, self.lifted
        super().setText(text)
        self._begin_swap(before)

    def setIcon(self, icon):
        before, self._prev_icon = (self.text(), self.icon().cacheKey()), self.icon()
        super().setIcon(icon)
        self._begin_swap(before)

    def get_enable(self):
        return self._enable

    def set_enable(self, v):
        self._enable = v
        self.update()

    enableMix = Property(float, get_enable, set_enable)

    def changeEvent(self, e):
        if e.type() == QEvent.EnabledChange:
            self.go(self.a_enable, 1.0 if self.isEnabled() else 0.0, 320, QEasingCurve.OutSine)
        super().changeEvent(e)

    def flush_pending(self):
        if self._pending is not None:
            text, lifted = self._pending
            self._pending = None
            self.lifted = lifted
            self.setText(text)

    def show_progress(self, value):
        self._pending = None
        if not self._busy:
            self._busy = True
            self._fill = 0.0
            self._known = 0.0
        self._finishing = False
        self._fill_target = None if value is None or value < 0 else min(1.0, float(value))
        self._start_ticks()

    def end_progress(self, done):
        if not self._busy:
            return
        if done and self._fill_target is not None:
            self._fill_target = 1.0
            if not self._finishing:
                self._finishing = True
                self._hold_until = 0.0
        else:
            self._busy = False
            self._finishing = False
            self.flush_pending()
        self._start_ticks()

    def _start_ticks(self):
        if not self.ticker.isActive():
            self._last_tick = time.monotonic()
            self.ticker.start()

    def _tick(self):
        now = time.monotonic()
        dt = min(0.05, max(0.0, now - self._last_tick))
        self._last_tick = now

        def ease(cur, target, tau):
            return cur + (target - cur) * (1.0 - math.exp(-dt / tau))

        if self._busy:
            target = self._fill_target
            if target is not None:
                self._fill = ease(self._fill, target, 0.07 if self._finishing else 0.14)
            self._known = ease(self._known, 1.0 if target is not None else 0.0, 0.09)
            if self._finishing and self._fill >= 0.996:
                self._fill = 1.0
                if not self._hold_until:
                    self._hold_until = now + 0.15
                elif now >= self._hold_until:
                    self._busy = False
                    self._finishing = False
                    self.flush_pending()
        self._mix = ease(self._mix, 1.0 if self._busy else 0.0, 0.07)
        if self._busy and self._mix > 0.998:
            self._mix = 1.0
        if not self._busy and self._mix < 0.003:
            self._mix, self._known, self._fill = 0.0, 0.0, 0.0
            self.ticker.stop()
        self.update()

    def paint_progress(self, p, path, r):
        getattr(self, "paint_bar_" + PROGRESS_STYLE)(p, path, r)

    BAR_GAP, BAR_H = 6.0, 2.0

    def text_lift(self):
        if PROGRESS_STYLE != "inset":
            return 0.0
        return (self.BAR_GAP + self.BAR_H) / 2.0 - 0.75

    def bar_motion(self):
        t = (time.monotonic() * 0.7) % 1.0
        return t * t * (3 - 2 * t)

    def draw_bar(self, p, left, width, y, bh, track, strong, clip=None):
        mix, known, fill = self._mix, self._known, self._fill
        box = QRectF(left, y, width, bh)
        if clip is None:
            clip = QPainterPath()
            clip.addRoundedRect(box, bh / 2, bh / 2)
        p.save()
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setClipPath(clip)
        p.setBrush(QColor(255, 255, 255, int(track * mix)))
        p.drawRect(box)
        if known < 0.999:
            seg = width * 0.3
            p.setBrush(QColor(255, 255, 255, int(strong * mix * (1.0 - known))))
            p.drawRoundedRect(QRectF(left - seg + (width + seg) * self.bar_motion(), y, seg, bh), bh / 2, bh / 2)
        if known > 0.001:
            p.setBrush(QColor(255, 255, 255, int(strong * mix * known)))
            p.drawRoundedRect(QRectF(left - bh, y, bh + width * fill, bh), bh / 2, bh / 2)
        p.restore()

    def paint_bar_bottom(self, p, path, r):
        w, h = r.width(), r.height()
        self.draw_bar(p, 0.0, w, h - 3.0, 3.0, 14, 170, path)

    def paint_bar_inset(self, p, path, r):
        w, h = r.width(), r.height()
        cap = QFontMetrics(self.font()).capHeight()
        self.draw_bar(p, 14.0, w - 28.0, h / 2.0 + cap / 2.0 + self.BAR_GAP - self.text_lift(), self.BAR_H, 44, 200)

    def paint_bar_underline(self, p, path, r):
        w, h = r.width(), r.height()
        fm = QFontMetrics(self.font())
        tw = fm.horizontalAdvance("Cancel")
        self.draw_bar(p, (w - tw) / 2.0, float(tw), h / 2.0 + fm.height() / 2.0, 1.5, 22, 190)

    def paint_bar_fill(self, p, path, r):
        w, h = r.width(), r.height()
        mix, known, fill = self._mix, self._known, self._fill
        p.save()
        p.setClipPath(path)
        p.setPen(Qt.NoPen)
        if known < 0.999:
            seg = w * 0.4
            p.setBrush(QColor(255, 255, 255, int(8 * mix * (1.0 - known))))
            p.drawRect(QRectF(-seg + (w + seg) * self.bar_motion(), 0, seg, h))
        if known > 0.001:
            p.setBrush(QColor(255, 255, 255, int(11 * mix * known)))
            p.drawRect(QRectF(0, 0, w * fill, h))
        p.restore()

    def paint_bar_outline(self, p, path, r):
        w, h = r.width(), r.height()
        mix, known, fill = self._mix, self._known, self._fill
        inset, pw = 0.75, 1.5
        rr = self.k["r"] - inset
        x0, y0, x1, y1 = inset, inset, w - inset, h - inset
        ring = QPainterPath()
        ring.moveTo((x0 + x1) / 2, y0)
        ring.lineTo(x1 - rr, y0)
        ring.arcTo(QRectF(x1 - 2 * rr, y0, 2 * rr, 2 * rr), 90, -90)
        ring.lineTo(x1, y1 - rr)
        ring.arcTo(QRectF(x1 - 2 * rr, y1 - 2 * rr, 2 * rr, 2 * rr), 0, -90)
        ring.lineTo(x0 + rr, y1)
        ring.arcTo(QRectF(x0, y1 - 2 * rr, 2 * rr, 2 * rr), 270, -90)
        ring.lineTo(x0, y0 + rr)
        ring.arcTo(QRectF(x0, y0, 2 * rr, 2 * rr), 180, -90)
        ring.closeSubpath()
        total = ring.length()
        p.save()
        p.setRenderHint(QPainter.Antialiasing)
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(QColor(255, 255, 255, int(20 * mix)), pw))
        p.drawPath(ring)
        if known > 0.001 and fill * total > 0.5:
            pen = QPen(QColor(255, 255, 255, int(190 * mix * known)), pw)
            pen.setCapStyle(Qt.FlatCap)
            pen.setDashPattern([fill * total / pw, total * 2 / pw])
            p.setPen(pen)
            p.drawPath(ring)
        if known < 0.999:
            pen = QPen(QColor(255, 255, 255, int(190 * mix * (1.0 - known))), pw)
            pen.setCapStyle(Qt.FlatCap)
            pen.setDashPattern([total * 0.25 / pw, total * 0.75 / pw])
            pen.setDashOffset(-self.bar_motion() * total / pw)
            p.setPen(pen)
            p.drawPath(ring)
        p.restore()

    def sizeHint(self):
        fm = QFontMetrics(self.font())
        w = fm.horizontalAdvance(self.text().strip()) + self.k["px"] * 2
        if not self.icon().isNull():
            w += self.iconSize().width() + 11
        return QSize(w, fm.height() + self.k["py"] * 2)

    def paintEvent(self, _):
        k = self.k
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing | QPainter.SmoothPixmapTransform)
        on = self.isEnabled()
        lit = self.kind == "pill" and self.isChecked()
        if lit:
            base, text = (28, 28, 28), (226, 226, 226)
        else:
            base, text = k["base"], k["text"]
        # fade to the disabled colours rather than jumping, so the click flash is seen first
        e = self._enable
        base = tuple(d + (c - d) * e for c, d in zip(base, k["dis"]))
        text = tuple(int(d + (c - d) * e) for c, d in zip(text, k["dis_text"]))
        dark = 1.0 - 0.08 * self._press
        base = tuple(max(0, int(c * dark)) for c in base)
        r = QRectF(self.rect())
        hair = 1.0 / self.devicePixelRatioF()
        line = device_snap(self, r)
        path = QPainterPath()
        path.addPath(squircle(line.adjusted(-hair / 2, -hair / 2, hair / 2, hair / 2), k["r"]))
        p.save()
        self.squish(p)
        if self.kind == "pill" and self.backdrop and not lit and on:
            pm, src = self.backdrop
            p.setClipPath(path)
            p.fillPath(path, QColor(*(int(c) for c in base)))
            p.drawPixmap(r, pm, src)
            p.fillPath(path, QColor(*(int(c) for c in base), 110))
            p.setClipping(False)
        else:
            p.fillPath(path, QColor(*(int(c) for c in base)))
        if on and not lit:
            inner = QPainterPath()
            inner.addPath(squircle(r.adjusted(1, 1, -1, -1), k["r"] - 1))
            wash = QColor("#1b1b1b" if self.kind == "pill" else "#232323")
            wash.setAlphaF(max(0.0, min(1.0, self._hover)))
            p.fillPath(inner, wash)
        if self._mix > 0.002:
            self.paint_progress(p, path, r)
        edge = QPainterPath()
        edge.addPath(squircle(line, k["r"]))
        p.setPen(QPen(QColor("#1A1A1A"), hair))
        p.drawPath(edge)
        p.restore()
        p.setPen(QColor(*text))
        p.setFont(self.font())
        fm = QFontMetrics(self.font())

        def draw(label, icon, alpha, raised=False):
            if alpha <= 0.0:
                return
            p.save()
            p.translate(0, -self.text_lift() if raised else 0.0)
            p.setOpacity(alpha)
            label = label.strip()
            if icon is None or icon.isNull():
                p.drawText(QRectF(self.rect()), Qt.AlignCenter, label)
                p.restore()
                return
            # centre what is actually visible: the icon's drawn pixels, the gap and the letters themselves
            side, gap = self.iconSize().width(), 10
            left, width = icon_ink(icon)
            ink = fm.tightBoundingRect(label)
            x = (self.width() - (width * side + gap + ink.width())) / 2
            dpr = self.devicePixelRatioF()
            left_edge = round((x - left * side) * dpr) / dpr  # start on a whole screen pixel
            top = round((self.height() - side) / 2 * dpr) / dpr
            name = next((n for n, i in BUTTON_ICON_CACHE.items() if i.cacheKey() == icon.cacheKey()), None)
            if name:
                draw_button_icon(p, name, QRectF(left_edge, top, side, side), QColor(*text))
            else:
                icon.paint(p, QRect(round(left_edge), round(top), side, side))
            p.drawText(QRectF(x + width * side + gap - ink.x(), 0, ink.width() + ink.x() + 4, self.height()),
                       Qt.AlignVCenter | Qt.AlignLeft, label)
            p.restore()

        # a plain fade: the old label leaves as the new one arrives, with only a short overlap
        t = self._swap
        if t < 1.0 and self._prev is not None:
            draw(self._prev[0], self._prev[1], max(0.0, 1.0 - t / 0.55), self._prev_lift)
            draw(self.text(), self.icon(), max(0.0, (t - 0.35) / 0.65), self._applied_lift)
        else:
            draw(self.text(), self.icon(), 1.0, self._applied_lift)


class NavButton(AnimButton):
    def __init__(self, text, glyph):
        super().__init__(text)
        self.glyph = glyph
        self._sel = 0.0
        self.setCheckable(True)
        self.setFixedHeight(44)
        self.a_sel = QPropertyAnimation(self, b"sel", self)
        self.toggled.connect(self.on_toggled)
        f = QFont(self.font())
        f.setPixelSize(15)
        f.setWeight(QFont.Normal)
        self.setFont(f)

    def on_toggled(self, checked):
        self.go(self.a_sel, 1.0 if checked else 0.0, 220)
        if checked:
            hover_go(self.a_hover, self._hover, 0.0)

    def get_sel(self):
        return self._sel

    def set_sel(self, v):
        self._sel = v
        self.update()

    sel = Property(float, get_sel, set_sel)

    def enterEvent(self, e):
        hover_go(self.a_hover, self._hover, 1.0)
        QPushButton.enterEvent(self, e)

    def leaveEvent(self, e):
        hover_go(self.a_hover, self._hover, 0.0)
        QPushButton.leaveEvent(self, e)

    def mouseMoveEvent(self, e):
        QPushButton.mouseMoveEvent(self, e)

    def draw_content(self, p, c):
        p.setPen(c)
        name = NAV_ICON_NAMES.get(self.glyph)
        if name:
            draw_nav_icon(p, name, QRectF(18, (self.height() - 21) / 2, 21, 21), c)
        else:
            gf = QFont("Segoe Fluent Icons")
            gf.setPixelSize(20)
            p.setFont(gf)
            p.drawText(QRectF(16, 0, 24, self.height()), Qt.AlignCenter, self.glyph)
        p.setFont(self.font())
        p.drawText(QRectF(52, 0, self.width() - 60, self.height()), Qt.AlignVCenter | Qt.AlignLeft,
                   self.text().strip())

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing)
        v = int(lerp(122, 226, max(self._sel, self._hover * 0.8)))
        self.draw_content(p, QColor(v, v, v))

class SmoothScroller(QObject):
    """Eased wheel scrolling for any scroll area. Disabled globally via SmoothScroller.on."""
    on = True

    def __init__(self, area):
        super().__init__(area)
        self.bar = area.verticalScrollBar()
        self.pos = self.target = 0.0
        self.last = 0.0
        self.area = area
        self.timer = QTimer(self)
        self.timer.setTimerType(Qt.PreciseTimer)
        self.timer.timeout.connect(self.tick)
        area.viewport().installEventFilter(self)

    def eventFilter(self, _, e):
        if (e.type() == QEvent.Wheel and SmoothScroller.on and e.angleDelta().y() != 0
                and not e.modifiers() & Qt.ControlModifier):
            if not self.timer.isActive():
                self.pos = self.target = float(self.bar.value())
                self.last = time.monotonic()
                hz = self.area.screen().refreshRate() if self.area.screen() else 60.0
                self.timer.setInterval(max(4, int(1000 / max(hz, 30.0)) - 1))
            self.target = max(self.bar.minimum(), min(self.bar.maximum(), self.target - e.angleDelta().y() * 0.85))
            self.timer.start()
            e.accept()
            return True
        return False

    def tick(self):
        now = time.monotonic()
        dt = min(now - self.last, 0.05)
        self.last = now
        if abs(self.bar.value() - round(self.pos)) > 2:
            self.timer.stop()
            return
        d = self.target - self.pos
        if abs(d) < 0.5:
            self.pos = self.target
            self.timer.stop()
        else:
            self.pos += d * (1 - math.exp(-dt / 0.055))
        self.bar.setValue(round(self.pos))


class AppIcon(QWidget):
    def __init__(self, name, size=32):
        super().__init__()
        self.name, self.img = name, None
        self.setFixedSize(size, size)

    def set_image(self, img):
        dpr = self.devicePixelRatioF()
        side = max(1, round((self.width() - 12) * dpr))
        if max(img.width(), img.height()) > side:
            img = img.scaled(side, side, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        self.img = QPixmap.fromImage(img)
        self.img.setDevicePixelRatio(dpr)
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        r = QRectF(self.rect())
        path = QPainterPath()
        path.addPath(squircle(r, 9))
        grad = QLinearGradient(0, r.top(), 0, r.bottom())
        grad.setColorAt(0.0, QColor(96, 96, 100))
        grad.setColorAt(1.0, QColor(58, 58, 62))
        p.fillPath(path, QBrush(grad))
        p.setPen(QPen(QColor(255, 255, 255, 38), 1))
        p.setBrush(Qt.NoBrush)
        p.drawPath(squircle(r.adjusted(0.5, 0.5, -0.5, -0.5), 8.5))
        if self.img:
            p.setClipPath(path)
            target = r.adjusted(6, 6, -6, -6)
            logical = QSizeF(self.img.size()) / self.img.devicePixelRatio()
            logical.scale(target.size(), Qt.KeepAspectRatio)
            p.drawPixmap(QRectF(QPointF(target.center().x() - logical.width() / 2,
                                        target.center().y() - logical.height() / 2), logical),
                         self.img, QRectF(self.img.rect()))
        else:
            p.setPen(QColor(255, 255, 255, 235))
            f = p.font()
            f.setWeight(QFont.Medium)
            f.setPixelSize(15)
            p.setFont(f)
            p.drawText(r.adjusted(0, -1, 0, -1), Qt.AlignCenter, self.name[:1].upper())


class FooterLink(QWidget):
    """Small muted icon + text link for the About footer; brightens on hover."""

    def __init__(self, icon, text, url, tip=""):
        super().__init__()
        self.icon_name, self.label, self.url = icon, text, url
        self.fade = HoverFade(self)
        self.setCursor(Qt.PointingHandCursor)
        if tip:
            self.setToolTip(tip)
        f = QFont(self.font())
        f.setPixelSize(13)
        self.setFont(f)
        self.setFixedSize(23 + QFontMetrics(f).horizontalAdvance(text) + 2, 22)

    def enterEvent(self, e):
        self.fade.enter()
        super().enterEvent(e)

    def leaveEvent(self, e):
        self.fade.leave()
        super().leaveEvent(e)

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton and self.rect().contains(e.position().toPoint()):
            QDesktopServices.openUrl(QUrl(self.url))
        super().mouseReleaseEvent(e)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing)
        g = int(122 + 113 * self.fade.level)
        color = QColor(g, g, g)
        draw_link_icon(p, self.icon_name, QRectF(0, 3, 16, 16), color)
        p.setPen(color)
        p.setFont(self.font())
        p.drawText(QRectF(23, 0, self.width() - 23, self.height()), Qt.AlignVCenter | Qt.AlignLeft, self.label)


class Bar(QWidget):
    """Progress bar. Segment changes morph smoothly and set_scanning() fades in a moving shimmer."""

    def __init__(self):
        super().__init__()
        self.value = -1.0
        self.segments = []
        self._from = {}
        self._to = {}
        self._order = []
        self._morph = 1.0
        self._scan = 0.0
        self.scanning = False
        self.fade = 1.0
        self.setFixedHeight(5)
        self.track_color = "#1f1f1f"
        self.glide = QVariantAnimation(self)
        self.glide.setEasingCurve(QEasingCurve.OutCubic)
        self.glide.valueChanged.connect(self.show_glide)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update)
        self.morph_anim = QPropertyAnimation(self, b"morph", self)
        self.morph_anim.setDuration(600)
        self.morph_anim.setEasingCurve(QEasingCurve.InOutCubic)
        self.scan_anim = QPropertyAnimation(self, b"scan", self)
        self.scan_anim.setDuration(450)
        self.scan_anim.setEasingCurve(QEasingCurve.InOutCubic)
        self.scan_anim.finished.connect(self.sync_timer)

    def get_morph(self):
        return self._morph

    def set_morph(self, v):
        self._morph = v
        self.update()

    morph = Property(float, get_morph, set_morph)

    def get_scan(self):
        return self._scan

    def set_scan(self, v):
        self._scan = v
        self.update()

    scan = Property(float, get_scan, set_scan)

    def sync_timer(self):
        if (self.scanning or self._scan > 0.001 or self.value < 0) and not self.segments_only():
            if not self.timer.isActive():
                self.timer.start(16)
        else:
            self.timer.stop()

    def segments_only(self):
        return self.value >= 0 and not self.scanning and self._scan <= 0.001

    def set_value(self, v):
        self.glide.stop()
        self.value = v
        self.sync_timer()
        self.update()

    def show_glide(self, v):
        self.value = float(v)
        self.update()

    def glide_to(self, v, ms=240):
        if v < 0 or self.value < 0 or not self.isVisible():
            self.set_value(v)
            return
        if self.glide.state() == QVariantAnimation.Running and self.glide.endValue() == v:
            return
        self.glide.stop()
        self.glide.setDuration(ms)
        self.glide.setStartValue(self.value)
        self.glide.setEndValue(v)
        self.glide.start()

    def set_fade(self, v):
        self.fade = v
        self.update()

    def current(self):
        keys = list(dict.fromkeys(self._order))
        return {k: self._from.get(k, 0.0) + (self._to.get(k, 0.0) - self._from.get(k, 0.0)) * self._morph
                for k in keys}

    def set_segments(self, segments):
        """segments: [(fraction of the bar, color hex)] drawn left to right; morphs from the old look."""
        start = self.current()
        if not start and self.value >= 0:
            start = {"#ffffff": min(self.value, 1.0)}
        self._to = {color: fraction for fraction, color in segments}
        self._from = start
        self._order = [color for _, color in segments] + [k for k in start if k not in self._to]
        self.segments = segments
        self.morph_anim.stop()
        self._morph = 0.0
        self.morph_anim.setStartValue(0.0)
        self.morph_anim.setEndValue(1.0)
        self.morph_anim.start()
        self.sync_timer()

    def set_scanning(self, on):
        self.scanning = on
        self.scan_anim.stop()
        self.scan_anim.setStartValue(self._scan)
        self.scan_anim.setEndValue(1.0 if on else 0.0)
        self.scan_anim.start()
        self.sync_timer()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        track = QPainterPath()
        track.addRoundedRect(QRectF(0, 0, w, h), h / 2.0, h / 2.0)
        p.setOpacity(self.fade)
        p.fillPath(track, QColor(self.track_color))
        p.setClipPath(track)
        p.setPen(Qt.NoPen)
        p.setOpacity((1.0 - 0.5 * self._scan) * self.fade)
        if self._order:
            x = 0.0
            shown = [(c, w * f) for c, f in self.current().items() if w * f > 0.5]
            for n, (color, seg) in enumerate(shown):
                p.setBrush(QColor(color))
                p.drawRect(QRectF(x, 0, seg + (1 if n < len(shown) - 1 else 0), h))
                x += seg
            x = sum(seg for _, seg in shown)
        elif self.value >= 0:
            p.setBrush(QColor("#ffffff"))
            p.drawRect(QRectF(0, 0, w * min(self.value, 1.0), h))
        else:
            p.setBrush(QColor("#ffffff"))
            seg = w * 0.3
            x = (w + seg) * ((time.monotonic() * 0.8) % 1.0) - seg
            p.drawRect(QRectF(x, 0, seg, h))
        p.setOpacity(self.fade)
        if self._scan > 0.001:
            band = w * 0.35
            x = (w + band) * ((time.monotonic() * 0.7) % 1.0) - band
            g = QLinearGradient(x, 0, x + band, 0)
            peak = int(210 * self._scan)
            g.setColorAt(0.0, QColor(255, 255, 255, 0))
            g.setColorAt(0.5, QColor(255, 255, 255, peak))
            g.setColorAt(1.0, QColor(255, 255, 255, 0))
            p.setBrush(QBrush(g))
            p.drawRect(QRectF(0, 0, w, h))

class Toggle(QWidget):
    toggled = Signal(bool)
    W, H, INSET = 46, 26, 3
    OFF_TRACK, OFF_TRACK_HOVER = (20, 20, 20), (35, 35, 35)
    ON_TRACK, ON_TRACK_HOVER = (226, 226, 226), (240, 240, 240)
    OFF_EDGE, OFF_EDGE_HOVER, FOCUS_EDGE = (26, 26, 26), (50, 50, 50), (125, 125, 130)
    OFF_KNOB, OFF_KNOB_HOVER, ON_KNOB = (138, 138, 142), (184, 184, 188), (20, 20, 20)

    def __init__(self):
        super().__init__()
        self.on = False
        self._pos = 0.0
        self._press = 0.0
        self._down = False
        self._ring = False
        self.setFixedSize(self.W, self.H)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.TabFocus)
        self.setMouseTracking(True)
        self.anim = QPropertyAnimation(self, b"progress", self)
        self.anim.setDuration(340)
        self.anim.setEasingCurve(bezier_curve(0.32, 0.72, 0.0, 1.0))
        self.hov = HoverFade(self)
        self.a_press = QVariantAnimation(self)
        self.a_press.valueChanged.connect(self._set_press)

    def get_pos(self):
        return self._pos

    def set_pos(self, v):
        self._pos = v
        self.update()

    progress = Property(float, get_pos, set_pos)

    def _set_press(self, v):
        self._press = float(v)
        self.update()

    def _press_to(self, end, ms):
        self.a_press.stop()
        self.a_press.setDuration(ms)
        self.a_press.setEasingCurve(QEasingCurve.OutCubic)
        self.a_press.setStartValue(self._press)
        self.a_press.setEndValue(end)
        self.a_press.start()

    def set(self, on):
        self.on = on
        self.anim.stop()
        self.anim.setStartValue(self._pos)
        self.anim.setEndValue(1.0 if on else 0.0)
        self.anim.start()
        self.toggled.emit(on)

    def set_quiet(self, on):
        self.on = on
        self.anim.stop()
        self._pos = 1.0 if on else 0.0
        self.update()

    def enterEvent(self, e):
        if self.isEnabled():
            self.hov.enter()
        super().enterEvent(e)

    def leaveEvent(self, e):
        self.hov.leave()
        super().leaveEvent(e)

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton and self.isEnabled():
            self._down = True
            self._press_to(1.0, 120)

    def mouseReleaseEvent(self, e):
        if e.button() != Qt.LeftButton or not self._down:
            return
        self._down = False
        self._press_to(0.0, 280)
        if self.isEnabled() and self.rect().contains(e.position().toPoint()):
            self.set(not self.on)

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key_Space, Qt.Key_Return, Qt.Key_Enter) and not e.isAutoRepeat() and self.isEnabled():
            self.set(not self.on)
        else:
            super().keyPressEvent(e)

    def focusInEvent(self, e):
        self._ring = e.reason() in (Qt.TabFocusReason, Qt.BacktabFocusReason)
        self.update()
        super().focusInEvent(e)

    def focusOutEvent(self, e):
        self._ring = False
        self.update()
        super().focusOutEvent(e)

    def changeEvent(self, e):
        if e.type() == QEvent.EnabledChange:
            self.setCursor(Qt.PointingHandCursor if self.isEnabled() else Qt.ArrowCursor)
            if not self.isEnabled():
                self.hov.leave()
            self.update()
        super().changeEvent(e)

    @staticmethod
    def _mix(a, b, k):
        return tuple(int(round(a[i] + (b[i] - a[i]) * k)) for i in range(3))

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        if not self.isEnabled():
            p.setOpacity(0.4)
        t, h, pr, mix = self._pos, self.hov.level, self._press, self._mix
        h = min(1.0, h + 0.35 * pr)
        r = QRectF(self.rect())
        hair = 1.0 / self.devicePixelRatioF()
        line = device_snap(self, r)
        radius = r.height() / 2.0
        track = mix(mix(self.OFF_TRACK, self.OFF_TRACK_HOVER, h), mix(self.ON_TRACK, self.ON_TRACK_HOVER, h), t)
        edge = mix(self.OFF_EDGE, self.OFF_EDGE_HOVER, h)
        edge = mix(edge, track, t)
        if self._ring:
            edge = self.FOCUS_EDGE
        body = QPainterPath()
        body.addPath(squircle(line.adjusted(-hair / 2, -hair / 2, hair / 2, hair / 2), radius))
        p.fillPath(body, QColor(*track))
        outline = QPainterPath()
        outline.addPath(squircle(line, radius))
        p.setPen(QPen(QColor(*edge), hair))
        p.drawPath(outline)
        p.setPen(QColor(*mix((105, 105, 110), (70, 70, 74), t)))
        f = QFont(self.font())
        f.setPixelSize(10)
        f.setWeight(QFont.Medium)
        p.setFont(f)
        p.drawText(QRectF(6, 0, 12, self.H), Qt.AlignCenter, "O")
        p.drawText(QRectF(28, 0, 12, self.H), Qt.AlignCenter, "I")
        knob = mix(mix(self.OFF_KNOB, self.OFF_KNOB_HOVER, h), self.ON_KNOB, t)
        kh = self.H - 2 * self.INSET - 2
        kw = kh
        kx = self.INSET + 1 + (self.W - 2 * self.INSET - 2 - kw) * t
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(*knob))
        p.drawRoundedRect(QRectF(kx, self.INSET + 1, kw, kh), kh / 2.0, kh / 2.0)


class WindowState:
    """Set while the window is being dragged or resized: heavy background work (blur grabs, typing
    animation) pauses so the move stays smooth and the UI doesn't twitch."""
    moving = False
    dragging = False


class WINDOWPOS(ctypes.Structure):
    _fields_ = [("hwnd", wintypes.HWND), ("hwndInsertAfter", wintypes.HWND), ("x", ctypes.c_int),
                ("y", ctypes.c_int), ("cx", ctypes.c_int), ("cy", ctypes.c_int), ("flags", wintypes.UINT)]


class CountBadge(QWidget):
    """Quiet grey count badge on the top right corner of another widget. It fades in, cross-fades its
    number when the count changes, and fades out at zero."""
    H = 20
    PAD = 10      # spare room around the badge so the overshoot is never clipped
    SS = 4        # drawn this many times larger then scaled down, for smooth edges

    def __init__(self, parent):
        super().__init__(parent)
        self.count = 0
        self.text = self.old_text = ""
        self.alpha, self.bw, self.roll = 0.0, float(self.H), 1.0
        self.step = self.target = None
        self.anim = QVariantAnimation(self)
        self.anim.setStartValue(0.0)
        self.anim.setEndValue(1.0)
        self.anim.valueChanged.connect(self.tick)
        self.anim.finished.connect(self.done)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.resize(44 + 2 * self.PAD, self.H + 2 * self.PAD)
        self.hide()

    def follow(self, target):
        """Act as part of the target button: press in, darken and light up together with it."""
        self.target = target
        target.a_press.valueChanged.connect(lambda _: self.update())
        target.toggled.connect(lambda _: self.update())

    def badge_font(self):
        f = QFont(self.font())
        f.setPixelSize(12)
        f.setWeight(QFont.Bold)
        f.setHintingPreference(QFont.PreferNoHinting)
        return f

    def set_count(self, n):
        n = max(n, 0)
        if n == self.count:
            return
        old, self.count = self.count, n
        self.anim.stop()
        a0, w0 = self.alpha, self.bw
        ease = QEasingCurve(QEasingCurve.InOutSine)
        if n == 0:
            def step(t):
                self.alpha = a0 * (1 - ease.valueForProgress(t))
            self.run(step, 300)
            return
        self.old_text, self.text = self.text, "99+" if n > 99 else str(n)
        width = max(self.H, QFontMetricsF(self.badge_font()).horizontalAdvance(self.text) + 11)
        appearing = old == 0
        rolling = not appearing and self.text != self.old_text
        if appearing:
            w0 = self.bw = width
        self.roll = 0.0 if rolling else 1.0

        def step(t):
            e = ease.valueForProgress(t)
            self.alpha = a0 + (1 - a0) * e
            self.bw = w0 + (width - w0) * e
            if rolling:
                self.roll = e
        self.show()
        self.run(step, 300)

    def run(self, step, ms):
        self.step = step
        self.anim.setDuration(ms)
        self.anim.start()

    def tick(self, v):
        if self.step:
            self.step(float(v))
            self.update()

    def done(self):
        if self.count == 0:
            self.alpha = 0.0
            self.hide()

    def attach(self, target):
        """Anchor the badge's right edge just past the target's top right corner; wider counts grow leftwards."""
        g = target.geometry()
        self.move(g.x() + g.width() + 7 + self.PAD - self.width(), g.y() - 7 - self.PAD)

    def paintEvent(self, e):
        dpr = self.devicePixelRatioF()
        out = QSize(round(self.width() * dpr), round(self.height() * dpr))
        img = QImage(out * self.SS, QImage.Format_ARGB32_Premultiplied)
        img.fill(Qt.transparent)
        p = QPainter(img)
        p.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing)
        p.scale(dpr * self.SS, dpr * self.SS)
        r = QRectF(self.width() - self.PAD - self.bw, self.PAD, self.bw, self.H)
        press, lit = 0.0, False
        if self.target is not None:
            press, lit = max(self.target._press, 0.0), self.target.isChecked()
            # same squish as the button, around the button's centre, so the two move as one piece
            centre = QRectF(self.target.geometry()).center() - QPointF(self.pos())
            p.translate(centre)
            p.scale(1.0 - 0.035 * press, 1.0 - 0.035 * press)
            p.translate(-centre)
        hair = 1.0 / dpr
        shape = QPainterPath()
        shape.addRoundedRect(r, self.H / 2, self.H / 2)
        shade = int((66 if lit else 36) * (1.0 - 0.08 * press))  # lighter while the panel is open
        p.fillPath(shape, QColor(shade, shade, shade))
        edge = QPainterPath()
        inner = r.adjusted(hair / 2, hair / 2, -hair / 2, -hair / 2)
        edge.addRoundedRect(inner, inner.height() / 2, inner.height() / 2)
        p.setPen(QPen(QColor(255, 255, 255, 28), hair))
        p.drawPath(edge)
        p.setClipPath(shape)
        p.setPen(QColor(225, 225, 225))
        p.setFont(self.badge_font())
        if self.roll < 1.0:
            p.setOpacity(max(0.0, 1.0 - self.roll / 0.65))
            p.drawText(r, Qt.AlignCenter, self.old_text)
            p.setOpacity(max(0.0, (self.roll - 0.35) / 0.65))
        p.drawText(r, Qt.AlignCenter, self.text)
        p.end()
        img = img.scaled(out, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
        img.setDevicePixelRatio(dpr)
        p = QPainter(self)
        p.setOpacity(self.alpha)
        p.drawImage(QPointF(0, 0), img)
        p.end()


class HoverFrame(QFrame):
    """Row background that fades in on hover. Only one frame is lit at a time, and a watcher clears the
    highlight if the pointer left without the leave event arriving (the downloads panel does that)."""
    active = None
    watch = None

    @staticmethod
    def check():
        a = HoverFrame.active
        if a is None or not isValid(a):
            HoverFrame.active = None
            HoverFrame.watch.stop()
            return
        if not a.isVisible() or not a.rect().contains(a.mapFromGlobal(QCursor.pos())):
            a.fade(0.0, 240)
            HoverFrame.active = None
            HoverFrame.watch.stop()

    def __init__(self):
        super().__init__()
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        self._h = 0.0
        self.a_h = QPropertyAnimation(self, b"hl", self)
        self.a_h.setEasingCurve(QEasingCurve.OutCubic)

    def get_hl(self):
        return self._h

    def set_hl(self, v):
        self._h = v
        self.update()

    hl = Property(float, get_hl, set_hl)

    def fade(self, end, ms=None):
        hover_go(self.a_h, self._h, end)

    def enterEvent(self, e):
        prev = HoverFrame.active
        if prev is not None and prev is not self and isValid(prev):
            prev.fade(0.0, 200)
        HoverFrame.active = self
        if HoverFrame.watch is None:
            HoverFrame.watch = QTimer()
            HoverFrame.watch.setInterval(120)
            HoverFrame.watch.timeout.connect(HoverFrame.check)
        if not HoverFrame.watch.isActive():
            HoverFrame.watch.start()
        self.fade(1.0, 160)
        super().enterEvent(e)

    def leaveEvent(self, e):
        if HoverFrame.active is self:
            HoverFrame.active = None
        self.fade(0.0, 240)
        super().leaveEvent(e)

    def paintEvent(self, e):
        if self.objectName() == "attention":
            p = QPainter(self)
            p.setRenderHint(QPainter.Antialiasing)
            r = device_snap(self, QRectF(self.rect()))
            p.setPen(QPen(QColor("#3b2f16"), 1.0 / self.devicePixelRatioF()))
            p.setBrush(QColor("#0f0d09"))
            p.drawPath(squircle(r, 14))
            p.end()
        elif self._h > 0.001:
            p = QPainter(self)
            p.setRenderHint(QPainter.Antialiasing)
            p.setPen(Qt.NoPen)
            p.setBrush(hover_color(self._h))
            p.drawPath(squircle(self.rect(), 14))
            p.end()
        super().paintEvent(e)


class SpecRow(HoverFrame):
    """Spec line: clicking anywhere on the row copies its whole value."""

    def __init__(self, label, value, button=None, copyable=True):
        super().__init__()
        self.setObjectName("row")
        self.copyable = copyable
        if copyable:
            self.setCursor(Qt.PointingHandCursor)
        self.copy_text = value
        self.flash_id = 0
        lay = QHBoxLayout(self)
        lay.setContentsMargins(16, 14, 16, 14)
        lay.setSpacing(14)
        self.name = QLabel(label)
        self.name.setObjectName("muted")
        self.name.setFixedWidth(150)
        self.value = QLabel(value)
        self.value.setWordWrap(True)
        self.value.setStyleSheet("font-size: 15px;")
        self.hint = QLabel("")
        self.hint.setObjectName("muted")
        self.hint.setFixedWidth(92)
        self.hint.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        for w in (self.name, self.value, self.hint):
            w.setAttribute(Qt.WA_TransparentForMouseEvents)
        lay.addWidget(self.name, 0, Qt.AlignTop)
        lay.addWidget(self.value, 1, Qt.AlignTop)
        self.lay = lay
        self.has_button = button is not None
        if button is not None:
            lay.addWidget(button, 0, Qt.AlignVCenter)
        if copyable:
            lay.addWidget(self.hint, 0, Qt.AlignTop)
        else:
            self.hint.hide()
        self.align_value(value)

    def align_value(self, text):
        """The label and hint sit at the top, on the value's first line. The one exception is a one-line value in a
        row with a button, where everything is centred against the taller button."""
        centred = self.has_button and "<br>" not in text and "\n" not in text
        side = Qt.AlignVCenter if centred else Qt.AlignTop
        self.lay.setAlignment(self.name, side)
        self.lay.setAlignment(self.value, side)
        # the smaller 13px text is nudged down so its baseline matches the 15px value
        big, small = QFont(self.value.font()), QFont(self.name.font())
        big.setPixelSize(15)
        small.setPixelSize(13)
        drop = 0 if centred else max(0, QFontMetrics(big).ascent() - QFontMetrics(small).ascent())
        for w in (self.name, self.hint):
            w.setContentsMargins(0, drop, 0, 0)

    def set_value(self, text, copy_text=None):
        self.value.setText(text)
        self.align_value(text)
        self.copy_text = text if copy_text is None else copy_text

    def set_attention(self, on):
        self.setObjectName("attention" if on else "row")
        self.style().unpolish(self)
        self.style().polish(self)

    def enterEvent(self, e):
        if self.copyable and self.hint.text() != "Copied":
            self.hint.setText("Click to copy")
        super().enterEvent(e)

    def leaveEvent(self, e):
        if self.hint.text() != "Copied":
            self.hint.setText("")
        super().leaveEvent(e)

    def mousePressEvent(self, e):
        if not self.copyable or e.button() != Qt.LeftButton:
            return super().mousePressEvent(e)
        QApplication.clipboard().setText(self.copy_text)
        self.flash_id += 1
        flash_id = self.flash_id
        self.hint.setText("Copied")
        self.hint.setStyleSheet("color: #7ee0a0;")
        self.fade(1.0, 60)

        def restore():
            if self.flash_id == flash_id and isValid(self):
                self.hint.setStyleSheet("")
                self.hint.setText("Click to copy" if self.underMouse() else "")
        QTimer.singleShot(1200, restore)


ROW_TEXT_GAP = 150


class NoToolTips(QObject):
    """Swallows every hover tooltip in the app, whichever widget asks for one."""

    def eventFilter(self, obj, event):
        return event.type() == QEvent.ToolTip


def device_snap(widget, r):
    """Centre line, in widget coordinates, for a 1-device-pixel border (pen width 1 / dpr) around r. With fractional
    scaling a widget's top and left edges usually fall between two device pixels and Qt clips part of a hairline
    drawn there, so the edge looks cut off. This moves the line onto whole device pixels inside the widget."""
    dpr = widget.devicePixelRatioF()
    o = widget.mapTo(widget.window(), QPoint(0, 0))
    ox, oy = o.x() * dpr, o.y() * dpr
    eps = 1e-4
    left = math.ceil(ox + r.left() * dpr - eps) + 0.5
    top = math.ceil(oy + r.top() * dpr - eps) + 0.5
    right = math.floor(ox + r.right() * dpr + eps) - 0.5
    bottom = math.floor(oy + r.bottom() * dpr + eps) - 0.5
    return QRectF(QPointF((left - ox) / dpr, (top - oy) / dpr), QPointF((right - ox) / dpr, (bottom - oy) / dpr))


class PillLabel(QWidget):
    """Small fully-rounded, antialiased badge."""

    def __init__(self, text, rgb=(255, 98, 104), text_rgb=(229, 120, 125), vpad=4):
        super().__init__()
        self.text, self.rgb, self.text_rgb = text, rgb, text_rgb
        f = QFont(self.font())
        f.setPixelSize(13)
        f.setWeight(QFont.Normal)
        self.setFont(f)
        fm = QFontMetrics(f)
        self.setFixedSize(fm.horizontalAdvance(text) + 22, fm.height() + 2 * vpad)
        self.setAttribute(Qt.WA_TranslucentBackground)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing)
        r = device_snap(self, QRectF(self.rect()))
        rad = r.height() / 2
        p.setBrush(QColor(*self.rgb, 26))
        p.setPen(QPen(QColor(*self.rgb, 80), 1.0 / self.devicePixelRatioF()))
        p.drawRoundedRect(r, rad, rad)
        p.setPen(QColor(*self.text_rgb))
        fm = QFontMetricsF(self.font())
        ink = fm.tightBoundingRect(self.text)
        x = (self.width() - ink.width()) / 2 - ink.left()
        cap = fm.tightBoundingRect("H")
        baseline = self.height() / 2 - cap.top() / 2
        dpr = self.devicePixelRatioF()
        baseline = round(baseline * dpr) / dpr
        x = round(x * dpr) / dpr
        p.drawText(QPointF(x, baseline), self.text)


class PathChip(QWidget):
    """Button-like chip: "Open in Explorer" plus the folder path. Fades a brighter fill in on hover."""
    clicked = Signal()
    PAD, GAP, H = 10, 10, 30
    RADIUS = 8
    FONT_PX = 13
    TEXT_WEIGHT = QFont.DemiBold
    TEXT_BASE = 138
    TEXT_LIFT = 34  # how much the text brightens on hover
    CHIP_WASH, CHIP_EDGE, CHIP_PRESS = 16, 10, 5

    def __init__(self, path, dark=False):
        super().__init__()
        self.path, self._hover, self._dim, self._press = path, 0.0, 0.0, 0.0
        self.fill_a, self.edge_a = (6, 10) if dark else (14, 14)
        f = QFont(self.font())
        f.setPixelSize(self.FONT_PX)
        f.setWeight(self.TEXT_WEIGHT)
        self.setFont(f)
        bold = QFont(f)
        bold.setWeight(QFont.Medium)
        self.bold, self.label = bold, ""
        self.label_w = QFontMetrics(bold).horizontalAdvance(self.label)
        self.setFixedHeight(self.H)
        self.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Fixed)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip("Open in Explorer")
        self.anim = QVariantAnimation(self)
        self.anim.setDuration(160)
        self.anim.setEasingCurve(QEasingCurve.OutCubic)
        self.anim.valueChanged.connect(self._set_hover)
        self.a_press = QVariantAnimation(self)
        self.a_press.setEasingCurve(bezier_curve(0.22, 1.0, 0.36, 1.0))
        self.a_press.valueChanged.connect(self._set_press)

    def _set_hover(self, v):
        self._hover = float(v)
        self.update()

    def _set_press(self, v):
        self._press = float(v)
        self.update()

    def _press_to(self, end, ms):
        self.a_press.stop()
        self.a_press.setDuration(ms)
        self.a_press.setStartValue(self._press)
        self.a_press.setEndValue(end)
        self.a_press.start()

    def canvas(self):
        dpr = self.devicePixelRatioF()
        img = QImage(max(1, math.ceil(self.width() * dpr)), max(1, math.ceil(self.height() * dpr)),
                     QImage.Format_ARGB32_Premultiplied)
        img.setDevicePixelRatio(dpr)
        img.fill(Qt.transparent)
        q = QPainter(img)
        q.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing)
        return img, q

    def flush(self, img):
        p = QPainter(self)
        p.setOpacity(1.0 - self._dim)
        p.drawImage(0, 0, img)

    def local_rect(self, w):
        dpr = self.devicePixelRatioF()
        return QRectF(QPointF(0.5 / dpr, 0.5 / dpr),
                      QPointF((math.floor(w * dpr) - 0.5) / dpr, (math.floor(self.height() * dpr) - 0.5) / dpr))

    def squish(self, p, box_w):
        scale = 1.0 - 0.035 * self._press
        c = QPointF(box_w / 2.0, self.height() / 2.0)
        p.translate(c)
        p.scale(scale, scale)
        p.translate(-c)

    def _fade(self, end):
        hover_go(self.anim, self._hover, end)

    def set_dim(self, v):
        self._dim = v
        self.update()

    @property
    def fm(self):
        self.ensurePolished()
        return QFontMetrics(self.font())

    def changeEvent(self, e):
        if e.type() in (QEvent.FontChange, QEvent.StyleChange):
            self.updateGeometry()
            self.update()
        super().changeEvent(e)

    def natural_width(self):
        return self.PAD * 2 + self.fm.horizontalAdvance(self.path) + 4

    def set_wanted_width(self, w):
        """Ask for this width (the longest path among the chips). It only shrinks, and so cuts a path
        with '...', when its row has no room for that much."""
        self._want = 0
        self.updateGeometry()

    def sizeHint(self):
        self._hinted = self.natural_width()
        return QSize(max(self._hinted, getattr(self, "_want", 0)), self.H)

    def minimumSizeHint(self):
        return QSize(min(self.natural_width(), self.PAD * 2 + 80), self.H)

    def enterEvent(self, e):
        self._fade(1.0)

    def leaveEvent(self, e):
        self._fade(0.0)
        self._press_to(0.0, 420)

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._press_to(1.0, 170)
            e.accept()
            return
        super().mousePressEvent(e)

    def mouseReleaseEvent(self, e):
        self._press_to(0.0, 420)
        if e.button() == Qt.LeftButton and self.rect().contains(e.position().toPoint()):
            self.clicked.emit()

    def shorten(self, fm, room):
        return fm.elidedText(self.path, Qt.ElideMiddle, room)

    def box_width(self, text_w):
        return min(self.width(), self.PAD * 2 + text_w)

    def paintEvent(self, _):
        img, p = self.canvas()
        h = self._hover
        fm = self.fm
        if self.natural_width() != getattr(self, "_hinted", None):
            QTimer.singleShot(0, self.updateGeometry)
        room = self.width() - self.PAD * 2
        if fm.horizontalAdvance(self.path) <= room + 2:
            text = self.path
        else:
            text = self.shorten(fm, max(room, 0))
        tw = fm.horizontalAdvance(text)
        box_w = self.box_width(tw)
        p.save()
        self.squish(p, box_w)
        r = self.local_rect(box_w)
        p.setBrush(QColor(255, 255, 255, int(self.fill_a + self.CHIP_WASH * h - self.CHIP_PRESS * self._press)))
        p.setPen(QPen(QColor(255, 255, 255, int(self.edge_a + self.CHIP_EDGE * h)), 1.0 / self.devicePixelRatioF()))
        p.drawPath(squircle(r, self.RADIUS))
        if room > 20:
            p.setFont(self.font())
            g = int(self.TEXT_BASE + self.TEXT_LIFT * h)
            p.setPen(QColor(g, g, g))
            baseline = (self.height() - fm.height()) // 2 + fm.ascent()
            p.drawText(int(self.PAD), baseline, text)
        p.restore()
        p.end()
        self.flush(img)


class UpdateBar(QWidget):
    """Thin rounded progress line shown under the version while an update downloads."""
    W, H, LINE = 280, 11, 4

    def __init__(self):
        super().__init__()
        self.setFixedSize(self.W, self.H)
        self.value = 0.0

    def set_value(self, v):
        self.value = max(0.0, min(1.0, float(v)))
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        y = self.H - self.LINE
        r = self.LINE / 2
        p.setBrush(QColor(255, 255, 255, 26))
        p.drawRoundedRect(QRectF(0, y, self.W, self.LINE), r, r)
        if self.value > 0:
            p.setBrush(QColor("#ffb454"))
            p.drawRoundedRect(QRectF(0, y, max(self.W * self.value, self.LINE), self.LINE), r, r)


# Width of one action button on a settings row, and the gap between buttons. A dropdown is exactly two buttons
# plus the gap wide, so dropdowns and button pairs line up on both edges.
ACTION_W, ACTION_GAP = 95, 8


def drop_period(text):
    text = text.rstrip()
    return text[:-1] if text.endswith(".") and not text.endswith("..") else text


class Row(HoverFrame):
    def add_badge(self, badge):
        """Put a badge after the title, on the same line."""
        self.title_label.setMaximumWidth(self.title_adv + 3)
        self.title_row.setContentsMargins(0, 0, 0, 4)
        self.title_row.insertWidget(1, badge, 0, Qt.AlignVCenter)

    def __init__(self, title, subtitle="", icon=None, right_margin=16):
        super().__init__()
        self.setObjectName("row")
        lay = QHBoxLayout(self)
        lay.setContentsMargins(16, 12 if icon else 16, right_margin, 12 if icon else 16)
        lay.setSpacing(14)
        if icon:
            lay.addWidget(icon)
        text_box = QWidget()
        text = QVBoxLayout(text_box)
        text.setContentsMargins(0, 0, ROW_TEXT_GAP, 0)
        text.setSpacing(3)
        self.title = title
        t = QLabel(title)
        t.setStyleSheet("font-size: 15px; font-weight: 500;")
        t.setWordWrap(True)
        title_font = QFont(t.font())
        title_font.setPixelSize(15)
        title_font.setWeight(QFont.Medium)
        self.title_adv = QFontMetrics(title_font).horizontalAdvance(title)
        t.setMinimumWidth(min(self.title_adv + 2, 520))
        self.title_label = t
        self.sub = QLabel(drop_period(subtitle))
        self.sub.setObjectName("muted")
        self.sub.setWordWrap(True)
        if not subtitle:
            self.sub.hide()
        self.title_row = QHBoxLayout()
        self.title_row.setSpacing(10)
        self.title_row.addWidget(t)
        self.title_row.addStretch(1)
        text.addLayout(self.title_row)
        text.addWidget(self.sub)
        self.text_col = text
        lay.addWidget(text_box, 1)
        self.right = QHBoxLayout()
        self.right.setSpacing(ACTION_GAP)
        self.right.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        lay.addLayout(self.right)


class DensityChart(QWidget):
    """A drive's usage as overlapping translucent bell curves (a density plot). Each category has a fixed slot
    left to right, so every drive looks alike; a curve's area is its share of the used space, and an empty
    category is just a flat line. Free space is one faint wide curve behind them. Curves rise when the panel
    opens; hovering one lifts it and fades the others. The used total sits above."""
    hovered = Signal(int)
    PAD, TOP, BASE = 18, 84, 22

    def __init__(self):
        super().__init__()
        self.setFixedSize(300, 240)
        self.setMouseTracking(True)
        self.slices = []
        self.center = None
        self.curves = {}
        self._sweep, self.hover, self.pops = 1.0, -1, []
        self.sweep_anim = QVariantAnimation(self)
        self.sweep_anim.setDuration(1100)
        self.sweep_anim.setEasingCurve(bezier_curve(0.22, 0.61, 0.36, 1.0))
        self.sweep_anim.valueChanged.connect(self._set_sweep)
        self._pending = -1
        self.settle = QTimer(self)
        self.settle.setSingleShot(True)
        self.settle.timeout.connect(lambda: self._set_hover(self._pending))
        self.tick = QTimer(self)
        self.tick.setInterval(8)
        self.tick.setTimerType(Qt.PreciseTimer)
        self._last = time.perf_counter()
        self.tick.timeout.connect(self._ease)

    def _set_sweep(self, v):
        self._sweep = float(v)
        self.update()

    def _ease(self):
        now = time.perf_counter()
        k = 1 - math.exp(-min(now - self._last, 0.05) / 0.2)
        self._last = now
        busy = False
        for i, v in enumerate(self.pops):
            target = 1.0 if i == self.hover else 0.0
            v += (target - v) * k
            if abs(target - v) < 0.004:
                v = target
            else:
                busy = True
            self.pops[i] = v
        if not busy:
            self.tick.stop()
        self.update()

    def hide_slices(self):
        self.sweep_anim.stop()
        self._sweep = 0.0
        self.update()

    def replay(self):
        self.sweep_anim.stop()
        self.sweep_anim.setStartValue(0.0)
        self.sweep_anim.setEndValue(1.0)
        self.sweep_anim.start()

    def set_center(self, used, total):
        self.center = (used, total)
        self.update()

    def _layout(self):
        x0, x1 = self.PAD, self.width() - self.PAD
        used = [i for i, s in enumerate(self.slices) if s[0] != "Free"]
        total = sum(self.slices[i][1] for i in used)
        raw = {}
        for n, i in enumerate(used):
            size = self.slices[i][1]
            if size <= 0 or total <= 0:
                continue
            share = size / total
            sigma = (x1 - x0) * (0.05 + 0.09 * math.sqrt(share))
            raw[i] = ((x0 + (n + 0.5) / len(used) * (x1 - x0)), sigma, share / sigma)
        peak = max((h for _, _, h in raw.values()), default=1.0)
        self.curves = {i: (mu, sg, h / peak) for i, (mu, sg, h) in raw.items()}
        for i, s in enumerate(self.slices):
            if s[0] == "Free" and s[1] > 0:
                self.curves[i] = ((x0 + x1) / 2, (x1 - x0) * 0.22, 0.34)

    def set_slices(self, slices):
        if slices == self.slices:
            return
        self.slices = list(slices)
        self._layout()
        self.pops = [0.0] * len(self.slices)
        self.hover = -1
        self.replay()

    def _height(self, i, x):
        mu, sg, h = self.curves[i]
        return h * math.exp(-0.5 * ((x - mu) / sg) ** 2)

    def paintEvent(self, _):
        if not self.slices:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, base = self.width(), self.height() - self.BASE
        plot_h = base - self.TOP
        t = min(1.0, self._sweep)
        rise = 1 - (1 - t) ** 3
        dim = max(self.pops) if self.pops else 0.0
        used = sum(s[1] for s in self.slices if s[0] != "Free")
        total = sum(s[1] for s in self.slices)
        if self.center:
            used, total = self.center
        p.setOpacity(min(1.0, self._sweep * 2))
        big = QFont(self.font())
        big.setPixelSize(30)
        big.setWeight(QFont.Medium)
        p.setFont(big)
        p.setPen(QColor(TEXT))
        p.drawText(QRectF(0, 4, w, 40), int(Qt.AlignCenter), apps.human(used))
        small = QFont(self.font())
        small.setPixelSize(13)
        p.setFont(small)
        p.setPen(QColor(MUTED))
        p.drawText(QRectF(0, 42, w, 20), int(Qt.AlignCenter), f"of {apps.human(total)}")
        p.setOpacity(1.0)
        p.setPen(QPen(QColor(255, 255, 255, 26), 1))
        p.drawLine(QPointF(self.PAD - 6, base), QPointF(w - self.PAD + 6, base))
        p.setPen(Qt.NoPen)
        order = sorted(self.curves, key=lambda i: (self.slices[i][0] != "Free", self.pops[i]))
        xs = [self.PAD - 6 + n * 2 for n in range((w - 2 * self.PAD + 12) // 2 + 1)]
        for i in order:
            name, _size, hexcolor = self.slices[i]
            pop = self.pops[i]
            pop = pop * pop * (3 - 2 * pop)
            c = QColor(hexcolor)
            if name == "Free":
                alpha = 34 + 34 * pop
            else:
                alpha = (178 + 60 * pop) * (1 - 0.5 * dim * (1 - pop))
            c.setAlpha(int(alpha))
            path = QPainterPath()
            path.moveTo(xs[0], base)
            for x in xs:
                path.lineTo(x, base - self._height(i, x) * plot_h * rise * (1 + 0.04 * pop))
            path.lineTo(xs[-1], base)
            path.closeSubpath()
            p.fillPath(path, c)

    def _hit(self, pos):
        base = self.height() - self.BASE
        plot_h = base - self.TOP
        rise = 1 - (1 - min(1.0, self._sweep)) ** 3
        if not self.curves or pos.y() > base + 8:
            return -1
        for group in (False, True):
            best, best_top = -1, 1e9
            for i in self.curves:
                if (self.slices[i][0] == "Free") != group:
                    continue
                top = base - self._height(i, pos.x()) * plot_h * rise
                if pos.y() >= top - 6 and top < best_top and base - top > 3:
                    best, best_top = i, top
            if best >= 0:
                return best
        return -1

    def _set_hover(self, idx):
        if idx == self.hover:
            return
        self.hover = idx
        if not self.tick.isActive():
            self._last = time.perf_counter()
            self.tick.start()
        self.hovered.emit(idx)

    def mouseMoveEvent(self, e):
        idx = self._hit(e.position())
        if idx == self.hover:
            self._pending = idx
            self.settle.stop()
        elif idx != self._pending or not self.settle.isActive():
            self._pending = idx
            self.settle.start(90 if idx < 0 else 12)

    def leaveEvent(self, e):
        self._pending = -1
        self.settle.start(70)


class ChevronIcon(QWidget):
    """Small arrow that turns from right to down as a drive panel opens."""

    def __init__(self):
        super().__init__()
        self.setFixedSize(20, 20)
        self._t, self._dim = 0.0, False
        self.anim = QVariantAnimation(self)
        self.anim.setDuration(460)
        self.anim.setEasingCurve(bezier_curve(0.32, 0.72, 0.0, 1.0))
        self.anim.valueChanged.connect(self._set)

    def _set(self, v):
        self._t = float(v)
        self.update()

    def set_dim(self, dim):
        self._dim = dim
        self.update()

    def set_open(self, on):
        self.anim.stop()
        self.anim.setStartValue(self._t)
        self.anim.setEndValue(1.0 if on else 0.0)
        self.anim.start()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.translate(self.width() / 2, self.height() / 2)
        p.rotate(90 * self._t)
        p.setPen(QPen(QColor(150, 150, 150, 70 if self._dim else 255), 1.8, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.drawPolyline(QPolygonF([QPointF(-2.5, -5), QPointF(2.5, 0), QPointF(-2.5, 5)]))


def _clear_layout(layout):
    while layout.count():
        item = layout.takeAt(0)
        if item.widget():
            item.widget().deleteLater()
        elif item.layout():
            _clear_layout(item.layout())


class FadeText(QWidget):
    """One centred line of text. When it changes, the old text fades out completely, then the new text fades in."""

    def __init__(self, width, height, size=13):
        super().__init__()
        self.setFixedSize(width, height)
        f = QFont(self.font())
        f.setPixelSize(size)
        self.setFont(f)
        self.shown = self.target = ("", QColor(MUTED))
        self._a, self.phase = 1.0, ""
        self.anim = QVariantAnimation(self)
        self.anim.setEasingCurve(QEasingCurve.InOutSine)
        self.anim.valueChanged.connect(self._set)
        self.anim.finished.connect(self._done)

    def _set(self, v):
        self._a = float(v)
        self.update()

    def _fade(self, end, ms):
        self.anim.stop()
        self.anim.setDuration(max(1, int(ms)))
        self.anim.setStartValue(self._a)
        self.anim.setEndValue(end)
        self.anim.start()

    def _done(self):
        if self.phase == "out":
            self.shown, self.phase = self.target, "in"
            self._fade(1.0, 170)
        else:
            self.phase = ""

    def set_text(self, text, color=MUTED):
        new = (text, QColor(color))
        if new == self.target:
            return
        self.target = new
        if not self.shown[0] or self.shown == new:
            self.shown, self.phase = new, "in"
            self._fade(1.0, 170)
        else:
            self.phase = "out"
            self._fade(0.0, 110 * max(self._a, 0.25))

    def paintEvent(self, _):
        text, color = self.shown
        if text and self._a > 0.01:
            p = QPainter(self)
            p.setRenderHint(QPainter.TextAntialiasing)
            c = QColor(color)
            c.setAlphaF(self._a)
            p.setPen(c)
            p.drawText(self.rect(), Qt.AlignCenter, text)


def drive_capacity(total):
    """Capacity the way it is sold: 2 TB, 512 GB (a '1863 GB' Windows size is really a 2 TB drive)."""
    gb = total / 1e9
    if gb >= 950:
        tb = round(gb / 1000, 1)
        return f"{tb:g} TB"
    sizes = (32, 64, 120, 128, 240, 250, 256, 480, 500, 512, 960)
    near = min(sizes, key=lambda x: abs(x - gb))
    return f"{near if abs(near - gb) / near < 0.07 else round(gb)} GB"


class TintLabel(QLabel):
    """Label that paints its own text in a colour that can change every frame without touching any stylesheet.
    It can also swap its text with a transition: the old text fades out, then the new one fades in (x goes
    0 -> 1). Fade only, no movement: text snaps to whole pixels, so sliding it looked jittery."""

    def __init__(self, text, tint):
        super().__init__(text)
        self.tint = QColor(tint)
        self.old = ""
        self.x = 1.0

    def set_tint(self, color):
        self.tint = color
        self.update()

    def fade_to(self, text):
        if text == self.text():
            self.x = 1.0
            return
        self.old = self.text()
        self.x = 0.0
        self.setText(text)

    def set_progress(self, x):
        self.x = x
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        f = QFont(self.font())
        f.setStyleStrategy(QFont.NoSubpixelAntialias)
        p.setFont(f)
        rect, flags = self.contentsRect(), int(self.alignment())
        new_alpha = 1.0
        if self.x < 1.0 and self.old:
            old_alpha = 1.0 - min(1.0, self.x / 0.4)
            if old_alpha > 0.01:
                c = QColor(self.tint)
                c.setAlphaF(old_alpha * self.tint.alphaF())
                p.setPen(c)
                p.drawText(rect, flags, self.old)
            new_alpha = max(0.0, (self.x - 0.4) / 0.6)
        if new_alpha > 0.01:
            c = QColor(self.tint)
            c.setAlphaF(new_alpha * self.tint.alphaF())
            p.setPen(c)
            p.drawText(rect, flags, self.text())


class StatusPill(QWidget):
    """One pill for the whole sensor header: a dot, the title and the status, e.g. "Live hardware metrics · 02:31".
    The time is how long the sensors have been running. It is counted from the local clock on every repaint, so it
    never skips when a sensor reading arrives late. The dot breathes while readings keep coming, turns amber when
    something is limited, missing or stalled, and is grey while starting. The full message is in the tooltip."""
    H, TITLE, STALE = 30, "Live hardware metrics", 6.0
    PAD, PAD_Y, DOT, GAP = 14, 10, 7, 8  # PAD: left/right padding, PAD_Y: top/bottom padding

    def __init__(self, text=""):
        super().__init__()
        f = QFont(self.font())
        f.setPixelSize(13)
        f.setStyleStrategy(QFont.NoSubpixelAntialias)
        self.setFont(f)
        # Height = visible title text + PAD_Y above and below.
        # Letters that hang below the baseline (g, p, y in status messages) fit inside the bottom PAD_Y.
        self.H = math.ceil(QFontMetricsF(f).tightBoundingRect(self.TITLE).height()) + 2 * self.PAD_Y
        self.setFixedHeight(self.H)
        self.state, self.status = "idle", ""
        self.live_since = self.last_reading = None
        self.tick = QTimer(self)
        self.tick.setInterval(50)
        self.tick.timeout.connect(self.step)
        self.setText(text)

    def setText(self, text):
        import re
        full = str(text)
        now = time.monotonic()
        if full.startswith("Live"):
            if self.live_since is None:
                self.live_since = now
            self.last_reading = now
            self.state = "live" if re.fullmatch(r"Live · updated \d\d:\d\d:\d\d", full) else "warn"
            self.status = ""
            self.tick.start()
        else:
            self.live_since = self.last_reading = None
            self.state = "idle" if "Starting" in full else "warn"
            self.status = full.split(" · ")[0]
            self.tick.stop()
        self.setToolTip(full)
        self.step()

    def step(self):
        """Keep the pill exactly as wide as its text. The clock is measured with every digit as an 8 (the widest),
        so the width only changes when the clock gains a digit, not on every tick."""
        import re
        measured = re.sub(r"\d", "8", self.shown_text())
        fmf = QFontMetricsF(self.font())
        self.text_w = fmf.horizontalAdvance(measured)
        # The last glyph's advance includes empty space after its ink; trim it so the right padding is measured
        # from the visible edge of the text, matching the left padding measured from the dot.
        last = measured[-1:]
        bearing = max(0.0, fmf.horizontalAdvance(last) - fmf.tightBoundingRect(last).right()) if last else 0.0
        width = min(round(self.text_w - bearing) + self.DOT + self.GAP + 2 * self.PAD, 560)
        if width != self.width():
            self.setFixedWidth(width)
        self.update()

    def shown_text(self):
        if self.live_since is None:
            return f"{self.TITLE} · {self.status}" if self.status else self.TITLE
        secs = int(time.monotonic() - self.live_since)
        clock = f"{secs // 3600}:{secs % 3600 // 60:02d}:{secs % 60:02d}" if secs >= 3600 else f"{secs // 60:02d}:{secs % 60:02d}"
        if time.monotonic() - self.last_reading > self.STALE:
            return f"{self.TITLE} · waiting for sensors"
        return f"{self.TITLE} · {clock}"

    def paintEvent(self, _):
        import re
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = device_snap(self, QRectF(self.rect()))
        p.setPen(QPen(QColor(255, 255, 255, 18), 1.0 / self.devicePixelRatioF()))
        p.setBrush(QColor(255, 255, 255, 10))
        p.drawRoundedRect(r, self.H / 2, self.H / 2)
        stalled = self.live_since is not None and time.monotonic() - self.last_reading > self.STALE
        state = "warn" if stalled else self.state
        base = {"live": QColor(62, 207, 142), "warn": QColor(255, 180, 84), "idle": QColor(122, 122, 128)}[state]
        breathe = 0.5 + 0.5 * math.sin(time.monotonic() * 2.6) if state == "live" else 0.0
        text = self.shown_text()
        fm = QFontMetrics(self.font())
        room = self.width() - 2 * self.PAD - self.DOT - self.GAP
        if fm.horizontalAdvance(text) > room + 2:
            text = fm.elidedText(text, Qt.ElideRight, room)
        start = self.PAD
        c = QPointF(start + self.DOT / 2, self.H / 2)
        p.setPen(Qt.NoPen)
        if state == "live":
            halo = QColor(base)
            halo.setAlpha(int(60 * breathe))
            p.setBrush(halo)
            p.drawEllipse(c, self.DOT / 2 + 3.2 * breathe, self.DOT / 2 + 3.2 * breathe)
        p.setBrush(base)
        p.drawEllipse(c, self.DOT / 2, self.DOT / 2)
        p.setPen(QColor(208, 208, 212))
        x = start + self.DOT + self.GAP
        fmf = QFontMetricsF(self.font())
        dpr = self.devicePixelRatioF()
        # Centre the visible ink of the title (tallest letters down to the baseline) so the gap above equals the gap below.
        baseline = round((self.H / 2 - fmf.tightBoundingRect(self.TITLE).top() / 2) * dpr) / dpr
        tail = re.search(r"[\d:]+$", text) if text == self.shown_text() else None
        if tail is None:
            p.drawText(QPointF(x, baseline), text)
            return
        head, clock = text[:tail.start()], tail.group()
        p.drawText(QPointF(x, baseline), head)
        x += fmf.horizontalAdvance(head)
        cell = fmf.horizontalAdvance("8")
        for ch in clock:
            w = cell if ch.isdigit() else fmf.horizontalAdvance(ch)
            glyph = fmf.horizontalAdvance(ch)
            p.drawText(QPointF(x + (w - glyph) / 2, baseline), ch)
            x += w


class LineDim:
    """Dims a breakdown line by blending the colour of its own text toward the panel colour. Nothing is drawn on
    top of the line, so no box can show up over the text."""
    TARGET = QColor(15, 15, 15)

    def __init__(self, line):
        self.line = line
        self.amount = 0.0

    def set_amount(self, v):
        v = float(v)
        self.amount = v
        t = self.TARGET
        for label, base in self.line.parts:
            label.set_tint(QColor(int(base.red() + (t.red() - base.red()) * v),
                                  int(base.green() + (t.green() - base.green()) * v),
                                  int(base.blue() + (t.blue() - base.blue()) * v)))
        fx = getattr(self.line, "fx", None)
        if fx is not None:
            fx.setOpacity(1.0 - v)


def bezier_curve(x1, y1, x2, y2):
    """CSS-style cubic-bezier easing, e.g. bezier_curve(0.32, 0.72, 0, 1) is the soft iOS 'ease out'."""
    c = QEasingCurve(QEasingCurve.BezierSpline)
    c.addCubicBezierSegment(QPointF(x1, y1), QPointF(x2, y2), QPointF(1, 1))
    return c


def run_timed(owner, ms, curve, step, done):
    timer = QTimer(owner)
    timer.setTimerType(Qt.PreciseTimer)
    screen = owner.screen()
    hz = screen.refreshRate() if screen else 60.0
    timer.setInterval(max(4, int(1000 / max(hz, 30.0)) - 1))
    clock = {"t0": None, "over": False}

    def tick():
        now = time.perf_counter()
        if clock["t0"] is None:
            clock["t0"] = now
        p = min((now - clock["t0"]) * 1000.0 / ms, 1.0)
        step(curve.valueForProgress(p))
        if p >= 1.0 and not clock["over"]:
            clock["over"] = True
            timer.stop()
            done()

    timer.timeout.connect(tick)
    timer.start()
    return timer


METRIC_TIPS = {
    "gpu_temperature": "Overall temperature of the GPU chip (the core average).",
    "gpu_hotspot": "The single hottest point found on the GPU chip. Usually 10-20 °C above the core temperature.",
    "gpu_memory_junction": "The hottest point on the graphics memory (VRAM) chips.",
}


class FlowGrid(QLayout):
    """Cards on a flexible grid: as many columns as fit at min_width each, the width shared evenly between the
    columns, wrapping to the next row. Every card has the same size (a short last row is not stretched), and
    because the columns only depend on the available width, every group gets the same card size."""

    def __init__(self, parent=None, min_width=270, spacing=10):
        super().__init__(parent)
        self.entries = []
        self.min_width = min_width
        self.gap = spacing

    def addItem(self, item):
        self.entries.append(item)
        self.invalidate()

    def count(self):
        return len(self.entries)

    def itemAt(self, index):
        return self.entries[index] if 0 <= index < len(self.entries) else None

    def takeAt(self, index):
        return self.entries.pop(index) if 0 <= index < len(self.entries) else None

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, width):
        return self.arrange(QRect(0, 0, width, 0), False)

    def setGeometry(self, rect):
        super().setGeometry(rect)
        self.arrange(rect, True)

    def minimumSize(self):
        m = self.contentsMargins()
        return QSize(self.min_width + m.left() + m.right(), m.top() + m.bottom())

    def sizeHint(self):
        return self.minimumSize()

    def arrange(self, rect, place):
        m = self.contentsMargins()
        inner = rect.adjusted(m.left(), m.top(), -m.right(), -m.bottom())
        shown = [item for item in self.entries if not item.isEmpty()]
        y = inner.y()
        if not shown:
            return m.top() + m.bottom()
        per_row = max(1, (inner.width() + self.gap) // (self.min_width + self.gap))
        room = inner.width() - self.gap * (per_row - 1)
        widths = [room // per_row + (1 if k < room % per_row else 0) for k in range(per_row)]
        for start in range(0, len(shown), per_row):
            row = shown[start:start + per_row]
            height = max(item.sizeHint().height() for item in row)
            x = inner.x()
            for k, item in enumerate(row):
                if place:
                    item.setGeometry(QRect(x, y, widths[k], height))
                x += widths[k] + self.gap
            y += height + self.gap
        return y - self.gap - rect.y() + m.bottom()


class MeterBar(QWidget):
    """Thin slider-style bar for a reading that has a maximum: the fill grows toward 100% and glides between
    updates. Turns red when the reading is almost at its limit."""
    H = 5

    def __init__(self):
        super().__init__()
        self.setFixedHeight(self.H)
        self.shown = 0.0
        self.alert = False
        self.anim = QVariantAnimation(self)
        self.anim.setDuration(420)
        self.anim.setEasingCurve(QEasingCurve.OutCubic)
        self.anim.valueChanged.connect(self.glide)

    def glide(self, v):
        self.shown = float(v)
        self.update()

    def set_value(self, fraction, alert=False):
        fraction = max(0.0, min(1.0, float(fraction)))
        self.alert = alert
        if not self.isVisible():
            self.anim.stop()
            self.shown = fraction
            self.update()
            return
        self.anim.stop()
        self.anim.setStartValue(self.shown)
        self.anim.setEndValue(fraction)
        self.anim.start()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        r = self.H / 2
        p.setBrush(QColor(255, 255, 255, 24))
        p.drawRoundedRect(QRectF(0, 0, self.width(), self.H), r, r)
        if self.shown > 0:
            p.setBrush(QColor(255, 98, 104) if self.alert else QColor(255, 255, 255, 205))
            p.drawRoundedRect(QRectF(0, 0, max(self.H, self.width() * self.shown), self.H), r, r)


class MetricCard(QFrame):
    def __init__(self, title):
        super().__init__()
        self.setObjectName("metric")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(6)
        self.title = QLabel(title)
        self.title.setObjectName("muted")
        self.value = QLabel("Unavailable")
        self.value.setObjectName("metricValue")
        self.meter = MeterBar()
        self.meter.hide()
        self.setMinimumHeight(92)
        layout.addStretch(1)
        layout.addWidget(self.title)
        layout.addWidget(self.value)
        layout.addWidget(self.meter)
        layout.addStretch(1)

    def set_bar(self, fraction, alert=False):
        """fraction 0..1 shows the bar, None hides it (no maximum known)."""
        if fraction is None:
            self.meter.hide()
            return
        was_hidden = self.meter.isHidden()
        if was_hidden:
            self.meter.show()
        self.meter.set_value(fraction, alert)

    def set_value(self, text):
        self.value.setText(text)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillPath(squircle(QRectF(self.rect()), 12), QColor("#101010"))
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(QColor(BORDER), 1))
        p.drawPath(squircle(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), 11.5))
        p.end()

    def set_alert(self, alert):
        self.value.setStyleSheet("color: #ff6268;" if alert else "")

    HOT_C = 80

    def set_temperature(self, temperature):
        hot = temperature is not None and temperature >= self.HOT_C
        self.value.setStyleSheet("color: #ff6268;" if hot else "")


class TaskRow(Row):
    always = False

    def __init__(self, title, subtitle, on_apply=None, on_revert=None, reversible=True):
        super().__init__(title, subtitle)
        self.reversible = reversible
        self.sub.setWordWrap(True)
        self.setCursor(Qt.ArrowCursor)
        self.apply = None
        self.revert = None
        if on_apply:
            self.apply = Button("Apply")
            self.apply.setCursor(Qt.PointingHandCursor)
            self.apply.setFixedWidth(ROW_ACTION_BUTTON_WIDTH)
            self.apply.clicked.connect(on_apply)
            self.right.addWidget(self.apply)
        if on_revert:
            self.revert = Button("Revert")
            self.revert.setCursor(Qt.PointingHandCursor)
            self.revert.setFixedWidth(ROW_ACTION_BUTTON_WIDTH)
            self.revert.clicked.connect(on_revert)
            self.right.addWidget(self.revert)
        if self.apply is not None and self.revert is None:
            self.revert = Button("Revert")
            self.revert.setFixedWidth(ROW_ACTION_BUTTON_WIDTH)
            self.revert.set_inert(True)
            self.reversible = False
            self.right.addWidget(self.revert)
        if not self.reversible and self.apply is not None:
            self.apply.warns = True
            self.sub.setText(drop_period(self.sub.text().replace(" This cannot be reverted.", "").replace("This cannot be reverted.", "").strip()))
        self.toggle = None
        if on_apply is None:
            self.toggle = Toggle()
            self.right.addWidget(self.toggle)

    def set_active(self, active):
        if self.apply is None:
            return
        if self.always:
            self.apply.setText("Apply")
            self.apply.setEnabled(True)
            self.revert.set_inert(not self.reversible)
            return
        self.apply.setText("Applied" if active else "Apply")
        self.apply.setEnabled(not active)
        self.revert.set_inert(not self.reversible)


class RunRow(Row):
    """Single-use action: one click runs it."""

    def __init__(self, title, subtitle, on_run, active=False, warn=True, show_revert=True, label="Run"):
        super().__init__(title, subtitle)
        self.label = label
        self.sub.setWordWrap(True)
        self.b = Button(label)
        self.b.setCursor(Qt.PointingHandCursor)
        self.b.setFixedWidth(ROW_ACTION_BUTTON_WIDTH)
        self.b.clicked.connect(on_run)
        self.right.addWidget(self.b)
        if show_revert:
            self.revert = Button("Revert")
            self.revert.setFixedWidth(ROW_ACTION_BUTTON_WIDTH)
            self.revert.set_inert(True)
            self.right.addWidget(self.revert)
            self.b.warns = True
        self.set_active(active)

    def set_active(self, active):
        self.b.setText("Applied" if active else self.label)
        self.b.setEnabled(not active)


class CopyPop(QWidget):
    """A tiny frosted-glass bubble. It is a child of the page content, so it stays on the spot it was shown at
    as the page scrolls."""
    H = 28

    def __init__(self, parent, text="Copied"):
        super().__init__(parent)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        f = QFont(QApplication.font())
        f.setPixelSize(12)
        f.setWeight(QFont.Medium)
        f.setStyleStrategy(QFont.PreferAntialias | QFont.NoSubpixelAntialias)
        f.setHintingPreference(QFont.PreferNoHinting)
        self.setFont(f)
        self.type = f   # kept separately: the stylesheet can replace the widget's own font
        self.text = text
        self.o = 0.0
        self.blur = None
        self.base = QPoint()
        self.src = QPoint()
        self.setFixedSize(QFontMetrics(f).horizontalAdvance(self.text) + 26, self.H)
        self.hide()

    def paintEvent(self, _):
        p = QPainter(self)
        p.drawPixmap(0, 0, self.face())

    def face(self):
        dpr = self.devicePixelRatioF()
        key = (self.blur.cacheKey() if self.blur is not None else 0, self.src.x(), self.src.y(),
               self.width(), self.height(), dpr, self.text)
        if getattr(self, "face_key", None) == key:
            return self.face_pm
        pm = QPixmap(max(1, math.ceil(self.width() * dpr)), max(1, math.ceil(self.height() * dpr)))
        pm.setDevicePixelRatio(dpr)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        p.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing | QPainter.SmoothPixmapTransform)
        hair = 1.0 / dpr
        dw, dh = max(2, math.floor(self.width() * dpr)), max(2, math.floor(self.height() * dpr))
        w, h = dw / dpr, dh / dpr
        line = QRectF(0.5 * hair, 0.5 * hair, w - hair, h - hair)
        path = squircle(line.adjusted(-hair / 2, -hair / 2, hair / 2, hair / 2), 10)
        edge = squircle(line, 10)
        p.fillPath(path, QColor(13, 13, 13))
        glass = self.glass_pixmap()
        if glass is not None:
            p.fillPath(path, QBrush(glass))
            p.fillPath(path, QColor(13, 13, 13, 115))
        p.setPen(QPen(QColor(255, 255, 255, 26), hair))
        p.drawPath(edge)
        fm = QFontMetricsF(self.type)
        x = round((w - fm.horizontalAdvance(self.text)) / 2 * dpr) / dpr
        y = round((h + fm.ascent() - fm.descent()) / 2 * dpr) / dpr
        p.setFont(self.type)
        p.setPen(QColor(250, 250, 250))
        p.drawText(QPointF(x, y), self.text)
        p.end()
        self.face_key, self.face_pm = key, pm
        return pm

    def glass_pixmap(self):
        if self.blur is None:
            return None
        dpr = self.devicePixelRatioF()
        key = (self.blur.cacheKey(), self.src.x(), self.src.y(), self.width(), self.height(), dpr)
        if getattr(self, "glass_key", None) == key:
            return self.glass
        win = self.window()
        k = self.blur.width() / max(win.width(), 1)
        pm = QPixmap(max(1, math.ceil(self.width() * dpr)), max(1, math.ceil(self.height() * dpr)))
        pm.setDevicePixelRatio(dpr)
        pm.fill(Qt.transparent)
        q = QPainter(pm)
        q.setRenderHint(QPainter.SmoothPixmapTransform)
        q.drawPixmap(QRectF(0, 0, self.width(), self.height()), self.blur,
                     QRectF(self.src.x() * k, self.src.y() * k, self.width() * k, self.height() * k))
        q.end()
        self.glass_key, self.glass = key, pm
        return pm


class TipEffect(QGraphicsEffect):
    SNAP = 0.9965

    def __init__(self, tip):
        super().__init__()
        self.tip = tip
        self.alpha = 0.0

    def set_alpha(self, alpha):
        self.alpha = alpha
        self.update()

    def draw(self, painter):
        offset = QPoint()
        pm = self.sourcePixmap(Qt.DeviceCoordinates, offset, QGraphicsEffect.NoPad)
        zoom = FluentCombo.ZOOM_FROM + (1.0 - FluentCombo.ZOOM_FROM) * self.alpha
        if zoom > self.SNAP:
            zoom = 1.0
        painter.save()
        painter.setWorldTransform(QTransform())
        painter.setOpacity(self.alpha)
        if zoom != 1.0:
            painter.setRenderHints(QPainter.SmoothPixmapTransform | QPainter.Antialiasing)
            anchor = QPointF(offset.x() + pm.width() / 2, offset.y() + (0 if self.tip.below else pm.height()))
            painter.translate(anchor)
            painter.scale(zoom, zoom)
            painter.translate(-anchor)
        painter.drawPixmap(offset, pm)
        painter.restore()


class HoverTip(CopyPop):
    HOLD_MS = 1000
    FLASH_IN_MS, FLASH_OUT_MS = 170, 80
    below = False

    def __init__(self, parent, text):
        super().__init__(parent, text)
        self.token = 0
        self.hold = QTimer(self)
        self.hold.setSingleShot(True)
        self.hold.timeout.connect(self.dismiss)
        self.fx = TipEffect(self)
        self.setGraphicsEffect(self.fx)
        self.fade = QVariantAnimation(self)
        self.fade.valueChanged.connect(self._set_level)
        self.fade.finished.connect(self._settled)

    def _set_level(self, v):
        self.o = float(v)
        self.fx.set_alpha(self.o)

    def _settled(self):
        if self.o <= 0.001:
            self.hide()

    def _fade_to(self, end, ms):
        self.fade.stop()
        self.fade.setEasingCurve(bezier_curve(0.16, 1.0, 0.3, 1.0) if end > self.o
                                 else bezier_curve(0.4, 0.0, 0.2, 1.0))
        self.fade.setDuration(ms)
        self.fade.setStartValue(self.o)
        self.fade.setEndValue(end)
        self.fade.start()

    def place(self, gx, gy):
        win, content = self.window(), self.parentWidget()
        w, h = self.width(), self.height()
        at = content.mapFromGlobal(QPoint(gx, gy))
        x = max(8, min(at.x() - w // 2, content.width() - w - 8))
        y = at.y() - h - 20
        self.below = False
        if win.mapFromGlobal(content.mapToGlobal(QPoint(x, y))).y() < TITLEBAR_H + 6:
            y = at.y() + 22
            self.below = True
        self.base = QPoint(x, y)
        self.src = win.mapFromGlobal(content.mapToGlobal(self.base))
        self.move(self.base)
        self.update()

    def flash(self, gx, gy):
        self.hold.stop()
        self.token += 1
        token = self.token
        if self.isVisible() and self.o > 0.02:
            self._fade_to(0.0, self.FLASH_OUT_MS)
            QTimer.singleShot(self.FLASH_OUT_MS, lambda: self._flash_now(gx, gy, token))
        else:
            self._flash_now(gx, gy, token)

    def _flash_now(self, gx, gy, token):
        if isValid(self) and token == self.token:
            self.show_at(gx, gy, self.FLASH_IN_MS)
            self.hold.start(self.HOLD_MS)

    def show_at(self, gx, gy, ms=None):
        self.hold.stop()
        self.fade.stop()
        self.hide()
        self.blur = blurred(self.window().grab(), radius=16)
        self.o = 0.0
        self.fx.set_alpha(0.0)
        self.place(gx, gy)
        self.raise_()
        self.show()
        self._fade_to(1.0, ms or FluentCombo.FADE_IN_MS)

    def dismiss(self):
        self.hold.stop()
        self.token += 1
        if self.isVisible():
            self._fade_to(0.0, FluentCombo.FADE_OUT_MS)


def tip_content(widget):
    host = widget.parentWidget()
    while host is not None and not isinstance(host, QScrollArea):
        host = host.parentWidget()
    return host.widget() if host is not None else widget.window()


def tip_for(owner, attr, text):
    content = tip_content(owner)
    tip = getattr(owner, attr, None)
    if tip is None or not isValid(tip) or tip.parentWidget() is not content or tip.text != text:
        tip = HoverTip(content, text)
        setattr(owner, attr, tip)
    return tip


def site_name(url):
    host = (urlsplit(url).hostname or "").lower()
    parts = host.split(".")
    if len(parts) > 2:
        keep = 3 if len(parts[-1]) == 2 and parts[-2] in ("co", "com", "org", "net", "gov", "edu", "ac") else 2
        parts = parts[-keep:]
    return ".".join(parts) or url


class SourceLink(PathChip):
    """The download source as a small pill: a globe icon and the site's name. Clicking it copies the full URL and
    the 'Copied' bubble pops up. The pill and its text brighten slightly on hover. Its width fits its text."""
    ICON = 14
    ICON_GAP = 7

    def __init__(self):
        super().__init__("")
        self.url = self.site = ""

    def set_url(self, url):
        self.url = self.path = url
        self.site = site_name(url)
        self.updateGeometry()
        line = self.parentWidget()
        if line is not None and hasattr(line, "relayout"):
            line.relayout()
        self.update()

    def natural_width(self):
        return self.PAD * 2 + self.ICON + self.ICON_GAP + self.fm.horizontalAdvance(self.site) + 2

    def box_width(self, text_w):
        return self.width()

    def shorten(self, fm, room):
        return fm.elidedText(self.site, Qt.ElideRight, room)

    def paintEvent(self, _):
        img, p = self.canvas()
        h = self._hover
        fm = self.fm
        p.save()
        self.squish(p, self.width())
        r = self.local_rect(self.width())
        p.setBrush(QColor(255, 255, 255, int(self.fill_a + self.CHIP_WASH * h - self.CHIP_PRESS * self._press)))
        p.setPen(QPen(QColor(255, 255, 255, int(self.edge_a + self.CHIP_EDGE * h)), 1.0 / self.devicePixelRatioF()))
        p.drawPath(squircle(r, self.RADIUS))
        tone = int(self.TEXT_BASE + self.TEXT_LIFT * h)
        color = QColor(tone, tone, tone)
        d = float(self.ICON)
        icon = QRectF(self.PAD, (self.height() - d) / 2, d, d).adjusted(0.65, 0.65, -0.65, -0.65)
        pen = QPen(color, 1.3)
        pen.setCapStyle(Qt.RoundCap)
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        p.drawEllipse(icon)
        meridian = QRectF(0, 0, icon.width() * 0.46, icon.height())
        meridian.moveCenter(icon.center())
        p.drawEllipse(meridian)
        p.drawLine(QPointF(icon.left(), icon.center().y()), QPointF(icon.right(), icon.center().y()))
        x = self.PAD + d + self.ICON_GAP
        room = self.width() - x - self.PAD + 2
        text = self.site
        if fm.horizontalAdvance(text) > room:
            text = self.shorten(fm, max(room, 10))
        baseline = (self.height() - fm.height()) // 2 + fm.ascent()
        p.setPen(color)
        p.setFont(self.font())
        p.drawText(int(x), baseline, text)
        p.restore()
        p.end()
        self.flush(img)

    def mouseReleaseEvent(self, e):
        self._press_to(0.0, 420)
        if e.button() == Qt.LeftButton and self.url and self.rect().contains(e.position().toPoint()):
            QApplication.clipboard().setText(self.url)
            self.flash_copied(e.globalPosition().toPoint())

    def flash_copied(self, global_pos):
        tip_for(self, "_pop", "Copied").flash(global_pos.x(), global_pos.y())


INFO_COLUMN = 180   # least width of the version-and-size column


class SourceLine(QWidget):
    """Version and size on the left, the URL chip next to them. The two are placed here directly instead of by a
    layout, so the chip starts at the same x and has the same width in every row, and nothing moves on hover."""

    def __init__(self, sub, chip, row):
        super().__init__()
        self.sub, self.chip, self.row = sub, chip, row
        sub.setParent(self)
        chip.setParent(self)
        sub.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        sub.show()
        chip.show()
        self.setFixedHeight(SourceLink.H)
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        ActionRow.lines.add(self)

    def sizeHint(self):
        return QSize(0, SourceLink.H)

    def minimumSizeHint(self):
        return QSize(0, SourceLink.H)

    def relayout(self):
        h, info = SourceLink.H, ActionRow.info_w
        self.sub.setGeometry(0, 0, info, h)
        room = max(0, self.width() - info)
        self.chip.setGeometry(info, 0, min(self.chip.natural_width(), room), h)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.relayout()


class ActionRow(Row):
    """actions: (label, done label, kind, fn(job) -> bool). A running action's button turns into Cancel."""
    label_ready = Signal(int, str, str)
    lines = weakref.WeakSet()   # every SourceLine, so they can all share one version-and-size column
    info_w = INFO_COLUMN

    @classmethod
    def grow_info(cls, width):
        if width > cls.info_w:
            cls.info_w = width
            for line in list(cls.lines):
                if isValid(line):
                    line.relayout()

    def __init__(self, title, subtitle, actions, kernel, key, domain=None):
        icon = kernel.make_icon(key, domain, title)
        super().__init__(title, subtitle, icon)
        self.label_ready.connect(self.set_action_label)
        self.text_col.setSpacing(1)
        self.sub.setContentsMargins(0, 3, 0, 0)
        self.sub_inline = False
        self.actions, self.kernel, self.key, self.domain = list(actions), kernel, key, domain
        self.jobs = [None] * len(actions)
        self.source = None
        self.on_finish = None
        self.buttons = []
        for i, a in enumerate(actions):
            b = Button(a[0])
            b.setCursor(Qt.PointingHandCursor)
            b.setFixedWidth(self.action_width(b, (a[0], a[1])))
            b.clicked.connect(lambda _=False, i=i: self.click(i))
            self.right.addWidget(b)
            self.buttons.append(b)

    @staticmethod
    def action_width(button, labels):
        fm = QFontMetrics(button.font())
        need = max(fm.horizontalAdvance(t) for t in labels + ("Cancel", "Retry", "Download"))
        return max(ROW_ACTION_BUTTON_WIDTH, need + 24)

    def set_action_label(self, i, label, done):
        """Swap an action's button text (and its done text) after the fact; safe to emit from any thread."""
        if not isValid(self) or i >= len(self.actions):
            return
        _, _, kind, fn = self.actions[i]
        self.actions[i] = (label, done, kind, fn)
        b = self.buttons[i]
        b.setFixedWidth(self.action_width(b, (label, done)))
        self.refresh()

    def set_info(self, version, size, url=""):
        if not self.sub_inline:
            self.sub_inline = True
            self.sub.setWordWrap(False)
            self.sub.setContentsMargins(0, 0, 0, 0)
            self.sub.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
            self.text_col.setSpacing(2)
        text = f"v{version.lstrip('vV')}" + (f"  ·  {apps.human(size)}" if size else "")
        self.sub.setText(text)
        self.sub.show()
        if not url:
            return
        if self.source is None:
            self.source = SourceLink()
            self.line = SourceLine(self.sub, self.source, self)
            self.text_col.removeWidget(self.sub)
            self.text_col.addWidget(self.line)
            self.text_col.setContentsMargins(0, 0, 16, 0)  # give the URL the row's spare width
        self.source.set_url(url)
        # the shared column is as wide as the longest version-and-size text, measured at the label's real size
        f = QFont(self.sub.font())
        f.setPixelSize(13)
        ActionRow.grow_info(QFontMetrics(f).horizontalAdvance(text) + 24)
        self.line.relayout()

    def click(self, i):
        job = self.jobs[i]
        _, _, kind, fn = self.actions[i]
        if job and job.active:
            self.kernel.jobs.cancel(job)
            return
        job = Job(self.title, kind, self.key, fn, domain=self.domain)
        job.changed.connect(self.refresh)
        if self.on_finish:
            job.changed.connect(lambda j=job: self.finished(j))
        self.jobs[i] = job
        self.kernel.jobs.submit(job, parallel=(kind == "download"))
        self.refresh()

    def finished(self, job):
        """Run on_finish once when a job ends, so a button can re-check what is installed now."""
        if job.active or getattr(job, "_finish_seen", False):
            return
        job._finish_seen = True
        self.on_finish(self)

    def refresh(self):
        for (label, done, kind, _), b, job in zip(self.actions, self.buttons, self.jobs):
            busy = kind == "download" and job is not None and job.active
            if busy:
                known = job.state == "running" and job.progress is not None and job.progress >= 0
                b.show_progress(job.progress if known else None)
            else:
                b.end_progress(job is not None and job.state == "done")
            if job is None:
                text = label
            elif job.active:
                text = "Cancel"
            else:
                text = {"done": done, "cancelled": label}.get(job.state, "Retry")
            b.lifted = busy
            b.setText(text)
            b.setEnabled(True)


class ElidedLabel(QLabel):
    """Single-line label that truncates with an ellipsis (full text in the tooltip) instead of widening its parent."""

    def __init__(self, text=""):
        super().__init__()
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.setText(text)

    def setText(self, text):
        super().setText(text)

    def minimumSizeHint(self):
        return QSize(0, super().minimumSizeHint().height())

    def paintEvent(self, _):
        p = QPainter(self)
        r = self.contentsRect()
        p.setPen(self.palette().windowText().color())
        p.drawText(r, Qt.AlignLeft | Qt.AlignVCenter,
                   self.fontMetrics().elidedText(self.text(), Qt.ElideRight, r.width()))


class RowGhosts(QWidget):
    def __init__(self, parent):
        super().__init__(parent)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.items = []
        self.alpha = 1.0
        self.travel = 0.0

    def add(self, rect, pixmap, target_y=None):
        self.items.append((QRect(rect), pixmap, target_y))
        top = rect.y() if target_y is None else min(rect.y(), target_y)
        bottom = rect.bottom() if target_y is None else max(rect.bottom(), target_y + rect.height())
        area = QRect(rect.x(), top, rect.width(), bottom - top + 1)
        self.bounds = area if getattr(self, "bounds", None) is None else self.bounds.united(area)

    def fit(self):
        if getattr(self, "bounds", None) is not None:
            self.setGeometry(self.bounds)

    def set_alpha(self, v):
        self.alpha = v
        self.update()

    def set_travel(self, v):
        self.travel = v
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setOpacity(self.alpha)
        origin = self.pos()
        dpr = self.devicePixelRatioF()
        for rect, pm, target in self.items:
            y = rect.y() if target is None else rect.y() + (target - rect.y()) * self.travel
            y = round(y * dpr) / dpr
            p.drawPixmap(QPointF(rect.x() - origin.x(), y - origin.y()), pm)


class JobRow(HoverFrame):

    def __init__(self, job, kernel):
        super().__init__()
        self.setObjectName("row")
        self.job, self.kernel = job, kernel
        lay = QHBoxLayout(self)
        lay.setContentsMargins(16, 12, 16, 12)
        lay.setSpacing(14)
        lay.addWidget(kernel.make_icon(job.key or job.name, job.domain, job.name))
        col = QVBoxLayout()
        col.setSpacing(0)
        name = ElidedLabel(job.name)
        name.setStyleSheet("font-size: 15px; font-weight: 500;")
        self.bar = Bar()
        self.bar_box = QWidget()
        box = QVBoxLayout(self.bar_box)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(0)
        box.addWidget(self.bar)
        box.addStretch(1)
        self.bar_full = self.bar.maximumHeight() + 5
        self.bar_t = 1.0
        self.ready = False
        self.bar_anim = QVariantAnimation(self)
        self.bar_anim.setDuration(380)
        self.bar_anim.setEasingCurve(bezier_curve(0.4, 0.0, 0.1, 1.0))
        self.pending = None
        self.settle_anim = None
        self.bar_anim.valueChanged.connect(lambda v: self.set_bar_t(float(v)))
        self.collapse_timer = QTimer(self)
        self.collapse_timer.setSingleShot(True)
        self.collapse_timer.timeout.connect(self.collapse_bar)
        self.status = ElidedLabel()
        self.status.setObjectName("muted")
        col.addStretch(1)
        col.addWidget(name)
        col.addSpacing(5)
        col.addWidget(self.bar_box)
        col.addWidget(self.status)
        col.addStretch(1)
        lay.addLayout(col, 1)
        self.btn = Button("", "ghost")
        self.btn.setCursor(Qt.PointingHandCursor)
        self.btn.setFixedWidth(ROW_ACTION_BUTTON_WIDTH)
        self.btn.clicked.connect(self.click)
        policy = self.btn.sizePolicy()
        policy.setRetainSizeWhenHidden(True)
        self.btn.setSizePolicy(policy)
        lay.addWidget(self.btn)
        job.changed.connect(self.refresh)
        self.refresh()
        settled = self.bar_t
        self.set_bar_t(1.0)
        self.setFixedHeight(self.sizeHint().height())
        self.set_bar_t(settled)
        self.ready = True

    def set_bar_t(self, v):
        self.bar_t = v
        self.bar.set_fade(v)
        self.bar_box.setFixedHeight(round(self.bar_full * v))
        self.bar_box.setVisible(v > 0.001)

    def collapse_bar(self):
        if not self.job.active:
            self.slide_bar(0.0)
            self.settle()

    def apply_final(self, text, can_show):
        self.status.setText(text)
        self.btn.setText("Show")
        self.btn.setVisible(can_show)

    def clear_settle(self):
        if self.settle_anim is not None:
            self.settle_anim.stop()
            self.settle_anim = None
        self.status.setGraphicsEffect(None)
        self.btn.setGraphicsEffect(None)

    def settle(self):
        if self.pending is None:
            return
        self.clear_settle()
        status_fx = QGraphicsOpacityEffect(self.status)
        button_fx = QGraphicsOpacityEffect(self.btn)
        self.status.setGraphicsEffect(status_fx)
        self.btn.setGraphicsEffect(button_fx)
        anim = QVariantAnimation(self)
        anim.setDuration(380)
        anim.setStartValue(0.0)
        anim.setEndValue(1.0)
        anim.setEasingCurve(QEasingCurve.InOutSine)
        applied = []

        def swap():
            if not applied and self.pending is not None:
                applied.append(True)
                self.apply_final(*self.pending)
                self.pending = None

        def step(t):
            t = float(t)
            if t >= 0.5:
                swap()
            level = abs(2.0 * t - 1.0)
            if isValid(status_fx):
                status_fx.setOpacity(level)
            if isValid(button_fx):
                button_fx.setOpacity(level)

        def done():
            swap()
            self.settle_anim = None
            self.status.setGraphicsEffect(None)
            self.btn.setGraphicsEffect(None)

        anim.valueChanged.connect(step)
        anim.finished.connect(done)
        self.settle_anim = anim
        anim.start()

    def slide_bar(self, target):
        if not self.ready or not self.isVisible():
            self.bar_anim.stop()
            self.set_bar_t(target)
            return
        if self.bar_anim.state() == QVariantAnimation.Running and self.bar_anim.endValue() == target:
            return
        if self.bar_anim.state() != QVariantAnimation.Running and abs(self.bar_t - target) < 0.001:
            return
        self.bar_anim.stop()
        self.bar_anim.setStartValue(self.bar_t)
        self.bar_anim.setEndValue(target)
        self.bar_anim.start()

    def refresh(self):
        j = self.job
        kind = j.kind.capitalize()
        if j.active:
            self.collapse_timer.stop()
            self.pending = None
            self.clear_settle()
            self.slide_bar(1.0)
            if j.state == "running":
                self.bar.glide_to(j.progress)
            else:
                self.bar.set_value(-1)
            self.status.setText(f"{kind} · {j.message}")
            self.btn.setText("Cancel")
            self.btn.setVisible(True)
            return
        when = time.strftime("%b %d, %I:%M %p", time.localtime(j.finished_at)) if j.finished_at else ""
        text = " · ".join(x for x in (kind, j.message, when) if x)
        can_show = bool(j.path) and os.path.exists(j.path)
        if self.ready and self.bar_t > 0.001:
            self.bar.glide_to(1.0, 360)
            self.pending = (text, can_show)
            if not self.collapse_timer.isActive():
                self.collapse_timer.start(460)
        else:
            self.bar.set_value(1.0)
            self.slide_bar(0.0)
            self.pending = None
            self.apply_final(text, can_show)

    def click(self):
        if self.job.active:
            self.kernel.jobs.cancel(self.job)
        elif self.job.path and os.path.exists(self.job.path):
            target = self.job.path
            if os.path.isdir(target):
                os.startfile(target)
            else:
                subprocess.Popen(["explorer", "/select,", os.path.normpath(target)])


class IOSScrollBar(QWidget):
    """iOS-style scrollbar: a floating pill over the content that appears while scrolling or hovering
    and fades out when idle. Drag the pill, or click the strip to jump."""
    def __init__(self, area, top=6, bottom=6, pill=(5, 7), strip=14):
        super().__init__(area)
        self.PILL, self.PILL_HOVER, self.STRIP = pill[0], pill[1], strip
        self.area, self.bar = area, area.verticalScrollBar()
        self.top, self.bottom = top, bottom
        self._op = 0.0
        self.hover = False
        self.drag = None
        self.setMouseTracking(True)
        self.setCursor(Qt.ArrowCursor)
        self.fade = QVariantAnimation(self)
        self.fade.setEasingCurve(QEasingCurve.OutCubic)
        self.fade.valueChanged.connect(self._set_op)
        self._g = 0.0
        self.grow = QVariantAnimation(self)
        self.grow.setEasingCurve(QEasingCurve.OutCubic)
        self.grow.valueChanged.connect(self._set_g)
        self.idle = QTimer(self)
        self.idle.setSingleShot(True)
        self.idle.setInterval(900)
        self.idle.timeout.connect(self.dim)
        self.bar.valueChanged.connect(self.poke)
        self.bar.valueChanged.connect(lambda *_: self.update())
        self.bar.rangeChanged.connect(self.place)
        area.installEventFilter(self)
        self.place()

    def eventFilter(self, obj, e):
        if obj is self.area:
            if e.type() == QEvent.Resize:
                self.place()
            elif e.type() == QEvent.Show:
                QTimer.singleShot(0, self.poke)
        return False

    def place(self, *_):
        a = self.area
        self.setGeometry(a.width() - self.STRIP, self.top, self.STRIP, max(0, a.height() - self.top - self.bottom))
        was = self.isVisible()
        self.setVisible(self.bar.maximum() > self.bar.minimum())
        self.raise_()
        self.update()
        if self.isVisible() and not was:
            self.poke()

    def _set_op(self, v):
        self._op = float(v)
        self.update()

    def _set_g(self, v):
        self._g = float(v)
        self.update()

    def _sync_grow(self):
        target = 1.0 if (self.hover or self.drag) else 0.0
        if self.grow.state() == QVariantAnimation.Running and self.grow.endValue() == target:
            return
        self.grow.stop()
        self.grow.setStartValue(self._g)
        self.grow.setEndValue(target)
        self.grow.setDuration(180)
        self.grow.start()

    def _fade_to(self, target, ms):
        self.fade.stop()
        self.fade.setStartValue(self._op)
        self.fade.setEndValue(target)
        self.fade.setDuration(ms)
        self.fade.start()

    def poke(self, *_):
        """Show the pill and restart the idle countdown."""
        if not self.isVisible():
            return
        if self._op < 1.0 and not (self.fade.state() == QVariantAnimation.Running and self.fade.endValue() == 1.0):
            self._fade_to(1.0, 120)
        self.idle.start()

    def dim(self):
        if self.hover or self.drag:
            return
        self._fade_to(0.0, 450)

    def handle(self):
        h = self.height()
        rng = self.bar.maximum() - self.bar.minimum()
        total = rng + self.bar.pageStep()
        size = max(44.0, h * self.bar.pageStep() / total) if total > 0 else h
        y = (h - size) * (self.bar.value() - self.bar.minimum()) / rng if rng > 0 else 0.0
        return y, size

    def paintEvent(self, _):
        if self._op <= 0.01:
            return
        y, size = self.handle()
        g = self._g
        w = self.PILL + (self.PILL_HOVER - self.PILL) * g
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setOpacity(self._op)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(255, 255, 255, int(70 + 50 * g)))
        p.drawRoundedRect(QRectF(self.width() - w - 3, y, w, size), w / 2, w / 2)

    def enterEvent(self, e):
        self.hover = True
        self.idle.stop()
        self._fade_to(1.0, 120)
        self._sync_grow()

    def leaveEvent(self, e):
        self.hover = False
        self.idle.start()
        self._sync_grow()

    def mousePressEvent(self, e):
        if e.button() != Qt.LeftButton:
            return
        y, size = self.handle()
        if not (y <= e.position().y() <= y + size):
            self.scroll_to(e.position().y() - size / 2, size)
            y, size = self.handle()
        self.drag = (e.position().y(), self.bar.value())
        self._sync_grow()

    def mouseMoveEvent(self, e):
        if not self.drag:
            return
        y0, v0 = self.drag
        _, size = self.handle()
        track = self.height() - size
        rng = self.bar.maximum() - self.bar.minimum()
        if track > 0:
            self.bar.setValue(int(v0 + (e.position().y() - y0) * rng / track))

    def mouseReleaseEvent(self, e):
        self.drag = None
        self.idle.start()
        self._sync_grow()

    def scroll_to(self, y, size):
        track = self.height() - size
        rng = self.bar.maximum() - self.bar.minimum()
        if track > 0:
            self.bar.setValue(int(self.bar.minimum() + max(0.0, min(1.0, y / track)) * rng))

    def wheelEvent(self, e):
        QApplication.sendEvent(self.area.viewport(), e)


class Page(QScrollArea):
    def __init__(self, title):
        super().__init__()
        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        content = QWidget()
        content.setObjectName("content")
        self.setWidget(content)
        SmoothScroller(self)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.ios_bar = IOSScrollBar(self, top=TITLEBAR_H + 6 if CUSTOM_TITLEBAR else 6)
        outer = QHBoxLayout(content)
        outer.setContentsMargins(20, 0, 20, 0)
        col = QWidget()
        outer.addWidget(col, 1)
        self.col = QVBoxLayout(col)
        self.col.setContentsMargins(0, 34 + (TITLEBAR_H - 16 if CUSTOM_TITLEBAR else 0), 0, 36)
        self.col.setSpacing(0)
        t = QLabel(title)
        t.setObjectName("title")
        self.col.addWidget(t)

    def section(self, text):
        self.col.addSpacing(26)
        s = QLabel(text)
        s.setObjectName("section")
        self.col.addWidget(s)
        self.col.addSpacing(8)
        return s

    def add(self, w):
        self.col.addWidget(w)
        self.col.addSpacing(2)


class Overlay(QWidget):
    """Invisible click-catcher over the window; the app underneath stays untouched."""
    closed = Signal()

    def __init__(self, parent):
        super().__init__(parent)
        self.panel = None

    def mousePressEvent(self, e):
        if self.panel is None or not self.panel.geometry().contains(e.position().toPoint()):
            self.closed.emit()


class FlatLabel(QLabel):
    """Muted wrapped text drawn as vector outlines. Normal text rendering changes weight with whatever is behind
    the text (the frosted panel is translucent, so parts of one line looked bolder than others); outlines give
    every glyph the same weight and gamma, on any background."""

    def __init__(self, text, size=13, color=MUTED):
        super().__init__(text)
        self._color = QColor(color)
        self._cache = None
        self._cache_key = None
        font = self.font()
        font.setPixelSize(size)
        font.setWeight(QFont.Medium)
        self.setFont(font)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Minimum)

    def wrapped(self, width):
        fm = QFontMetricsF(self.font())
        lines, cur = [], ""
        for word in self.text().split(" "):
            trial = (cur + " " + word).strip()
            if cur and fm.horizontalAdvance(trial) > width:
                lines.append(cur)
                cur = word
            else:
                cur = trial
        if cur:
            lines.append(cur)
        return lines

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, width):
        m = self.contentsMargins()
        n = len(self.wrapped(max(1, width - m.left() - m.right())))
        return int(n * QFontMetricsF(self.font()).lineSpacing() + 0.999) + m.top() + m.bottom()

    def sizeHint(self):
        m = self.contentsMargins()
        fm = QFontMetricsF(self.font())
        return QSize(int(fm.horizontalAdvance(self.text())) + m.left() + m.right(), self.heightForWidth(10 ** 6))

    def minimumSizeHint(self):
        return QSize(10, self.heightForWidth(10 ** 6))

    def paintEvent(self, _):
        if self.width() <= 0 or self.height() <= 0:
            return
        m = self.contentsMargins()
        dpr = self.devicePixelRatioF()
        key = (self.text(), self.width(), self.height(), dpr, self._color.rgba(), self.font().key(),
               m.left(), m.top(), m.right())
        if key != self._cache_key:
            self._cache = QPixmap(round(self.width() * dpr), round(self.height() * dpr))
            self._cache.setDevicePixelRatio(dpr)
            self._cache.fill(Qt.transparent)
            self.render_text(self._cache)
            self._cache_key = key
        QPainter(self).drawPixmap(0, 0, self._cache)

    def render_text(self, target):
        m = self.contentsMargins()
        fm = QFontMetricsF(self.font())
        p = QPainter(target)
        p.setRenderHint(QPainter.Antialiasing)
        pen = QPen(self._color, 0.35)
        pen.setJoinStyle(Qt.RoundJoin)
        p.setPen(pen)
        p.setBrush(self._color)
        for i, line in enumerate(self.wrapped(max(1, self.width() - m.left() - m.right()))):
            path = QPainterPath()
            path.addText(QPointF(m.left(), m.top() + fm.ascent() + i * fm.lineSpacing()), self.font(), line)
            p.drawPath(path)
        p.end()


class Panel(QFrame):
    """Frosted-glass panel: paints a blurred copy of what is behind it, tinted dark."""
    TINT, WASH = 150, 0

    def __init__(self, parent):
        super().__init__(parent)
        self._bg = None
        self._bg_src = None
        self._cache = None

    @property
    def bg(self):
        return self._bg

    @bg.setter
    def bg(self, value):
        self._bg = value
        self._cache = None
        self.update()

    @property
    def bg_src(self):
        return self._bg_src

    @bg_src.setter
    def bg_src(self, value):
        self._bg_src = value
        self._cache = None

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._cache = None

    def paintEvent(self, _):
        dpr = self.devicePixelRatioF()
        size = QSize(round(self.width() * dpr), round(self.height() * dpr))
        if self._cache is None or self._cache.size() != size:
            cache = QPixmap(size)
            cache.setDevicePixelRatio(dpr)
            cache.fill(Qt.transparent)
            self.paint_surface(cache)
            self._cache = cache
        p = QPainter(self)
        p.drawPixmap(0, 0, self._cache)

    def paint_surface(self, target):
        p = QPainter(target)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        r = QRectF(self.rect()).adjusted(1.0, 1.0, -1.0, -1.0)
        path = QPainterPath()
        path.addPath(squircle(r, 18))
        src = None
        if self.bg and self.bg_src is not None:
            src = self.bg_src
        elif self.bg:
            k = self.bg.width() / max(self.window().width(), 1)
            g = self.geometry()
            src = QRectF(g.x() * k, g.y() * k, g.width() * k, g.height() * k)
        p.setCompositionMode(QPainter.CompositionMode_Source)
        if src is not None and src.width() > 0 and src.height() > 0:
            sx, sy = self.width() / src.width(), self.height() / src.height()
            brush = QBrush(self.bg)
            brush.setTransform(QTransform(sx, 0, 0, sy, -src.x() * sx, -src.y() * sy))
            p.fillPath(path, brush)
        else:
            p.fillPath(path, QColor(BG))
        p.setCompositionMode(QPainter.CompositionMode_SourceOver)
        p.fillPath(path, QColor(14, 14, 14, self.TINT))
        if self.WASH:
            p.fillPath(path, QColor(255, 255, 255, self.WASH))
        p.setPen(QPen(QColor(255, 255, 255, 18), 1))
        p.drawPath(path)
        p.end()


class ApplicationsHost(QWidget):
    def __init__(self, page, edit, extra=None):
        super().__init__()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(page)
        self.dock = SearchDock(page, edit, extra)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.dock.place()


class ClearButton(QAbstractButton):
    """Small X that wipes a search field; the glyph brightens on hover."""
    SIZE = 28

    def __init__(self, parent):
        super().__init__(parent)
        self.setFixedSize(self.SIZE, self.SIZE)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.NoFocus)
        self._hover = 0.0
        self.anim = QPropertyAnimation(self, b"hover", self)
        self.anim.setEasingCurve(QEasingCurve.InOutSine)

    def get_hover(self):
        return self._hover

    def set_hover(self, v):
        self._hover = v
        self.update()

    hover = Property(float, get_hover, set_hover)

    def glide(self, end, ms=None):
        hover_go(self.anim, self._hover, end)

    def enterEvent(self, e):
        self.glide(1.0, 160)
        super().enterEvent(e)

    def leaveEvent(self, e):
        self.glide(0.0, 220)
        super().leaveEvent(e)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        c = QRectF(self.rect()).center()
        v = round(lerp(120, 235, self._hover))
        p.setPen(QPen(QColor(v, v, v), 1.6, Qt.SolidLine, Qt.RoundCap))
        d = 4.5
        p.drawLine(QPointF(c.x() - d, c.y() - d), QPointF(c.x() + d, c.y() + d))
        p.drawLine(QPointF(c.x() - d, c.y() + d), QPointF(c.x() + d, c.y() - d))


class PillLink(QAbstractButton):
    """Quiet pill-shaped text button: a faint fill that lightens on hover."""
    H = 28

    def __init__(self, text, size=13):
        super().__init__()
        self.setText(text)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.NoFocus)
        f = QFont(self.font())
        f.setPixelSize(size)
        f.setStyleStrategy(QFont.NoSubpixelAntialias)
        self.setFont(f)
        self.setFixedSize(QFontMetrics(f).horizontalAdvance(text) + 28, self.H)
        self._hover = 0.0
        self.anim = QPropertyAnimation(self, b"hover", self)
        self.anim.setEasingCurve(QEasingCurve.InOutSine)

    def get_hover(self):
        return self._hover

    def set_hover(self, v):
        self._hover = v
        self.update()

    hover = Property(float, get_hover, set_hover)

    def glide(self, end):
        hover_go(self.anim, self._hover, end)

    def enterEvent(self, e):
        self.glide(1.0)
        super().enterEvent(e)

    def leaveEvent(self, e):
        self.glide(0.0)
        super().leaveEvent(e)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(255, 255, 255, int(16 + HOVER_WASH * self._hover)))
        p.drawRoundedRect(QRectF(self.rect()), self.H / 2, self.H / 2)
        p.setPen(QColor(226, 226, 226))
        p.drawText(self.rect(), Qt.AlignCenter, self.text())


class SystemIcon(QWidget):
    """Status icon for the result badge, kept minimal: a flat, muted squircle with a thin white glyph. Green with a
    check for success, amber with an exclamation mark for a failure, grey with three dots while working. Changing
    state glides the colour, cross-fades the glyph and gives the squircle a small pop. Drawn on a 24-unit grid."""
    S, GRID, PAD = 20, 24.0, 4
    COLORS = {None: (104, 104, 110), True: (48, 164, 92), False: (224, 158, 56), "reverted": (64, 128, 214)}

    def __init__(self, parent):
        super().__init__(parent)
        self.setFixedSize(self.S + 2 * self.PAD, self.S + 2 * self.PAD)
        self.ok, self.prev, self.t = True, True, 1.0
        c, half, n = self.GRID / 2, self.GRID / 2 - 0.5, 4.6
        pts = QPolygonF()
        for k in range(241):
            a = 2 * math.pi * k / 240
            cs, sn = math.cos(a), math.sin(a)
            pts.append(QPointF(c + half * math.copysign(abs(cs) ** (2 / n), cs),
                               c + half * math.copysign(abs(sn) ** (2 / n), sn)))
        self.shape = pts
        self.tick = QPainterPath()
        self.tick.moveTo(7.4, 12.4)
        self.tick.lineTo(10.4, 15.3)
        self.tick.lineTo(16.6, 8.8)
        self.stem = QRectF(11.0, 6.6, 2.0, 7.2)
        self.dot = QPointF(12.0, 17.0)
        undo = QPainterPath()
        undo.moveTo(3, 12)
        undo.arcTo(QRectF(3, 3, 18, 18), 180, 315)
        undo.lineTo(3, 8)
        undo.moveTo(3, 3)
        undo.lineTo(3, 8)
        undo.lineTo(8, 8)
        self.undo = QTransform().translate(12, 12).scale(0.66, 0.66).translate(-12, -12).map(undo)
        self.anim = QVariantAnimation(self)
        self.anim.setStartValue(0.0)
        self.anim.setEndValue(1.0)
        self.anim.setDuration(380)
        self.anim.setEasingCurve(QEasingCurve.OutCubic)
        self.anim.valueChanged.connect(self.set_t)
        self.phase = 0.0
        self.wave = QVariantAnimation(self)
        self.wave.setStartValue(0.0)
        self.wave.setEndValue(1.0)
        self.wave.setDuration(1100)
        self.wave.setLoopCount(-1)
        self.wave.valueChanged.connect(self.set_phase)

    def set_phase(self, v):
        self.phase = float(v)
        self.update()

    def sync_wave(self):
        active = self.isVisible() and (self.ok is None or (self.prev is None and self.t < 1.0))
        running = self.wave.state() == QAbstractAnimation.Running
        if active and not running:
            self.wave.start()
        elif not active and running:
            self.wave.stop()

    def showEvent(self, e):
        super().showEvent(e)
        self.sync_wave()

    def hideEvent(self, e):
        super().hideEvent(e)
        self.sync_wave()

    def set_t(self, v):
        self.t = float(v)
        self.sync_wave()
        self.update()

    def set_ok(self, ok, animate=False):
        """True: success. False: failure. None: still working. "reverted": a change was undone."""
        if animate and ok != self.ok:
            self.prev, self.ok, self.t = self.ok, ok, 0.0
            self.anim.stop()
            self.anim.start()
        else:
            self.anim.stop()
            self.prev, self.ok, self.t = ok, ok, 1.0
        self.sync_wave()
        self.update()

    def glyph(self, p, state, alpha):
        if alpha <= 0.01:
            return
        white = QColor(255, 255, 255, int(245 * min(alpha, 1.0)))
        if state is None:
            p.setPen(Qt.NoPen)
            for i, x in enumerate((7.2, 12.0, 16.8)):
                w = (self.phase - i * 0.16) % 1.0
                lift = math.sin(math.pi * w / 0.5) if w < 0.5 else 0.0
                dot = QColor(white)
                dot.setAlpha(int(white.alpha() * (0.55 + 0.45 * lift)))
                p.setBrush(dot)
                p.drawEllipse(QPointF(x, 12.0 - 2.4 * lift), 1.5, 1.5)
        elif state == "reverted":
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(white, 2.0, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.drawPath(self.undo)
        elif state:
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(white, 2.0, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.drawPath(self.tick)
        else:
            p.setPen(Qt.NoPen)
            p.setBrush(white)
            p.drawRoundedRect(self.stem, 1.0, 1.0)
            p.drawEllipse(self.dot, 1.2, 1.2)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.translate(self.PAD, self.PAD)
        p.scale(self.S / self.GRID, self.S / self.GRID)
        pop = 1 + 0.18 * math.sin(math.pi * self.t)
        p.translate(self.GRID / 2, self.GRID / 2)
        p.scale(pop, pop)
        p.translate(-self.GRID / 2, -self.GRID / 2)
        a, b = self.COLORS[self.prev], self.COLORS[self.ok]
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(*(int(a[k] + (b[k] - a[k]) * self.t) for k in range(3))))
        p.drawPolygon(self.shape)
        if self.t >= 1.0:
            self.glyph(p, self.ok, 1.0)
        else:
            self.glyph(p, self.prev, 1.0 - min(1.0, self.t / 0.4))
            self.glyph(p, self.ok, max(0.0, (self.t - 0.4) / 0.6))


class BadgeZoom(QGraphicsEffect):
    """Draws a widget scaled around its centre and faded: the zoom in / out of the result badge."""

    def __init__(self, parent, k, o):
        super().__init__(parent)
        self.k, self.o = k, o

    def set_state(self, k, o):
        self.k, self.o = k, o
        self.update()

    def boundingRectFor(self, rect):
        return rect.adjusted(-24, -24, 24, 24)

    def draw(self, painter):
        offset = QPoint()
        pm = self.sourcePixmap(Qt.DeviceCoordinates, offset, QGraphicsEffect.NoPad)
        painter.save()
        painter.setWorldTransform(QTransform())
        painter.setRenderHints(QPainter.SmoothPixmapTransform | QPainter.Antialiasing)
        painter.setOpacity(self.o)
        c = QPointF(offset.x() + pm.width() / 2, offset.y() + pm.height() / 2)
        painter.translate(c)
        painter.scale(self.k, self.k)
        painter.translate(-c)
        painter.drawPixmap(offset, pm)
        painter.restore()


NOTIFY_LOG = os.path.join(os.environ.get("APPDATA", ""), "kernel", "notify_debug.log")


def notify_trace(event, detail=""):
    try:
        os.makedirs(os.path.dirname(NOTIFY_LOG), exist_ok=True)
        if os.path.exists(NOTIFY_LOG) and os.path.getsize(NOTIFY_LOG) > 262144:
            os.remove(NOTIFY_LOG)
        caller = sys._getframe(2).f_code.co_name
        stamp = f"{time.strftime('%H:%M:%S')}.{int(time.time() * 1000) % 1000:03d}"
        with open(NOTIFY_LOG, "a", encoding="utf-8") as f:
            f.write(f"{stamp} [{threading.current_thread().name}] {event} <- {caller} {detail}\n")
    except Exception:
        pass


class ResultPopup(Panel):
    """Badge that zooms in at the top of the window to say an action ran: a status icon, what ran, what
    happened. It zooms out by itself after 2.5 s; the X or Esc
    closes it sooner and "View log" opens the Activity page."""
    view_log = Signal()
    H, GAP, SHOW_MS = 56, 14, 2500
    TEXT_PX = 14
    BAR_ROOM = 24
    BAR_H, BAR_GAP = 4, 4
    IN, OUT = 0.6, 0.92
    TINT, WASH = 100, 7

    def __init__(self, parent):
        super().__init__(parent)
        self.failed, self.note = False, ""
        self.progress = None
        self.marquee = False
        self.glass = None
        self.out = False
        self.k, self.o = 1.0, 0.0
        self.ok = True
        self.zoom = None
        self.bar = QTimer(self)
        self.bar.setSingleShot(True)
        self.bar.setInterval(self.SHOW_MS)
        self.bar.timeout.connect(self.dismiss)
        self.tick = QTimer(self)
        self.tick.setInterval(40)
        self.tick.timeout.connect(self.live)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(18, 0, 14, 0)
        lay.setSpacing(10)
        self.icon = SystemIcon(self)
        lay.addWidget(self.icon)
        col = QVBoxLayout()
        col.setSpacing(1)
        col.addStretch()
        self.title = TintLabel("", TEXT)
        tf = QFont(self.title.font())
        tf.setPixelSize(self.TEXT_PX)
        tf.setWeight(QFont.Medium)
        self.title.setFont(tf)
        self.sub = TintLabel("", MUTED)
        sf = QFont(self.sub.font())
        sf.setPixelSize(self.TEXT_PX)
        self.sub.setFont(sf)
        col.addWidget(self.title)
        col.addWidget(self.sub)
        col.addStretch()
        lay.addLayout(col)
        lay.addSpacing(24)
        link = PillLink("View log", self.TEXT_PX)
        link.clicked.connect(self.view_log)
        lay.addWidget(link)
        x = ClearButton(self)
        x.clicked.connect(self.dismiss)
        lay.addWidget(x)
        self.setFixedHeight(self.H)
        self.hide()

    def snap(self, width=None, height=None):
        """Blur the page content behind the badge. Same method as the Downloads pill and the search dock: grab the
        page (a window grab has a transparent background, so the blur of it came out as flat dark). width: the
        widest the badge will get, so one capture covers a whole width change."""
        win = self.parentWidget()
        self.bg, self.bg_src, self.glass = None, None, None
        cur = win.stack.currentWidget()
        page = cur if isinstance(cur, QAbstractScrollArea) else cur.findChild(QAbstractScrollArea)
        if page is None:
            return
        w = max(width or 0, self.width())
        g = QRect((win.width() - w) // 2, TITLEBAR_H + self.GAP, w, max(height or 0, self.height()))
        m = 24
        area = QRect(page.mapTo(win, QPoint(0, 0)), page.size())
        region = g.adjusted(-m, -m, m, m) & area
        if region.isEmpty():
            return
        shot = page.grab(QRect(page.mapFrom(win, region.topLeft()), region.size()))
        if shot.isNull():
            return
        shot.setDevicePixelRatio(1.0)
        self.bg = blurred(shot, radius=18)
        self.cap_region, self.cap_k = region, self.bg.width() / region.width()
        self.fit_glass()

    def fit_glass(self):
        """Cut the captured blur to the badge's current size and position."""
        if self.bg is None:
            return
        win, k = self.parentWidget(), self.cap_k
        g = QRect((win.width() - self.width()) // 2, TITLEBAR_H + self.GAP, self.width(), self.height())
        off = g.topLeft() - self.cap_region.topLeft()
        self.bg_src = QRectF(off.x() * k, off.y() * k, g.width() * k, g.height() * k)
        self.build_glass()

    def build_glass(self):
        """Compose blur + tint + rounded corners into one picture. The zoom effect then animates a finished
        picture instead of repainting the glass on every frame, so the blur is there from the first frame."""
        dpr = self.devicePixelRatioF()
        w, h = self.width(), self.height()
        origin = self.mapTo(self.window(), QPoint(0, 0))
        self.glass_size = (w, h, origin.x(), origin.y())
        img = QImage(max(math.ceil(w * dpr), 1), max(math.ceil(h * dpr), 1), QImage.Format_ARGB32_Premultiplied)
        img.setDevicePixelRatio(dpr)
        img.fill(Qt.transparent)
        p0 = QPainter(img)
        p0.fillRect(QRectF(0, 0, w, h), QColor(BG))
        p0.end()
        p = QPainter(img)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        full = QRectF(0, 0, w, h)
        p.drawPixmap(full, self.bg, self.bg_src)
        p.fillRect(full, QColor(14, 14, 14, self.TINT))
        if self.WASH:
            p.fillRect(full, QColor(255, 255, 255, self.WASH))
        hair = 1.0 / dpr
        line = device_snap(self, full)
        path = QPainterPath()
        path.addPath(squircle(line.adjusted(-hair / 2, -hair / 2, hair / 2, hair / 2), 18))
        edge = QPainterPath()
        edge.addPath(squircle(line, 18))
        mask = QImage(img.size(), QImage.Format_ARGB32_Premultiplied)
        mask.setDevicePixelRatio(dpr)
        mask.fill(Qt.transparent)
        mp = QPainter(mask)
        mp.setRenderHint(QPainter.Antialiasing)
        mp.fillPath(path, QColor(0, 0, 0, 255))
        mp.end()
        p.setCompositionMode(QPainter.CompositionMode_DestinationIn)
        p.drawImage(0, 0, mask)
        p.setCompositionMode(QPainter.CompositionMode_SourceOver)
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(QColor(255, 255, 255, 18), hair))
        p.drawPath(edge)
        p.end()
        self.glass = img

    def paintEvent(self, e):
        if self.glass is None:
            super().paintEvent(e)
            return
        origin = self.mapTo(self.window(), QPoint(0, 0))
        if self.bg is not None and getattr(self, "glass_size", None) != (self.width(), self.height(), origin.x(), origin.y()):
            self.fit_glass()
        p = QPainter(self)
        p.drawImage(0, 0, self.glass)
        if self.progress is not None:
            p.setRenderHint(QPainter.Antialiasing)
            p.setPen(Qt.NoPen)
            bh = self.BAR_H
            left, width, y = 28, self.width() - 56, self.H + self.BAR_GAP
            appear = max(0.0, min(1.0, (self.height() - self.H) / self.BAR_ROOM))
            appear = appear * appear * (3 - 2 * appear)
            p.setBrush(QColor(255, 255, 255, int(30 * appear)))
            p.drawRoundedRect(QRectF(left, y, width, bh), bh / 2, bh / 2)
            p.setBrush(QColor(255, 255, 255, int(200 * appear)))
            if self.marquee:
                track = QPainterPath()
                track.addRoundedRect(QRectF(left, y, width, bh), bh / 2, bh / 2)
                p.setClipPath(track)
                t = (time.monotonic() * 0.7) % 1.0
                t = t * t * (3 - 2 * t)
                seg = width * 0.3
                p.drawRoundedRect(QRectF(left - seg + (width + seg) * t, y, seg, bh), bh / 2, bh / 2)
            else:
                p.drawRoundedRect(QRectF(left, y, max(float(bh), width * self.progress), bh), bh / 2, bh / 2)

    def live(self):
        if not self.isVisible():
            self.tick.stop()
            return
        if WindowState.moving:
            return
        grow = getattr(self, "grow", None)
        if grow is not None and grow.state() == QAbstractAnimation.Running:
            return
        widen = getattr(self, "widen_anim", None)
        if widen is not None and widen.state() == QAbstractAnimation.Running:
            return
        self.snap()
        self.update()

    def home(self):
        p = self.parentWidget()
        self.move((p.width() - self.width()) // 2, TITLEBAR_H + self.GAP)

    def place(self):
        if self.isVisible():
            self.home()

    def set_room(self, on):
        """Make the badge taller for the progress bar (on) or put it back to normal height (off)."""
        lay = self.layout()
        if getattr(self, "grow", None) is not None:
            self.grow.stop()
        if not on:
            lay.setContentsMargins(18, 0, 14, 0)
            self.setFixedHeight(self.H)
            return
        self.snap(height=self.H + self.BAR_ROOM)
        self.grow = QVariantAnimation(self)
        self.grow.setStartValue(float(self.height()))
        self.grow.setEndValue(float(self.H + self.BAR_ROOM))
        self.grow.setDuration(340)
        self.grow.setEasingCurve(QEasingCurve.OutCubic)

        def step(v):
            h = int(round(float(v)))
            self.setFixedHeight(h)
            lay.setContentsMargins(18, 0, 14, max(0, h - self.H))
            self.fit_glass()
            self.update()
        self.grow.valueChanged.connect(step)
        self.grow.start()

    def show_progress(self, fraction, text=""):
        """A running operation reports how far along it is: a thin bar along the bottom edge and, if given, a new
        subtitle (like "Step 2/4 · DISM RestoreHealth · 45%"). Ignored unless the badge is showing "working"."""
        if not self.isVisible() or self.ok is not None:
            return
        if text:
            notify_trace("progress", f"{fraction:.2f} {text!r}")
        first = self.progress is None
        if fraction <= -1.5:
            self.marquee = True
            if first:
                self.progress = 0.0
        elif fraction >= 0:
            self.marquee = False
            self.progress = max(0.0, min(1.0, float(fraction)))
        elif first:
            self.progress = 0.0
        if first:
            self.set_room(True)
        if text:
            self.sub.set_progress(1.0)
            room = min(520, self.parentWidget().width() - 48) - 210
            self.sub.setText(QFontMetrics(self.sub.font()).elidedText(text, Qt.ElideRight, room))
            lay = self.layout()
            lay.invalidate()
            lay.activate()
            wanted = lay.sizeHint().width()
            if wanted > max(self.width(), getattr(self, "widen_to", 0)):
                self.widen(wanted)
        self.update()

    def widen(self, target):
        """Glide the badge wider to fit longer progress text, instead of jumping. One blur capture covers the whole
        change, and the live refresh pauses meanwhile, so the glass never runs out on the right."""
        self.stop_widen()
        w0 = self.width()
        self.widen_to = target
        self.snap(max(w0, target))
        self.tick.stop()
        anim = QVariantAnimation(self)
        anim.setStartValue(float(w0))
        anim.setEndValue(float(target))
        anim.setDuration(280)
        anim.setEasingCurve(QEasingCurve.OutCubic)

        def step(v):
            if not self.isVisible():
                anim.stop()
                return
            w = int(round(float(v)))
            if w != self.width():
                self.setFixedWidth(w)
                self.home()
                self.fit_glass()
            self.update()

        def finished():
            self.widen_to = 0
            if self.isVisible():
                self.tick.start()
        anim.valueChanged.connect(step)
        anim.finished.connect(finished)
        self.widen_anim = anim
        anim.start()

    def stop_widen(self):
        anim = getattr(self, "widen_anim", None)
        if anim is not None:
            self.widen_anim = None
            anim.stop()
        self.widen_to = 0

    def add_line(self, text):
        text = str(text)
        if text.startswith("FAILED") and not self.failed:
            self.failed = True
            self.note = text[len("FAILED"):].lstrip(": ").split(" (at ")[0]

    def show_text(self, title, sub, ok=True, fresh=False):
        """fresh: a new event (the badge pops again, even if one is up). Otherwise a badge that is already on
        screen is changed in place: the same event moving from working to its result."""
        notify_trace("show_text", f"fresh={fresh} ok={ok} {title!r} {sub!r} visible={self.isVisible()} out={self.out} o={self.o:.2f}")
        if self.isVisible() and not self.out and self.o > 0.05:
            if fresh:
                self.repop(title, sub, ok)
            else:
                self.morph(title, sub, ok)
        else:
            self.reveal(title, sub, ok)

    def repop(self, title, sub, ok):
        """A new event while a badge is up: the badge turns into it in place, the way a working badge turns into its
        result. The text cross-fades, the icon changes and the width glides, instead of the text swapping, the width
        jumping and the whole badge popping again. Each repeat also gives the badge a small bump, so clicking
        again (even for the same text) visibly registers."""
        gliding = getattr(self, "glide", None) is not None and self.glide.state() == QAbstractAnimation.Running
        if (ok == self.ok and self.progress is None and self.title.toolTip() == title
                and self.sub.toolTip() == sub):
            self.bump()
            if not gliding and self.zoom is None:
                self.rest()
            return
        self.swap(title, sub, ok)
        self.bump()

    def swap(self, title, sub, ok):
        """A new event while a badge is up: the badge glides to the new width, the icon changes, and only the new
        text fades in. The previous message is gone at once, so it never lingers underneath the new one."""
        self.bar.stop()
        self.stop_widen()
        glide = getattr(self, "glide", None)
        if glide is not None:
            glide.stop()
            self.glide = None
        title_new, sub_new = self.title.toolTip() != title, self.sub.toolTip() != sub
        w0, w1 = self.width(), self.fill(title, sub, ok, animate=True)
        self.title.old = self.sub.old = ""
        self.title.set_progress(0.0 if title_new else 1.0)
        self.sub.set_progress(0.0 if sub_new else 1.0)
        self.tick.stop()
        self.snap(max(w0, w1))
        self.glide = QVariantAnimation(self)
        self.glide.setStartValue(0.0)
        self.glide.setEndValue(1.0)
        self.glide.setDuration(320)
        self.glide.setEasingCurve(QEasingCurve.Linear)
        grow = QEasingCurve(QEasingCurve.OutCubic)

        def step(v):
            v = float(v)
            fade = 0.4 + 0.6 * min(1.0, v / 0.7)
            if title_new:
                self.title.set_progress(fade)
            if sub_new:
                self.sub.set_progress(fade)
            w = int(round(w0 + (w1 - w0) * grow.valueForProgress(v)))
            if w != self.width():
                self.setFixedWidth(w)
                self.home()
                self.fit_glass()
            self.update()

        def finished():
            self.title.set_progress(1.0)
            self.sub.set_progress(1.0)
            self.tick.start()
            if self.zoom is None:
                self.rest()
        self.glide.valueChanged.connect(step)
        self.glide.finished.connect(finished)
        self.glide.start()

    def bump(self):
        """A quick, slight swell and settle of the badge: feedback that another click landed. Skipped while the
        badge is zooming in or out, where it would fight that animation."""
        if getattr(self, "pulse", None) is not None:
            self.pulse.stop()
        if self.zoom is not None or self.out:
            return
        fx = BadgeZoom(self, 1.0, 1.0)
        self.setGraphicsEffect(fx)
        self.pulse = QVariantAnimation(self)
        self.pulse.setStartValue(0.0)
        self.pulse.setEndValue(1.0)
        self.pulse.setDuration(420)
        self.pulse.setEasingCurve(QEasingCurve.Linear)

        def step(v):
            v = float(v)
            if v < 0.22:
                u = v / 0.22
                h = 1 - (1 - u) ** 3
            else:
                u = (v - 0.22) / 0.78
                h = 1 - u * u * (3 - 2 * u)
            fx.set_state(1.0 + 0.035 * h, 1.0)

        def finished():
            self.pulse = None
            if self.zoom is None and not self.out:
                self.setGraphicsEffect(None)
        self.pulse.valueChanged.connect(step)
        self.pulse.finished.connect(finished)
        self.pulse.start()

    def fill(self, title, sub, ok, animate=False):
        """Put new text and icon in (with a transition if animate) and return the width the badge needs."""
        room = min(520, self.parentWidget().width() - 48) - 210
        self.ok = ok
        self.progress, self.marquee = None, False
        self.set_room(False)
        self.icon.set_ok(ok, animate)
        title_text = QFontMetrics(self.title.font()).elidedText(title, Qt.ElideRight, room)
        sub_text = QFontMetrics(self.sub.font()).elidedText(sub, Qt.ElideRight, room)
        if animate:
            self.title.fade_to(title_text)
            self.sub.fade_to(sub_text)
        else:
            for label, text in ((self.title, title_text), (self.sub, sub_text)):
                label.set_progress(1.0)
                label.setText(text)
        self.title.setToolTip(title)
        self.sub.setToolTip(sub)
        lay = self.layout()
        lay.invalidate()
        lay.activate()
        return lay.sizeHint().width()

    def reveal(self, title, sub, ok):
        self.stop_widen()
        glide = getattr(self, "glide", None)
        if glide is not None:
            glide.stop()
            self.glide = None
        self.setFixedWidth(self.fill(title, sub, ok))
        self.snap()
        self.bar.stop()
        self.animate(self.IN, 1.0, 0.0, 1.0, False, 340, QEasingCurve.OutQuint)

    def morph(self, title, sub, ok):
        """Turn the badge that is already showing into the next state (working -> applied / failed). One
        animation drives everything: the old text drifts up and fades, the new text rises in, the icon changes
        colour and glyph with a small pop, and the width glides to fit."""
        self.bar.stop()
        self.stop_widen()
        if getattr(self, "glide", None) is not None:
            self.glide.stop()
        w0, w1 = self.width(), self.fill(title, sub, ok, animate=True)
        self.tick.stop()
        self.snap(max(w0, w1))
        self.glide = QVariantAnimation(self)
        self.glide.setStartValue(0.0)
        self.glide.setEndValue(1.0)
        self.glide.setDuration(380)
        self.glide.setEasingCurve(QEasingCurve.Linear)
        curve = QEasingCurve(QEasingCurve.OutCubic)

        def step(v):
            v = float(v)
            self.title.set_progress(v)
            self.sub.set_progress(v)
            w = int(round(w0 + (w1 - w0) * curve.valueForProgress(min(1.0, v * 1.4))))
            if w != self.width():
                self.setFixedWidth(w)
                self.home()
                self.fit_glass()
            self.update()

        def finished():
            self.title.set_progress(1.0)
            self.sub.set_progress(1.0)
            self.tick.start()
            if self.zoom is None:
                self.rest()
        self.glide.valueChanged.connect(step)
        self.glide.finished.connect(finished)
        self.glide.start()

    def rest(self):
        """The badge is settled: leave it up for a few seconds. One that says it is still working stays until the
        operation reports its result (a repair can take many minutes), which replaces it."""
        if self.ok is None:
            self.bar.stop()
        else:
            self.bar.start(self.SHOW_MS)

    def animate(self, k0, k1, o0, o1, hide, ms, ease, then=None):
        if self.zoom:
            self.zoom.stop()
        if getattr(self, "pulse", None) is not None:
            self.pulse.stop()
            self.pulse = None
        self.out = hide
        fx = BadgeZoom(self, k0, o0)
        self.setGraphicsEffect(fx)
        self.home()
        self.show()
        self.raise_()
        self.tick.stop()

        curve = QEasingCurve(ease)
        clock = {"n": 0, "t0": 0.0, "over": False}

        def finish():
            if not clock["over"]:
                clock["over"] = True
                self.done(hide, then)

        def step(_):
            now = time.perf_counter()
            clock["n"] += 1
            if clock["n"] == 1:
                p = 0.0
            else:
                if clock["n"] == 2:
                    clock["t0"] = now
                p = min((now - clock["t0"]) * 1000.0 / ms, 1.0)
            v = curve.valueForProgress(p)
            self.k, self.o = k0 + (k1 - k0) * v, o0 + (o1 - o0) * v
            fx.set_state(self.k, self.o)
            if p >= 1.0:
                anim.stop()
                finish()

        anim = QVariantAnimation(self)
        anim.setStartValue(0.0)
        anim.setEndValue(1.0)
        anim.setDuration(ms + 400)
        anim.setEasingCurve(QEasingCurve.Linear)
        anim.valueChanged.connect(step)
        anim.finished.connect(finish)
        self.zoom = anim
        anim.start()

    def done(self, hide, then=None):
        self.setGraphicsEffect(None)
        self.zoom = None
        self.out = False
        if then:
            then()
        elif hide:
            self.tick.stop()
            self.hide()
            self.k, self.o = 1.0, 0.0
        else:
            self.rest()
            self.tick.start()

    def dismiss(self):
        notify_trace("dismiss", f"visible={self.isVisible()} out={self.out}")
        if self.isVisible() and not self.out:
            self.bar.stop()
            self.animate(self.k, self.OUT, self.o, 0.0, True, 200, QEasingCurve.InCubic)


class SearchDock(QWidget):
    """Search field pinned over the bottom of a scrolling page, frosted over whatever scrolls behind it."""
    H, GAP = 54, 37
    MAX_GROW = 28
    GROW_H = 0.05
    HOVER_SCALE = 0.45
    PAD_X, PAD_Y = 16, 2
    WIDTH = 700

    def __init__(self, page, edit, extra=None):
        super().__init__(page.parentWidget())
        self.page = page
        self.edit = edit
        self.extra = extra
        self.extra_w = extra.width() if extra is not None else 0
        if extra is not None:
            extra.setParent(self)
            extra.setMinimumSize(0, 0)
            extra.setMaximumSize(16777215, 16777215)
            extra.show()
        self._focus = 0.0
        self._base_rect = QRect()
        self._pill = QRectF()
        self.backdrop = QPixmap()
        self.backdrop_src = QRectF()
        self.backdrop_k = 1.0
        self.focus_anim = QVariantAnimation(self)
        self.focus_anim.setDuration(380)
        curve = QEasingCurve(QEasingCurve.BezierSpline)
        curve.addCubicBezierSegment(QPointF(0.32, 0.0), QPointF(0.15, 1.0), QPointF(1.0, 1.0))
        self.focus_anim.setEasingCurve(curve)
        self.focus_anim.valueChanged.connect(self._set_focus)
        self._hover, self._hvel, self._htarget, self._hlast, self._hfresh = 0.0, 0.0, 0.0, 0.0, False
        self._hgoal = 0.0
        self.hover_timer = QTimer(self)
        self.hover_timer.setTimerType(Qt.PreciseTimer)
        self.hover_timer.timeout.connect(self.hover_step)
        edit.setParent(self)
        edit.setFrame(False)
        reserved = 54
        edit.setStyleSheet("QLineEdit { background: transparent; border: none; padding: 0 %dpx 0 22px; "
                           "font-size: 15px; selection-background-color: #444444; }" % reserved)
        self.clear_btn = ClearButton(self)
        self.clear_btn.clicked.connect(self.clear_search)
        self.clear_btn.setVisible(bool(edit.text()))
        edit.textChanged.connect(lambda text: self.clear_btn.setVisible(bool(text)))
        self.hold_until = 0.0
        self.tick = QTimer(self)
        self.tick.setInterval(250)
        self.tick.timeout.connect(self.refresh)
        self.tick.start()
        page.verticalScrollBar().valueChanged.connect(self.capture_backdrop)
        app = QApplication.instance()
        if app:
            app.focusChanged.connect(self.focus_changed)
        self.edit.installEventFilter(self)
        self.ph_x = 30.0
        self.ph_text, self.ph_alpha = "Search", 1.0
        edit.setPlaceholderText("")
        self.ph_anim = QVariantAnimation(self)
        self.ph_anim.setEasingCurve(QEasingCurve.OutCubic)
        self.ph_anim.valueChanged.connect(self._set_ph_alpha)
        edit.textChanged.connect(lambda _t: self.fade_placeholder(self.edit.hasFocus()))

    def _set_ph_alpha(self, v):
        self.ph_alpha = float(v)
        self.update()

    def fade_placeholder(self, focused):
        """Placeholder stays (and keeps typing) while the field is empty, even when focused; it fades out
        once the user types something and back in when the field is emptied."""
        target = 0.0 if self.edit.text() else 1.0
        if abs(self.ph_alpha - target) < 0.01 and self.ph_anim.state() != QVariantAnimation.Running:
            return
        self.ph_anim.stop()
        self.ph_anim.setStartValue(self.ph_alpha)
        self.ph_anim.setEndValue(target)
        self.ph_anim.setDuration(70 if target == 0.0 else 320)
        self.ph_anim.start()

    def focus_changed(self, old, new):
        if old is self.edit or new is self.edit:
            self.animate_focus(new is self.edit)
            self.fade_placeholder(new is self.edit)

    def eventFilter(self, obj, event):
        if obj is self.edit and event.type() == QEvent.MouseButtonPress:
            self.edit.setFocus(Qt.MouseFocusReason)
            self.animate_focus(True)
        return False

    def clear_search(self):
        self.edit.clear()
        self.edit.setFocus(Qt.MouseFocusReason)

    def _set_focus(self, v):
        self._focus = float(v)
        self.update_geometry()
        self.update()

    def animate_hover(self, hovered):
        """Enter/leave events only wake the follower; it reads the cursor itself (see hover_step)."""
        if not self.hover_timer.isActive():
            hz = self.screen().refreshRate() if self.screen() else 60.0
            self.hover_timer.setInterval(max(4, int(1000 / max(hz, 30.0)) - 1))
            self._hfresh = True
            self.hover_timer.start()

    def hover_step(self):
        """Hover is decided by where the cursor is (with a 10px margin, so the dock growing under the cursor
        can never flicker enter/leave), the decision is low-pass filtered, and the size follows the filtered value
        on a critically damped spring. Hovering in and out a lot therefore just bends one smooth curve."""
        now = time.monotonic()
        if self._hfresh:
            self._hfresh, self._hlast = False, now
            return
        dt = min(now - self._hlast, 1 / 30)
        self._hlast = now
        inside = self.isVisible() and self._pill.adjusted(-10, -10, 10, 10).contains(
            QPointF(self.mapFromGlobal(QCursor.pos())))
        self._htarget = 1.0 if inside else 0.0
        self._hgoal += (self._htarget - self._hgoal) * (1 - math.exp(-dt / 0.07))
        before = self._hover
        steps = int(dt / 0.004) + 1
        h = dt / steps
        w = 19.0
        for _ in range(steps):
            self._hvel += (-w * w * (self._hover - self._hgoal) - 2 * w * self._hvel) * h
            self._hover += self._hvel * h
        if (abs(self._hover - self._hgoal) < 0.0005 and abs(self._hvel) < 0.01
                and abs(self._hgoal - self._htarget) < 0.0005):
            self._hover, self._hgoal, self._hvel = self._htarget, self._htarget, 0.0
            if not inside:
                self.hover_timer.stop()
        if self._hover != before:
            self.update_geometry()
            self.update()

    def enterEvent(self, e):
        self.animate_hover(True)
        super().enterEvent(e)

    def leaveEvent(self, e):
        self.animate_hover(False)
        super().leaveEvent(e)

    def animate_focus(self, focused):
        """Focus no longer changes the size (only hover does); kept so the focus hook still has a target."""

    def get_focus_progress(self):
        return round(self._focus * 100)

    def set_focus_progress(self, value):
        self._focus = value / 100.0
        self.update_geometry()
        self.update()

    focusProgress = Property(int, get_focus_progress, set_focus_progress)

    def update_geometry(self):
        if self._base_rect.isNull():
            return
        room = max(0, self.parentWidget().width() - self._base_rect.width() - 16)
        amount = self.HOVER_SCALE * self._hover
        bw, bh = self._base_rect.width(), self._base_rect.height()
        grow_w = min(0.04 * bw, self.MAX_GROW, room) * amount
        grow_h = bh * self.GROW_H * amount
        self.setGeometry(self._base_rect.adjusted(-self.PAD_X, -self.PAD_Y, self.PAD_X, self.PAD_Y))
        self._pill = QRectF(self.PAD_X - grow_w / 2, self.PAD_Y - grow_h / 2, bw + grow_w, bh + grow_h)
        left, top = round(self._pill.left()), round(self._pill.top())
        width, height = round(self._pill.right()) - left, round(self._pill.bottom()) - top
        search_w = width
        if self.extra is not None:
            fw = self.extra_w
            search_w = width - fw
            self.extra.setGeometry(QRect(bw - fw, 0, fw + 2 * self.PAD_X, bh + 2 * self.PAD_Y))
            self.extra.set_area(QRectF(self._pill.right() - bw, self._pill.top(), fw, self._pill.height()))
            self.extra.raise_()
        self.edit.setGeometry(QRect(left, top, search_w, height))
        self.clear_btn.move(left + search_w - self.clear_btn.width() - 14, top + (height - self.clear_btn.height()) // 2)
        self.clear_btn.raise_()

    def hold_backdrop(self, ms):
        """Pause the (blurring) backdrop capture while something animates under or inside the dock, then refresh once."""
        self.hold_until = max(self.hold_until, time.monotonic() + ms / 1000.0)
        QTimer.singleShot(ms + 40, self.capture_backdrop)

    def refresh(self):
        if WindowState.moving:
            return
        if self.isVisible() and self._focus in (0.0, 1.0) and self._hover in (0.0, 1.0):
            self.capture_backdrop()

    def capture_backdrop(self):
        if not self.isVisible() or self.width() <= 0 or time.monotonic() < self.hold_until:
            return
        m = 48
        g = self._base_rect
        if g.isNull():
            return
        area = QRect(self.page.mapTo(self.parentWidget(), QPoint(0, 0)), self.page.size())
        region = g.adjusted(-m, -m, m, m) & area
        if region.isEmpty():
            return
        shot = self.page.grab(QRect(self.page.mapFrom(self.parentWidget(), region.topLeft()), region.size()))
        if shot.isNull():
            return
        shot.setDevicePixelRatio(1.0)
        pm = blurred(shot, radius=26)
        k = pm.width() / region.width()
        off = g.topLeft() - region.topLeft()
        self.backdrop = pm
        self.backdrop_k = k
        self.backdrop_src = QRectF(off.x() * k, off.y() * k, g.width() * k, g.height() * k)
        self.update()

    def place(self):
        host = self.parentWidget()
        w = max(min(self.WIDTH, host.width() - 40), 0)
        self._base_rect = QRect((host.width() - w) // 2, host.height() - self.H - self.GAP, w, self.H)
        self.update_geometry()
        self.update()
        self.raise_()
        QTimer.singleShot(0, self.capture_backdrop)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        r = self._pill.adjusted(0.5, 0.5, -0.5, -0.5)
        path = QPainterPath()
        path.addPath(squircle(r, 16))
        p.setClipPath(path)
        p.fillPath(path, QColor(14, 14, 14, 235))
        if not self.backdrop.isNull():
            dx = (self._pill.width() - self._base_rect.width()) / 2 * self.backdrop_k
            dy = (self._pill.height() - self._base_rect.height()) / 2 * self.backdrop_k
            p.drawPixmap(self._pill, self.backdrop, self.backdrop_src.adjusted(-dx, -dy, dx, dy))
            p.fillPath(path, QColor(14, 14, 14, 110))
        p.setClipping(False)
        if self.ph_text and self.ph_alpha > 0.01:
            p.setFont(self.edit.font())
            p.setPen(QColor(138, 138, 138, int(255 * self.ph_alpha)))
            if not self.edit.text():
                cr = self.edit.cursorRect()
                if cr.height() > 0:
                    self.ph_x = self._pill.left() + cr.x() + 7
            x = self.ph_x
            baseline = self._pill.center().y() + QFontMetricsF(self.edit.font()).capHeight() / 2
            p.drawText(QPointF(x, baseline), self.ph_text)
        p.setPen(QPen(QColor(255, 255, 255, 32), 1))
        p.drawPath(path)
        if self.extra is not None:
            x = self._pill.right() - self.extra_w + 0.5
            p.setPen(QPen(QColor(255, 255, 255, 30), 1))
            p.drawLine(QPointF(x, self._pill.top() + 16), QPointF(x, self._pill.bottom() - 16))


def blurred(pm, radius=18):
    """Blur a window screenshot (downscaled first, so it stays fast on big monitors)."""
    pm.setDevicePixelRatio(1.0)
    small = pm.scaled(max(pm.width() // 4, 1), max(pm.height() // 4, 1), Qt.IgnoreAspectRatio,
                      Qt.SmoothTransformation)
    scene = QGraphicsScene()
    item = QGraphicsPixmapItem(small)
    fx = QGraphicsBlurEffect()
    fx.setBlurRadius(radius / 2)
    fx.setBlurHints(QGraphicsBlurEffect.QualityHint)
    item.setGraphicsEffect(fx)
    scene.addItem(item)
    out = QImage(small.size(), QImage.Format_ARGB32_Premultiplied)
    out.fill(Qt.transparent)
    p = QPainter(out)
    scene.render(p, QRectF(out.rect()), QRectF(small.rect()))
    p.end()
    return QPixmap.fromImage(out)


class PopupBackdrop(QWidget):
    """Frosted-glass fill behind a dropdown list: a blurred copy of the window beneath it, tinted dark."""

    def __init__(self, container, combo):
        super().__init__(container)
        self.combo = combo
        self.blur = None
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        container.installEventFilter(self)
        self.setGeometry(container.rect())
        self.lower()

    def eventFilter(self, obj, event):
        if event.type() in (QEvent.Resize, QEvent.Show):
            self.setGeometry(obj.rect())
            self.lower()
        return False

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        hair = 1.0 / self.devicePixelRatioF()
        line = device_snap(self, QRectF(self.rect()))
        path = QPainterPath()
        path.addPath(squircle(line.adjusted(-hair / 2, -hair / 2, hair / 2, hair / 2), 12))
        edge = QPainterPath()
        edge.addPath(squircle(line, 12))
        p.setClipPath(path)
        p.fillPath(path, QColor(13, 13, 13))
        if self.blur is not None:
            win = self.combo.window()
            k = self.blur.width() / max(win.width(), 1)
            origin = win.mapFromGlobal(self.mapToGlobal(QPoint(0, 0)))
            p.drawPixmap(QRectF(self.rect()), self.blur,
                         QRectF(origin.x() * k, origin.y() * k, self.width() * k, self.height() * k))
            p.fillPath(path, QColor(13, 13, 13, 115))
        p.setClipping(False)
        p.setPen(QPen(QColor(255, 255, 255, 14), hair))
        p.drawPath(edge)


COMBO_TAIL_ROLE = Qt.UserRole + 1


def elide_keep_tail(metrics, text, tail, width):
    if not tail or not text.endswith(tail) or metrics.horizontalAdvance(text) <= width:
        return metrics.elidedText(text, Qt.ElideRight, width)
    room = width - metrics.horizontalAdvance(tail)
    if room < metrics.horizontalAdvance("..."):
        return metrics.elidedText(text, Qt.ElideRight, width)
    return metrics.elidedText(text[:-len(tail)], Qt.ElideRight, room) + tail


class ComboItemDelegate(QStyledItemDelegate):
    """Dropdown rows drawn by hand: exact row sizes and a soft light wash faded in and out per row.
    The current choice gets a flat fill that hovering never changes."""
    ROW, GAP = 36, 5
    SELECTED_FILL = 32
    HOVER_FILL = 16
    FADE_IN_MS, FADE_OUT_MS = 220, 320

    def __init__(self, combo):
        super().__init__(combo)
        self.list_view = combo.view()
        self.combo = combo
        self.strength = {}
        self.target = None
        self.cursor = QPointF()
        self.last = 0.0
        self.clock = QTimer(self)
        self.clock.setInterval(16)
        self.clock.timeout.connect(self.tick)
        self.list_view.viewport().installEventFilter(self)

    def eventFilter(self, obj, event):
        kind = event.type()
        if kind == QEvent.MouseMove:
            self.cursor = QPointF(event.position())
            index = self.list_view.indexAt(event.position().toPoint())
            self.set_target(index.row() if index.isValid() else None)
            self.list_view.viewport().update()
        elif kind == QEvent.Leave:
            self.set_target(None)
        elif kind == QEvent.MouseButtonPress:
            self.combo._popup_pressed = True
        elif kind == QEvent.MouseButtonRelease:
            if not self.combo._popup_pressed:
                return True
            index = self.list_view.indexAt(event.position().toPoint())
            if index.isValid() and index.flags() & Qt.ItemIsEnabled:
                self.combo.choose(index.row())
                return True
        elif kind == QEvent.Hide:
            self.clock.stop()
            self.strength.clear()
            self.target = None
        return False

    def set_target(self, row):
        self.target = row
        if not self.clock.isActive():
            self.last = time.monotonic()
            self.clock.start()

    def tick(self):
        now = time.monotonic()
        dt = (now - self.last) * 1000
        self.last = now
        busy = False
        for row in set(self.strength) | ({self.target} - {None}):
            s = self.strength.get(row, 0.0)
            if row == self.target:
                s = min(1.0, s + dt / self.FADE_IN_MS)
                busy |= s < 1.0
            else:
                s = max(0.0, s - dt / self.FADE_OUT_MS)
                busy |= s > 0.0
            if s > 0.0:
                self.strength[row] = s
            else:
                self.strength.pop(row, None)
        self.list_view.viewport().update()
        if not busy:
            self.clock.stop()

    def sizeHint(self, option, index):
        return QSize(option.rect.width(), self.ROW + self.GAP)

    def paint(self, p, option, index):
        p.save()
        p.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing)
        rect = QRectF(option.rect).adjusted(0, self.GAP / 2, 0, -self.GAP / 2)
        path = QPainterPath()
        path.addPath(squircle(rect, 9))
        if option.state & QStyle.State_Selected:
            p.fillPath(path, QColor(255, 255, 255, self.SELECTED_FILL))
        else:
            s = self.strength.get(index.row(), 0.0)
            if s > 0.0:
                eased = (1.0 - math.cos(math.pi * s)) / 2.0
                p.fillPath(path, QColor(255, 255, 255, int(self.HOVER_FILL * eased)))
        font = QFont(QApplication.font())
        font.setFamily(option.font.family())
        font.setWeight(option.font.weight())
        font.setPixelSize(15)
        font.setStyleStrategy(QFont.PreferAntialias | QFont.NoSubpixelAntialias)
        font.setHintingPreference(QFont.PreferNoHinting)
        p.setFont(font)
        p.setPen(QColor(TEXT))
        text_rect = rect.adjusted(14, 0, -14, 0)
        text = elide_keep_tail(QFontMetrics(font), str(index.data(Qt.DisplayRole) or ""),
                               index.data(COMBO_TAIL_ROLE), int(text_rect.width()))
        p.drawText(text_rect, Qt.AlignVCenter | Qt.AlignLeft, text)
        p.restore()


class ZoomEffect(QGraphicsEffect):
    """Draws its widget slightly scaled around the top (or bottom) centre, to ease a dropdown in and out."""

    SNAP = 0.9965

    def __init__(self, host=None):
        super().__init__()
        self.host = host
        self.zoom = 1.0
        self.from_bottom = False

    def set_zoom(self, zoom):
        self.zoom = 1.0 if zoom > self.SNAP else zoom
        self.update()

    def draw(self, painter):
        offset = QPoint()
        pm = self.sourcePixmap(Qt.DeviceCoordinates, offset, QGraphicsEffect.NoPad)
        painter.save()
        painter.setWorldTransform(QTransform())
        if self.zoom != 1.0:
            painter.setRenderHints(QPainter.SmoothPixmapTransform | QPainter.Antialiasing)
            if self.host is not None and isValid(self.host):
                dpr = painter.device().devicePixelRatioF()
                anchor = QPointF(self.host.width() * dpr / 2, self.host.height() * dpr if self.from_bottom else 0)
            else:
                anchor = QPointF(offset.x() + pm.width() / 2, offset.y() + (pm.height() if self.from_bottom else 0))
            painter.translate(anchor)
            painter.scale(self.zoom, self.zoom)
            painter.translate(-anchor)
        painter.drawPixmap(offset, pm)
        painter.restore()


class PanelPopEffect(QGraphicsEffect):
    def __init__(self, panel):
        super().__init__()
        self.panel = panel
        self.zoom = 1.0
        self.alpha = 1.0

    def opacity(self):
        return self.alpha

    def set_state(self, alpha):
        self.alpha = alpha
        self.zoom = FluentCombo.ZOOM_FROM + (1.0 - FluentCombo.ZOOM_FROM) * alpha
        self.update()

    def draw(self, painter):
        offset = QPoint()
        pm = self.sourcePixmap(Qt.DeviceCoordinates, offset, QGraphicsEffect.NoPad)
        dpr = painter.device().devicePixelRatioF()
        g = self.panel.geometry()
        painter.save()
        painter.setWorldTransform(QTransform())
        painter.setOpacity(self.alpha)
        if self.zoom != 1.0:
            painter.setRenderHints(QPainter.SmoothPixmapTransform | QPainter.Antialiasing)
            anchor = QPointF(g.center().x() * dpr, g.top() * dpr)
            painter.translate(anchor)
            painter.scale(self.zoom, self.zoom)
            painter.translate(-anchor)
        painter.drawPixmap(offset, pm)
        painter.restore()


class FadeCover(QWidget):
    """Fades a page in without touching its pixels: the window colour covers the page and fades away. (An opacity
    effect on the page would render all its text off-screen and re-render it when removed, which shows as a swap.)"""

    def __init__(self, parent, color, ms=150):
        super().__init__(parent)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.color, self.a = QColor(color), 0.0
        self.anim = QVariantAnimation(self)
        self.anim.setDuration(ms)
        self.anim.setStartValue(1.0)
        self.anim.setEndValue(0.0)
        self.anim.setEasingCurve(QEasingCurve.OutCubic)
        self.anim.valueChanged.connect(self._step)
        self.hide()

    def _step(self, v):
        self.a = float(v)
        self.update()

    def start(self):
        self.anim.stop()
        self.setGeometry(self.parentWidget().rect())
        self.a = 1.0
        self.raise_()
        self.show()
        self.anim.start()

    def stop(self):
        self.anim.stop()
        self.hide()

    def paintEvent(self, _):
        c = QColor(self.color)
        c.setAlphaF(max(0.0, min(1.0, self.a)))
        QPainter(self).fillRect(self.rect(), c)


class FadeOverlay(QWidget):
    """Holds a snapshot of what was on screen and fades it out over the live content underneath: a cross-fade
    that costs one pixmap draw per frame, however many rows the page has."""

    def __init__(self, parent, ms=170):
        super().__init__(parent)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.old = QPixmap()
        self.t = 1.0
        self.anim = QVariantAnimation(self)
        self.anim.setDuration(ms)
        self.anim.setStartValue(0.0)
        self.anim.setEndValue(1.0)
        self.anim.setEasingCurve(QEasingCurve.OutCubic)
        self.anim.valueChanged.connect(self._step)
        self.anim.finished.connect(self.hide)
        self.hide()

    def _step(self, v):
        self.t = float(v)
        self.update()

    def snapshot(self):
        self.old = self.parentWidget().grab()

    def play(self):
        self.anim.stop()
        self.setGeometry(self.parentWidget().rect())
        self.t = 0.0
        self.raise_()
        self.show()
        self.anim.start()

    def paintEvent(self, _):
        if self.old.isNull():
            return
        p = QPainter(self)
        p.setOpacity(max(0.0, 1.0 - self.t))
        p.drawPixmap(0, 0, self.old)


class WarningIcon(QWidget):
    S, GRID = 22, 24.0
    COLOR = QColor(224, 158, 56)

    def __init__(self, parent):
        super().__init__(parent)
        self.setFixedSize(self.S, self.S)
        c, half, n = self.GRID / 2, self.GRID / 2 - 0.5, 4.6
        pts = QPolygonF()
        for k in range(241):
            ang = 2 * math.pi * k / 240
            cs, sn = math.cos(ang), math.sin(ang)
            pts.append(QPointF(c + half * math.copysign(abs(cs) ** (2 / n), cs),
                               c + half * math.copysign(abs(sn) ** (2 / n), sn)))
        self.shape = pts
        self.stem = QRectF(11.0, 6.6, 2.0, 7.2)
        self.dot = QPointF(12.0, 17.0)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.scale(self.S / self.GRID, self.S / self.GRID)
        p.setPen(Qt.NoPen)
        p.setBrush(self.COLOR)
        p.drawPolygon(self.shape)
        p.setBrush(QColor(255, 255, 255, 245))
        p.drawRoundedRect(self.stem, 1.0, 1.0)
        p.drawEllipse(self.dot, 1.2, 1.2)


class ConfirmDialog(QWidget):
    PANEL_W = 400

    def __init__(self, parent):
        super().__init__(parent)
        self.on_accept = None
        self.anim = None
        self.closing = False
        self.panel = Panel(self)
        self.lay = QVBoxLayout(self.panel)
        self.lay.setContentsMargins(24, 24, 24, 24)
        self.lay.setSpacing(6)
        self.title = TintLabel("", TEXT)
        tf = QFont(self.title.font())
        tf.setPixelSize(18)
        tf.setWeight(QFont.Medium)
        self.title.setFont(tf)
        self.icon = WarningIcon(self.panel)
        head = QHBoxLayout()
        head.setSpacing(8)
        head.setContentsMargins(0, 0, 0, 0)
        head.addWidget(self.icon)
        head.addWidget(self.title, 1)
        self.names = QVBoxLayout()
        self.names.setContentsMargins(0, 12, 0, 6)
        self.names.setSpacing(6)
        self.body = FlatLabel("", 13)
        note = QVBoxLayout()
        note.setContentsMargins(0, 0, 0, 0)
        note.addWidget(self.body)
        self.lay.addLayout(head)
        self.lay.addLayout(self.names)
        self.lay.addLayout(note)
        self.lay.addSpacing(16)
        row = QHBoxLayout()
        row.setSpacing(8)
        row.addStretch()
        self.cancel_button = Button("Cancel")
        self.ok_button = Button("Continue")
        for b in (self.cancel_button, self.ok_button):
            b.setAutoDefault(True)
            b.setCursor(Qt.PointingHandCursor)
            b.setFixedHeight(b.sizeHint().height())
            row.addWidget(b)
        self.cancel_button.clicked.connect(lambda _=False: self.finish(False))
        self.ok_button.clicked.connect(lambda _=False: self.finish(True))
        self.lay.addLayout(row)
        self.hide()

    def fit_buttons(self):
        for b in (self.cancel_button, self.ok_button):
            b.setFixedWidth(max(ROW_ACTION_BUTTON_WIDTH, QFontMetrics(b.font()).horizontalAdvance(b.text()) + 44))

    def place(self):
        w = min(self.PANEL_W, self.width() - 48)
        if w <= 0:
            return
        self.lay.invalidate()
        h = self.lay.heightForWidth(w)
        if h < 0:
            h = self.lay.sizeHint().height()
        x = (self.width() - w) // 2
        y = max(TITLEBAR_H + 16, (self.height() - h) // 2 - 24)
        self.panel.setGeometry(x, y, w, h)

    def ask(self, title, names, text, accept, on_accept):
        if self.isVisible() and not self.closing:
            return
        self.title.setText(title)
        _clear_layout(self.names)
        self.names.setContentsMargins(0, 12, 0, 2 if names else 6)
        for name in names:
            self.names.addWidget(FlatLabel(name, 15, TEXT))
        self.body.setText(text)
        self.ok_button.setText(accept)
        self.fit_buttons()
        self.on_accept = on_accept
        self.closing = False
        self.panel.ensurePolished()
        for w in self.panel.findChildren(QWidget):
            w.ensurePolished()
        self.place()
        self.hide()
        self.setGraphicsEffect(None)
        self.panel.bg = blurred(self.parentWidget().grab())
        self.fade(0.0, 1.0, True)
        self.raise_()
        self.cancel_button.setFocus()
        QTimer.singleShot(0, self.place)

    def finish(self, accepted):
        if self.closing or not self.isVisible():
            return
        self.closing = True
        fx = self.graphicsEffect()
        start = fx.opacity() if fx is not None and isValid(fx) else 1.0
        callback = self.on_accept if accepted else None
        self.on_accept = None
        self.fade(start, 0.0, False)
        if callback is not None:
            QTimer.singleShot(0, callback)

    def fade(self, a, b, show):
        if self.anim is not None:
            self.anim.stop()
        fx = PanelPopEffect(self.panel)
        fx.set_state(a)
        self.setGraphicsEffect(fx)
        self.show()
        anim = QVariantAnimation(self)
        anim.setDuration(FluentCombo.FADE_IN_MS if show else FluentCombo.FADE_OUT_MS)
        anim.setStartValue(a)
        anim.setEndValue(b)
        anim.setEasingCurve(bezier_curve(0.16, 1.0, 0.3, 1.0) if show else bezier_curve(0.4, 0.0, 0.2, 1.0))
        anim.valueChanged.connect(lambda v, fx=fx: fx.set_state(float(v)) if isValid(fx) else None)
        anim.finished.connect(lambda an=anim, s=show: self.done(an, s))
        self.anim = anim
        anim.start()

    def done(self, anim, show):
        if anim is not self.anim:
            return
        self.anim = None
        self.setGraphicsEffect(None)
        if not show:
            self.hide()
            self.closing = False

    def paintEvent(self, _):
        QPainter(self).fillRect(self.rect(), QColor(0, 0, 0, 120))

    def mousePressEvent(self, e):
        if not self.panel.geometry().contains(e.position().toPoint()):
            self.finish(False)
        e.accept()

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape:
            self.finish(False)
        else:
            super().keyPressEvent(e)


def clean_note(text):
    text = re.sub(r"<[^>]+>", "", text)
    previous = None
    while previous != text:
        previous = text
        text = re.sub(r"!?\[([^\[\]]*)\]\([^)]*\)", r"\1", text)
    return re.sub(r"\*\*|__|`", "", text).strip()


def parse_notes(markdown):
    sections, current, heading = [], None, ""
    for raw in markdown.splitlines():
        line = raw.strip()
        if not line:
            continue
        if re.fullmatch(r"([-*_])\1{2,}", line.replace(" ", "")):
            break
        if re.fullmatch(r"\[?!\[[^\]]*\]\([^)]*\)\]?(\([^)]*\))?", line):
            continue
        head = re.match(r"#{1,6}\s*(.+)", line)
        if head:
            heading, current = clean_note(head.group(1)).rstrip(":"), None
            continue
        item = re.match(r"(?:[-*+]|\d+[.)])\s+(.+)", line)
        text = clean_note(item.group(1) if item else line)
        if not text:
            continue
        if current is None:
            current = [heading, []]
            sections.append(current)
        current[1].append((bool(item), text))
    return sections


class FineSlider(QSlider):
    def __init__(self):
        super().__init__(Qt.Horizontal)
        self.wheel_rest = 0

    def wheelEvent(self, e):
        if not self.isEnabled():
            e.ignore()
            return
        delta = e.angleDelta()
        self.wheel_rest += delta.y() or delta.x()
        steps = int(self.wheel_rest / 120)
        self.wheel_rest -= steps * 120
        self.setValue(self.value() + steps)
        e.accept()


class EdgeFade(QWidget):
    SIZE = 40

    def __init__(self, area, panel):
        super().__init__(area)
        self.area, self.panel = area, panel
        self.strips = {}
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        bar = area.verticalScrollBar()
        bar.valueChanged.connect(lambda *_: self.update())
        bar.rangeChanged.connect(lambda *_: self.update())
        area.installEventFilter(self)

    def eventFilter(self, obj, e):
        if e.type() == QEvent.Resize:
            self.setGeometry(self.area.rect())
        return False

    def paintEvent(self, _):
        source = self.panel._cache
        if source is None:
            return
        bar = self.area.verticalScrollBar()
        above = min(1.0, (bar.value() - bar.minimum()) / self.SIZE)
        below = min(1.0, (bar.maximum() - bar.value()) / self.SIZE)
        dpr = self.devicePixelRatioF()
        offset = self.mapTo(self.panel, QPoint(0, 0))
        p = QPainter(self)
        for strength, top, start, end in ((above, 0, self.SIZE, 0),
                                          (below, self.height() - self.SIZE, 0, self.SIZE)):
            if strength <= 0:
                continue
            key = (source.cacheKey(), offset.x(), offset.y(), self.width(), top, dpr, round(strength * 20))
            strip = self.strips.get(top == 0)
            if strip is None or strip[0] != key:
                strip = self.strips[top == 0] = (key, self.strip(source, offset, top, start, end, key[-1] / 20, dpr))
            p.drawPixmap(0, top, strip[1])

    def strip(self, source, offset, top, start, end, strength, dpr):
        strip = QPixmap(round(self.width() * dpr), round(self.SIZE * dpr))
        strip.setDevicePixelRatio(dpr)
        strip.fill(Qt.transparent)
        q = QPainter(strip)
        q.drawPixmap(QPointF(-offset.x(), -offset.y() - top), source)
        mask = QLinearGradient(0, start, 0, end)
        for step in range(9):
            t = step / 8
            mask.setColorAt(t, QColor(0, 0, 0, round(255 * strength * t * t * (3 - 2 * t))))
        q.setCompositionMode(QPainter.CompositionMode_DestinationIn)
        q.fillRect(QRectF(0, 0, self.width(), self.SIZE), mask)
        q.end()
        return strip


class NotesDialog(ConfirmDialog):
    PANEL_W = 560
    VIEW_MAX = 520

    def __init__(self, parent):
        super().__init__(parent)
        self.icon.hide()
        self.body.hide()
        self.cancel_button.hide()
        self.holder = QWidget()
        self.holder.setObjectName("notesHolder")
        self.holder.setStyleSheet("#notesHolder { background: transparent; }")
        self.content = QVBoxLayout(self.holder)
        self.content.setContentsMargins(0, 0, 14, 0)
        self.content.setSpacing(8)
        self.scroll = QScrollArea()
        self.scroll.setWidget(self.holder)
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll.viewport().setAutoFillBackground(False)
        self.scroll.setStyleSheet("QScrollArea { background: transparent; }")
        self.scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        SmoothScroller(self.scroll)
        self.edge_fade = EdgeFade(self.scroll, self.panel)
        self.notes_bar = IOSScrollBar(self.scroll, top=4, bottom=4, pill=(4, 6), strip=12)
        self.lay.insertWidget(2, self.scroll)

    def finish(self, accepted):
        super().finish(True)

    def build(self, sections):
        _clear_layout(self.content)
        for index, (heading, items) in enumerate(sections):
            if index:
                self.content.addSpacing(12)
            if heading:
                self.content.addWidget(FlatLabel(heading, 15, TEXT))
            for bullet, text in items:
                row = QHBoxLayout()
                row.setContentsMargins(0, 0, 0, 0)
                row.setSpacing(10)
                if bullet:
                    dot = QLabel()
                    dot.setFixedSize(4, 4)
                    dot.setStyleSheet("background: #6c6c72; border-radius: 2px;")
                    column = QVBoxLayout()
                    column.setContentsMargins(2, 0, 0, 0)
                    column.addSpacing(8)
                    column.addWidget(dot)
                    column.addStretch(1)
                    row.addLayout(column)
                row.addWidget(FlatLabel(text, 14, "#c4c4c9"), 1)
                self.content.addLayout(row)

    def show_notes(self, title, markdown, on_close):
        self.build(parse_notes(markdown))
        width = min(self.PANEL_W, self.parentWidget().width() - 48) - 48
        room = max(120, self.parentWidget().height() - 220)
        height = self.content.heightForWidth(width)
        if height < 0:
            height = self.content.sizeHint().height()
        self.scroll.setFixedHeight(min(self.VIEW_MAX, room, height + 2))
        self.scroll.verticalScrollBar().setValue(0)
        self.ask(title, [], "", "Got it", on_close)
        self.ok_button.setFocus()


class SegmentedFilter(QWidget):
    """Filter switch in the same material as the dropdown: flat dark fill, 1px edge, a soft thumb that glides."""
    activated = Signal(int)
    PAD, RADIUS = 4, 11

    def __init__(self, options, height=40, text_pad=36, min_seg=ROW_ACTION_BUTTON_WIDTH, radius=None, flat=False):
        super().__init__()
        self.flat = flat
        self.area = None
        if flat:
            self.PAD = 6
        if radius is not None:
            self.RADIUS = radius
        self.options = options
        self.index = 0
        self._pos = 0.0
        self._hov = [0.0] * len(options)
        f = QFont(QApplication.font())
        f.setFamily(self.font().family())
        f.setPixelSize(15)
        f.setStyleStrategy(QFont.PreferAntialias | QFont.NoSubpixelAntialias)
        f.setHintingPreference(QFont.PreferNoHinting)
        self.setFont(f)
        fm = QFontMetrics(f)
        self.seg_w = max(max(fm.horizontalAdvance(t) for t, _ in options) + text_pad, min_seg)
        self.setFixedSize(self.seg_w * len(options) + self.PAD * 2, height)
        self.setCursor(Qt.PointingHandCursor)
        self.setMouseTracking(True)
        self.anim = QVariantAnimation(self)
        self.anim.setDuration(380)
        self.anim.setEasingCurve(bezier_curve(0.32, 0.72, 0.0, 1.0))
        self.anim.valueChanged.connect(self._set_pos)
        self.hover_anims = []
        for i in range(len(options)):
            a = QVariantAnimation(self)
            a.setDuration(260)
            a.setEasingCurve(bezier_curve(0.4, 0.0, 0.2, 1.0))
            a.valueChanged.connect(lambda v, i=i: self._set_hov(i, v))
            self.hover_anims.append(a)

    def _set_pos(self, v):
        self._pos = float(v)
        self.update()

    def _set_hov(self, i, v):
        self._hov[i] = float(v)
        self.update()

    def _hover_to(self, i, target):
        hover_go(self.hover_anims[i], self._hov[i], target)

    def currentData(self):
        return self.options[self.index][1]

    def setCurrentIndex(self, i):
        self.index = i
        self._pos = float(i)
        self.update()

    def set_area(self, rect):
        self.area = rect
        self.update()

    def _segment_at(self, x):
        ox = self.area.left() if self.area is not None else 0.0
        return max(0, min(len(self.options) - 1, int((x - ox - self.PAD) // self.seg_w)))

    def mouseMoveEvent(self, e):
        over = self._segment_at(e.position().x())
        for i in range(len(self.options)):
            want = 1.0 if i == over else 0.0
            if abs(self.hover_anims[i].endValue() or 0.0) != want:
                self._hover_to(i, want)

    def leaveEvent(self, _):
        for i in range(len(self.options)):
            self._hover_to(i, 0.0)

    def mousePressEvent(self, e):
        if e.button() != Qt.LeftButton:
            return
        i = self._segment_at(e.position().x())
        if i == self.index:
            return
        self.index = i
        self.anim.stop()
        self.activated.emit(i)
        self.anim.setStartValue(self._pos)
        self.anim.setEndValue(float(i))
        self.anim.start()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing)
        r = self.area if self.area is not None else QRectF(self.rect())
        if not self.flat:
            hair = 1.0 / self.devicePixelRatioF()
            line = device_snap(self, r)
            track = QPainterPath()
            track.addPath(squircle(line.adjusted(-hair / 2, -hair / 2, hair / 2, hair / 2), self.RADIUS))
            p.fillPath(track, QColor("#141414"))
            edge = QPainterPath()
            edge.addPath(squircle(line, self.RADIUS))
            p.setPen(QPen(QColor("#1A1A1A"), hair))
            p.drawPath(edge)
        inset = self.PAD
        thumb = QRectF(r.left() + inset + self._pos * self.seg_w, r.top() + inset, self.seg_w, r.height() - inset * 2)
        rad = self.RADIUS - inset + 2
        thumb_path = QPainterPath()
        thumb_path.addPath(squircle(thumb, rad))
        p.fillPath(thumb_path, QColor(255, 255, 255, 14))
        p.setPen(QPen(QColor(255, 255, 255, 14), 1))
        thumb_edge = QPainterPath()
        thumb_edge.addPath(squircle(thumb.adjusted(0.5, 0.5, -0.5, -0.5), rad))
        p.drawPath(thumb_edge)
        for i, (text, _) in enumerate(self.options):
            seg = QRectF(r.left() + inset + i * self.seg_w, r.top(), self.seg_w, r.height())
            near = 1.0 - min(1.0, abs(self._pos - i))
            base = 122 + 70 * self._hov[i]
            v = int(base + (255 - base) * near)
            p.setPen(QColor(v, v, v))
            p.drawText(seg, Qt.AlignCenter, text)


class ComboSwitcher(QObject):
    """Qt swallows a click made outside an open dropdown just to close it. This turns a click on another dropdown
    into "close the open one, then open this one". The new dropdown opens only after the mouse button has been
    released and the old one has closed, so a half-finished click can never close it again."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.hovered = None
        self.cursor_set = False

    def track_hover(self, pos):
        active = FluentCombo.open_combo is not None or FluentCombo.pending is not None
        target = None
        if active:
            target = QApplication.widgetAt(pos)
            while target is not None and not isinstance(target, FluentCombo):
                target = target.parentWidget()
            if target is not None and not target.isEnabled():
                target = None
        if target is self.hovered:
            if target is not None:
                target.glide(target.a_cursor, QPointF(target.mapFromGlobal(pos)), 130, QEasingCurve.OutCubic)
            return
        old, self.hovered = self.hovered, target
        if old is not None and isValid(old) and not (not active and old.rect().contains(old.mapFromGlobal(pos))):
            hover_go(old.a_hover, old._hover, 0.0)
        if target is not None:
            target.a_cursor.stop()
            target.set_cursor_position(QPointF(target.mapFromGlobal(pos)))
            hover_go(target.a_hover, target._hover, 1.0)
            if not self.cursor_set:
                QApplication.setOverrideCursor(Qt.PointingHandCursor)
                self.cursor_set = True
        elif self.cursor_set:
            QApplication.restoreOverrideCursor()
            self.cursor_set = False

    def eventFilter(self, obj, e):
        kind = e.type()
        if kind == QEvent.MouseMove:
            self.track_hover(e.globalPosition().toPoint())
        if kind == QEvent.MouseButtonRelease and FluentCombo.pending is not None:
            FluentCombo.released = True
            QTimer.singleShot(0, FluentCombo.advance)
            return True
        if kind != QEvent.MouseButtonPress:
            return False
        FluentCombo.pending = None
        current = FluentCombo.open_combo
        if current is None or not isValid(current) or not current.view().window().isVisible():
            FluentCombo.open_combo = None
            return False
        target = QApplication.widgetAt(e.globalPosition().toPoint())
        while target is not None and not isinstance(target, FluentCombo):
            target = target.parentWidget()
        if target is None or target is current or not target.isEnabled():
            return False
        FluentCombo.pending, FluentCombo.released = target, False
        current.dismiss(90)
        return True


class FluentCombo(QComboBox):
    WIDTH = 2 * ACTION_W + ACTION_GAP
    FADE_IN_MS, FADE_OUT_MS = 420, 260
    ZOOM_FROM = 0.965
    COMMIT_MS = 400
    open_combo = None
    pending = None
    released = False
    _switcher = None

    @staticmethod
    def advance():
        """Open the clicked dropdown once the mouse is released and the old one has finished closing."""
        if FluentCombo.pending is not None and FluentCombo.released and FluentCombo.open_combo is None:
            nxt, FluentCombo.pending = FluentCombo.pending, None
            if isValid(nxt):
                nxt.showPopup()

    def __init__(self):
        super().__init__()
        if FluentCombo._switcher is None:
            FluentCombo._switcher = ComboSwitcher(QApplication.instance())
            QApplication.instance().installEventFilter(FluentCombo._switcher)
        self.setCursor(Qt.PointingHandCursor)
        self.view().setCursor(Qt.PointingHandCursor)
        self.view().viewport().setCursor(Qt.PointingHandCursor)
        self.setFixedWidth(self.WIDTH)
        self._popup_pressed = False
        self._hover = 0.0
        self._cursor_pos = QPointF()
        self._closing = False
        self._pending = None
        self._commit_timer = QTimer(self)
        self._commit_timer.setSingleShot(True)
        self._commit_timer.timeout.connect(self._commit)
        self._progress = 1.0
        self._fx = []
        self.zoom_from_bottom = False
        self.a_hover = QPropertyAnimation(self, b"hoverMix", self)
        self.a_cursor = QPropertyAnimation(self, b"cursorPosition", self)
        self._caret = 0.0
        self.a_caret = QVariantAnimation(self)
        self.a_caret.setEasingCurve(bezier_curve(0.4, 0.0, 0.2, 1.0))
        self.a_caret.valueChanged.connect(self._set_caret)
        self._text_alpha = 1.0
        self._seen = None
        self.a_text = QVariantAnimation(self)
        self.a_text.setEasingCurve(QEasingCurve.Linear)
        self.a_text.valueChanged.connect(self._set_text_alpha)
        self.activated.connect(lambda _i: self.fade_in_text())
        self.setMouseTracking(True)
        self.installEventFilter(self)

        QApplication.setEffectEnabled(Qt.UI_AnimateCombo, False)
        self.setItemDelegate(ComboItemDelegate(self))
        popup = self.view().window()
        popup.setWindowFlags(Qt.Popup | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint)
        popup.setAttribute(Qt.WA_TranslucentBackground)
        popup.setStyleSheet("QComboBoxPrivateContainer { background: transparent; border: none; }")
        self.view().viewport().setAutoFillBackground(False)
        self._backdrop = PopupBackdrop(popup, self)
        self._fade = QPropertyAnimation(self, b"popupProgress", self)
        self._fade.finished.connect(self._fade_finished)

    def get_hover_mix(self):
        return self._hover

    def set_hover_mix(self, v):
        self._hover = v
        self.update()

    hoverMix = Property(float, get_hover_mix, set_hover_mix)

    def get_cursor_position(self):
        return self._cursor_pos

    def set_cursor_position(self, pos):
        self._cursor_pos = pos
        self.update()

    cursorPosition = Property(QPointF, get_cursor_position, set_cursor_position)

    def _set_text_alpha(self, v):
        self._text_alpha = float(v)
        self.update()

    def fade_in_text(self):
        now = (self.currentText(), self.itemData(self.currentIndex(), COMBO_TAIL_ROLE))
        if self._seen is None or self._seen == now:
            return
        self.a_text.stop()
        self.a_text.setStartValue(0.0)
        self.a_text.setEndValue(1.0)
        self.a_text.setDuration(380)
        self.a_text.start()

    def _set_caret(self, v):
        self._caret = float(v)
        self.update()

    def animate_caret(self, open_):
        self.a_caret.stop()
        self.a_caret.setStartValue(self._caret)
        self.a_caret.setEndValue(1.0 if open_ else 0.0)
        self.a_caret.setDuration(300 if open_ else 260)
        self.a_caret.start()

    def glide(self, anim, end, ms, curve):
        anim.stop()
        anim.setDuration(ms)
        anim.setEasingCurve(curve)
        anim.setStartValue(anim.targetObject().property(bytes(anim.propertyName()).decode()))
        anim.setEndValue(end)
        anim.start()

    def eventFilter(self, obj, event):
        if obj is self:
            kind = event.type()
            if kind == QEvent.Enter:
                self.a_cursor.stop()
                self.set_cursor_position(QPointF(event.position()))
                hover_go(self.a_hover, self._hover, 1.0)
            elif kind == QEvent.Leave:
                hover_go(self.a_hover, self._hover, 0.0)
            elif kind == QEvent.MouseMove:
                self.glide(self.a_cursor, QPointF(event.position()), 130, QEasingCurve.OutCubic)
        return super().eventFilter(obj, event)

    def wheelEvent(self, e):
        e.ignore()

    def sync_hover(self):
        if not isValid(self):
            return
        at = QCursor.pos()
        over = QApplication.widgetAt(at)
        while over is not None and over is not self:
            over = over.parentWidget()
        if over is self:
            self.a_cursor.stop()
            self.set_cursor_position(QPointF(self.mapFromGlobal(at)))
            hover_go(self.a_hover, self._hover, 1.0)
        else:
            hover_go(self.a_hover, self._hover, 0.0)

    def choose(self, row):
        changed = row != self.currentIndex()
        self.hidePopup()
        self.blockSignals(True)
        self.setCurrentIndex(row)
        self.blockSignals(False)
        self.fade_in_text()
        changed = changed or (self._pending is not None and self._pending[1])
        self._pending = (row, changed)
        self._commit_timer.start(self.COMMIT_MS)

    def _commit(self):
        if self._pending is None:
            return
        row, changed = self._pending
        self._pending = None
        if changed:
            self.currentIndexChanged.emit(row)
            self.currentTextChanged.emit(self.itemText(row))
        self.activated.emit(row)
        self.textActivated.emit(self.itemText(row))

    def showPopup(self):
        popup = self.view().window()
        self._popup_pressed = False
        FluentCombo.open_combo = self
        self._closing = False
        self._backdrop.blur = blurred(self.window().grab(), radius=16)
        self._fade.stop()
        self.set_zoom_effects(True)
        self.set_progress(0.0)
        super().showPopup()
        g = popup.geometry()
        popup.setGeometry(g.x() - 8, g.y(), g.width() + 16, g.height())
        self.zoom_from_bottom = popup.y() < self.mapToGlobal(QPoint(0, 0)).y()
        popup.move(popup.x(), popup.y() + (-5 if self.zoom_from_bottom else 5))
        self.animate_caret(True)
        for fx in self._fx:
            fx.from_bottom = self.zoom_from_bottom
        self.set_progress(0.0)
        self.fade_popup(1.0, self.FADE_IN_MS)

    def hidePopup(self):
        self.dismiss(self.FADE_OUT_MS)

    def dismiss(self, ms):
        popup = self.view().window()
        if not popup.isVisible():
            self.close_now()
            return
        self._closing = True
        self.animate_caret(False)
        if not self._fx:
            self.set_zoom_effects(True)
            for fx in self._fx:
                fx.from_bottom = self.zoom_from_bottom
        self.fade_popup(0.0, ms)

    def close_now(self):
        self._closing = False
        self._fade.stop()
        super().hidePopup()
        self.set_zoom_effects(False)
        self.animate_caret(False)
        if FluentCombo.open_combo is self:
            FluentCombo.open_combo = None
        QTimer.singleShot(0, self.sync_hover)
        QTimer.singleShot(0, FluentCombo.advance)

    def fade_popup(self, target, ms):
        self._fade.stop()
        self._fade.setDuration(ms)
        self._fade.setEasingCurve(bezier_curve(0.16, 1.0, 0.3, 1.0) if target > self._progress
                                  else bezier_curve(0.4, 0.0, 0.2, 1.0))
        self._fade.setStartValue(self._progress)
        self._fade.setEndValue(target)
        self._fade.start()

    def _fade_finished(self):
        if self._closing:
            self.close_now()

    def set_zoom_effects(self, on):
        for widget in (self.view(), self._backdrop):
            widget.setGraphicsEffect(None)
        self._fx = []
        if on:
            host = self.view().window()
            for widget in (self._backdrop, self.view()):
                fx = ZoomEffect(host)
                widget.setGraphicsEffect(fx)
                self._fx.append(fx)

    def get_progress(self):
        return self._progress

    def set_progress(self, v):
        """0 = hidden and slightly shrunk, 1 = fully shown; drives the fade and the zoom together."""
        self._progress = v
        self.view().window().setWindowOpacity(v)
        zoom = self.ZOOM_FROM + (1.0 - self.ZOOM_FROM) * v
        for fx in self._fx:
            if isValid(fx):
                fx.set_zoom(zoom)

    popupProgress = Property(float, get_progress, set_progress)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing)
        r = QRectF(self.rect())
        hair = 1.0 / self.devicePixelRatioF()
        line = device_snap(self, r)
        path = QPainterPath()
        path.addPath(squircle(line.adjusted(-hair / 2, -hair / 2, hair / 2, hair / 2), 11))
        p.fillPath(path, QColor("#141414"))
        inner = QPainterPath()
        inner.addPath(squircle(r.adjusted(1, 1, -1, -1), 10))
        wash = QColor("#232323")
        wash.setAlphaF(max(0.0, min(1.0, self._hover * (1.0 - self._caret))))
        p.fillPath(inner, wash)
        edge = QPainterPath()
        edge.addPath(squircle(line, 11))
        p.setPen(QPen(QColor("#1A1A1A"), hair))
        p.drawPath(edge)
        p.end()
        h = self._hover
        p = QPainter(self)
        p.setRenderHint(QPainter.TextAntialiasing)
        tf = QFont(QApplication.font())
        tf.setFamily(self.font().family())
        tf.setWeight(self.font().weight())
        tf.setPixelSize(15)
        tf.setStyleStrategy(QFont.PreferAntialias | QFont.NoSubpixelAntialias)
        tf.setHintingPreference(QFont.PreferNoHinting)
        p.setFont(tf)
        p.setPen(QColor(TEXT))
        room = max(0, self.width() - 18 - 34)
        text_rect = QRectF(18, 0, room, self.height())
        metrics = QFontMetrics(tf)
        now = (self.currentText(), self.itemData(self.currentIndex(), COMBO_TAIL_ROLE))
        x = self._text_alpha
        if x >= 1.0 or self._seen is None:
            self._seen = now
            layers = ((now, 1.0),)
        else:
            layers = ((self._seen, 1.0 - min(1.0, x / 0.4)), (now, max(0.0, (x - 0.4) / 0.6)))
        for (text, tail), alpha in layers:
            if alpha > 0.01:
                p.setOpacity(alpha)
                p.drawText(text_rect, Qt.AlignVCenter | Qt.AlignLeft, elide_keep_tail(metrics, text, tail, room))
        p.setOpacity(1.0)
        arrow_alpha = int(122 + (200 - 122) * h)
        pen = QPen(QColor(arrow_alpha, arrow_alpha, arrow_alpha), 1.6)
        pen.setCapStyle(Qt.RoundCap)
        pen.setJoinStyle(Qt.RoundJoin)
        p.setRenderHint(QPainter.Antialiasing, True)
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        p.translate(QPointF(self.width() - 14 - 6, self.height() / 2.0))
        p.rotate(180.0 * self._caret)
        chevron = QPainterPath()
        chevron.moveTo(-4.0, -2.0)
        chevron.lineTo(0.0, 2.0)
        chevron.lineTo(4.0, -2.0)
        p.drawPath(chevron)


class NCCALCSIZE_PARAMS(ctypes.Structure):
    _fields_ = [("rgrc", wintypes.RECT * 3), ("lppos", ctypes.c_void_p)]


def native_frame(hwnd):
    """Give the frameless window back the real Windows frame behaviour: open/close/minimize animations,
    shadow, rounded corners and outline. The visible caption is removed again via WM_NCCALCSIZE."""
    user, dwm = ctypes.windll.user32, ctypes.windll.dwmapi
    user.GetWindowLongPtrW.restype = ctypes.c_ssize_t
    user.GetWindowLongPtrW.argtypes = [ctypes.c_void_p, ctypes.c_int]
    user.SetWindowLongPtrW.restype = ctypes.c_ssize_t
    user.SetWindowLongPtrW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_ssize_t]
    style = user.GetWindowLongPtrW(hwnd, -16)
    style |= 0x00C00000 | 0x00040000 | 0x00020000 | 0x00010000
    user.SetWindowLongPtrW(hwnd, -16, style)
    user.SetWindowPos(ctypes.c_void_p(hwnd), None, 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0004 | 0x0010 | 0x0020)
    margins = (ctypes.c_int * 4)(-1, -1, -1, -1)
    dwm.DwmExtendFrameIntoClientArea(ctypes.c_void_p(hwnd), ctypes.byref(margins))
    for attr, value in ((33, 2), (34, 0x1A1A1A), (35, 0x000000), (38, 1)):
        dwm.DwmSetWindowAttribute(ctypes.c_void_p(hwnd), attr, ctypes.byref(ctypes.c_int(value)), 4)


class CaptionButton(QAbstractButton):
    """Minimize / maximize / close button of the custom title bar, drawn by hand."""

    def __init__(self, kind, parent):
        super().__init__(parent)
        self.kind = kind
        self.hv = 0.0
        self.style_name = "windows"
        self.setFixedSize(46, TITLEBAR_H)
        self.setFocusPolicy(Qt.NoFocus)
        self.fade = QVariantAnimation(self)
        self.fade.setDuration(160)
        self.fade.setEasingCurve(QEasingCurve.OutCubic)
        self.fade.valueChanged.connect(self._set_hover)

    def set_style(self, name):
        self.style_name = name
        self.setFixedSize(34 if name == "mac" else 46, TITLEBAR_H)
        self.update()

    def _set_hover(self, v):
        self.hv = float(v)
        self.update()

    def _go(self, end):
        hover_go(self.fade, self.hv, end)

    def _group(self):
        return [self] + (list(getattr(self, "peers", [])) if self.style_name == "mac" else [])

    def enterEvent(self, e):
        for b in self._group():
            b._go(1.0)
        super().enterEvent(e)

    def leaveEvent(self, e):
        for b in self._group():
            b._go(0.0)
        super().leaveEvent(e)

    def paint_mac(self):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        base, ink = {"min": ((254, 188, 46), (110, 66, 0)), "max": ((40, 200, 64), (0, 80, 8)),
                     "restore": ((40, 200, 64), (0, 80, 8)), "close": ((255, 95, 87), (95, 0, 0))}[self.kind]
        if self.isDown():
            base = tuple(int(c * 0.78) for c in base)
        c = QPointF(self.width() / 2.0, self.height() / 2.0)
        r = 8.0
        p.setPen(QPen(QColor(0, 0, 0, 55), 0.8))
        p.setBrush(QColor(*base))
        p.drawEllipse(c, r - 0.4, r - 0.4)
        if self.hv > 0.01:
            pen = QPen(QColor(ink[0], ink[1], ink[2], int(255 * self.hv)), 1.7)
            pen.setCapStyle(Qt.RoundCap)
            p.setPen(pen)
            p.setBrush(Qt.NoBrush)
            if self.kind == "close":
                d = 3.1
                p.drawLine(QPointF(c.x() - d, c.y() - d), QPointF(c.x() + d, c.y() + d))
                p.drawLine(QPointF(c.x() + d, c.y() - d), QPointF(c.x() - d, c.y() + d))
            elif self.kind == "min":
                p.drawLine(QPointF(c.x() - 3.7, c.y()), QPointF(c.x() + 3.7, c.y()))
            else:
                p.drawLine(QPointF(c.x() - 3.7, c.y()), QPointF(c.x() + 3.7, c.y()))
                p.drawLine(QPointF(c.x(), c.y() - 3.7), QPointF(c.x(), c.y() + 3.7))

    def paintEvent(self, _):
        if self.style_name == "mac":
            return self.paint_mac()
        p = QPainter(self)
        close = self.kind == "close"
        down = self.isDown()
        if close:
            fill = QColor(196, 43, 28, int(255 * (0.9 if down else 1.0) * self.hv))
        else:
            fill = QColor(255, 255, 255, int(255 * (0.042 if down else 0.061) * self.hv))
        p.fillRect(self.rect(), fill)
        col = QColor(255, 255, 255) if close and self.hv > 0.5 else QColor(225, 225, 225)
        dpr = self.devicePixelRatioF()
        o = self.mapTo(self.window(), QPoint(0, 0))
        ox, oy = o.x() * dpr, o.y() * dpr
        n = max(8, round(10 * dpr))
        wp = max(1, int(dpr + 0.25))
        h = wp / 2
        rad = 1.5 * dpr
        L = round(ox + (self.width() * dpr - n) / 2) - ox
        T = round(oy + (self.height() * dpr - n) / 2) - oy
        p.setRenderHint(QPainter.Antialiasing)
        p.scale(1 / dpr, 1 / dpr)
        pen = QPen(col, wp)
        pen.setCapStyle(Qt.FlatCap)
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        if self.kind == "min":
            p.fillRect(QRectF(L, T + (n - wp) // 2, n, wp), col)
        elif self.kind == "max":
            p.drawRoundedRect(QRectF(L + h, T + h, n - wp, n - wp), rad, rad)
        elif self.kind == "restore":
            s = max(2, round(2 * dpr))
            p.drawRoundedRect(QRectF(L + h, T + s + h, n - s - wp, n - s - wp), rad, rad)
            back = QPainterPath(QPointF(L + s + h, T + h))
            back.lineTo(L + n - h - rad, T + h)
            back.quadTo(L + n - h, T + h, L + n - h, T + h + rad)
            back.lineTo(L + n - h, T + n - s - h)
            p.drawPath(back)
        else:
            cross = QPen(col, wp * 1.15)
            cross.setCapStyle(Qt.FlatCap)
            p.setPen(cross)
            p.drawLine(QPointF(L + 0.3, T + 0.3), QPointF(L + n - 0.3, T + n - 0.3))
            p.drawLine(QPointF(L + n - 0.3, T + 0.3), QPointF(L + 0.3, T + n - 0.3))


class TitleBar(QWidget):
    """Custom title bar. Transparent at rest; once the page under it is scrolled it shows a blurred,
    darkened copy of the content passing beneath it (like a website navbar)."""
    BLUR_SCALE, BLUR_RADIUS = 4.0, 5.0

    def __init__(self, win):
        super().__init__(win)
        self.win = win
        self.blur = None
        self.cache = None
        self.amount = 0.0
        self.snap_next = False
        self.setFixedHeight(TITLEBAR_H)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        self.title = QLabel("Kernel")
        self.title.setObjectName("h1")
        self.title.setStyleSheet("font-size: 17px; background: transparent;")
        lay.addSpacing(14)
        lay.addWidget(self.title)
        lay.addStretch()
        self.soft = None
        self.b_min = CaptionButton("min", self)
        self.b_max = CaptionButton("max", self)
        self.b_close = CaptionButton("close", self)
        for b in (self.b_min, self.b_max, self.b_close):
            lay.addWidget(b)
        for b in (self.b_min, self.b_max, self.b_close):
            b.peers = [o for o in (self.b_min, self.b_max, self.b_close) if o is not b]
        self.cap_pad = QWidget(self)
        self.cap_pad.setFixedSize(0, TITLEBAR_H)
        lay.addWidget(self.cap_pad)
        self.set_caption_style(getattr(win.cfg, "caption_style", "windows"))
        self.b_min.clicked.connect(win.showMinimized)
        self.b_max.clicked.connect(self.toggle_max)
        self.b_close.clicked.connect(win.close)
        self.target = 0.0
        self.fade = QVariantAnimation(self)
        self.fade.setEasingCurve(QEasingCurve.OutCubic)
        self.fade.valueChanged.connect(self._fade_step)
        self.fade.finished.connect(self._fade_done)
        self.dirty = QTimer(self)
        self.dirty.setSingleShot(True)
        self.dirty.setInterval(24)
        self.dirty.timeout.connect(self.refresh)

    def schedule(self, instant=False, quiet=False):
        self.cache = None
        if instant:
            self.snap_next = True
            self.refresh()
            return
        if quiet:
            self.dirty.start(110)
        elif not self.dirty.isActive():
            self.dirty.start(24)

    def set_caption_style(self, name):
        for b in (self.b_min, self.b_max, self.b_close):
            b.set_style(name)
        self.cap_pad.setFixedWidth(3 if name == "mac" else 0)
        lay = self.layout()
        order = (self.b_max, self.b_min, self.b_close) if name == "mac" else (self.b_min, self.b_max, self.b_close)
        for b in order:
            lay.removeWidget(b)
        idx = lay.indexOf(self.cap_pad)
        for i, b in enumerate(order):
            lay.insertWidget(idx + i, b)
        self.update()

    def toggle_max(self):
        self.win.showNormal() if self.win.isMaximized() else self.win.showMaximized()

    def sync(self):
        self.b_max.kind = "restore" if self.win.isMaximized() else "max"
        self.b_max.update()

    def repaint_all(self):
        self.update()
        if self.soft is not None:
            self.soft.update()

    def _fade_step(self, v):
        self.amount = float(v)
        self.repaint_all()

    def _fade_done(self):
        if self.amount <= 0.0:
            self.blur = None

    def _fade_to(self, end):
        if end == self.target:
            return
        self.target = end
        self.fade.stop()
        self.fade.setStartValue(self.amount)
        self.fade.setEndValue(end)
        self.fade.setDuration(80)
        self.fade.start()

    @staticmethod
    def _blur_levels(img, scale, radius):
        """[img, blurred img]. The blur is a true gaussian run on a copy shrunk by `scale` (cheap), padded with
        replicated edges so the borders stay opaque, then scaled back up in two smooth steps (no blocky pixels)."""
        w, h = img.width(), img.height()
        sw, sh = max(int(w / scale), 1), max(int(h / scale), 1)
        small = img.scaled(sw, sh, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
        pad = int(radius * 2.5) + 2
        big = QImage(sw + 2 * pad, sh + 2 * pad, QImage.Format_ARGB32_Premultiplied)
        p = QPainter(big)
        p.drawImage(QRect(0, 0, big.width(), big.height()), small, QRect(0, 0, sw, sh))
        p.drawImage(pad, pad, small)
        p.drawImage(QRect(pad, 0, sw, pad), small, QRect(0, 0, sw, 1))
        p.drawImage(QRect(pad, pad + sh, sw, pad), small, QRect(0, sh - 1, sw, 1))
        p.drawImage(QRect(0, 0, pad, big.height()), big, QRect(pad, 0, 1, big.height()))
        p.drawImage(QRect(pad + sw, 0, pad, big.height()), big, QRect(pad + sw - 1, 0, 1, big.height()))
        p.end()
        scene = QGraphicsScene()
        item = QGraphicsPixmapItem(QPixmap.fromImage(big))
        fx = QGraphicsBlurEffect()
        fx.setBlurRadius(radius)
        fx.setBlurHints(QGraphicsBlurEffect.QualityHint)
        item.setGraphicsEffect(fx)
        scene.addItem(item)
        out = QImage(big.size(), QImage.Format_ARGB32_Premultiplied)
        out.fill(Qt.transparent)
        q = QPainter(out)
        scene.render(q, QRectF(out.rect()), QRectF(big.rect()))
        q.end()
        soft = out.copy(pad, pad, sw, sh)
        mid = soft.scaled(max(int(w / math.sqrt(scale)), 1), max(int(h / math.sqrt(scale)), 1),
                          Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
        return [img, mid.scaled(w, h, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)]

    def build_cache(self, page, value):
        """Blur a window of the page content around the scroll position once; scrolling inside that window
        then only blends rows (no re-grab, no re-blur), so the bar stays in step with the page."""
        content = page.widget()
        dpr = self.win.devicePixelRatioF()
        zone = TITLEBAR_H + TITLEBAR_SOFT
        top = max(0, value - CACHE_MARGIN)
        height = min(content.height() - top, zone + 2 * CACHE_MARGIN + (value - top))
        if height <= 0 or content.width() <= 0:
            return None
        w, h = int(round(content.width() * dpr)), int(round(height * dpr))
        img = QImage(w, h, QImage.Format_ARGB32_Premultiplied)
        img.fill(QColor(BG))
        img.setDevicePixelRatio(dpr)
        p = QPainter(img)
        content.render(p, QPoint(0, 0), QRegion(0, top, content.width(), height))
        p.end()
        img.setDevicePixelRatio(1.0)
        levels = self._blur_levels(img, self.BLUR_SCALE * dpr, self.BLUR_RADIUS)
        return {"page": page, "top": top, "height": height, "dpr": dpr, "levels": levels,
                "x": page.viewport().mapTo(self.win, QPoint(0, 0)).x(), "w": content.width(),
                "rows": self.row_weights(dpr)}

    @staticmethod
    def row_weights(dpr):
        """Per row of the bar and its fade zone: (how much of the row is the blurred copy, dark tint)."""
        zone = int(round((TITLEBAR_H + TITLEBAR_SOFT) * dpr))
        hold_end = TITLEBAR_H + SOFT_HOLD
        rows = []
        for py in range(zone):
            t = min(1.0, max(0.0, (py / dpr - hold_end) / (TITLEBAR_SOFT - SOFT_HOLD)))
            s = 1.0 - t * t * (3.0 - 2.0 * t)
            rows.append((s ** 0.5, int(TINT * s)))
        return rows

    def compose_blur(self, c, value):
        """Each row is an opaque mix of the sharp and the blurred content (all blur under the bar, easing back
        to sharp), so it replaces what is underneath instead of glowing on top of it."""
        dpr, (sharp, soft) = c["dpr"], c["levels"]
        w = sharp.width()
        off = int(round((value - c["top"]) * dpr))
        out = QImage(w, len(c["rows"]), QImage.Format_ARGB32_Premultiplied)
        out.fill(Qt.transparent)
        p = QPainter(out)
        rows, last = c["rows"], sharp.height()
        for py in range(0, len(rows), BAND):
            mix, tint = rows[py]
            bh = min(BAND, len(rows) - py, last - (off + py))
            if bh <= 0:
                continue
            sy = off + py
            p.setCompositionMode(QPainter.CompositionMode_Plus)
            p.setOpacity(1.0 - mix)
            p.drawImage(0, py, sharp, 0, sy, w, bh)
            p.setOpacity(mix)
            p.drawImage(0, py, soft, 0, sy, w, bh)
            p.setCompositionMode(QPainter.CompositionMode_SourceOver)
            p.setOpacity(1.0)
            p.fillRect(QRect(0, py, w, bh), QColor(11, 11, 11, tint))
        p.end()
        return out, dpr

    def viewport_x(self, page):
        return page.viewport().mapTo(self.win, QPoint(0, 0)).x()

    def blur_matches(self):
        """True if the blurred strip was made for the page's current width and position. A strip made for an
        older layout would show the old rows (ghost buttons) shifted sideways, so it must never be drawn."""
        page = self.win.current_scroll_area()
        if page is None or not self.blur:
            return False
        _, x, w, _ = self.blur
        return w == page.widget().width() and x == self.viewport_x(page)

    def refresh(self):
        page = self.win.current_scroll_area()
        value = page.verticalScrollBar().value() if page is not None else 0
        target = 0.0 if page is None else min(1.0, value / 16.0)
        if target > 0.0:
            c = self.cache
            zone = TITLEBAR_H + TITLEBAR_SOFT
            if (c is None or c["page"] is not page or c["dpr"] != self.win.devicePixelRatioF()
                    or c["w"] != page.widget().width() or c["x"] != self.viewport_x(page)
                    or value < c["top"] or (value + zone > c["top"] + c["height"]
                                            and c["top"] + c["height"] < page.widget().height())):
                c = self.cache = self.build_cache(page, value)
            if c is not None:
                img, dpr = self.compose_blur(c, value)
                self.blur = (img, c["x"], c["w"], dpr)
                self.repaint_all()
        if self.snap_next:
            self.snap_next = False
            self.fade.stop()
            self.target = self.amount = target
            self.repaint_all()
        else:
            self._fade_to(target)

    def paintEvent(self, _):
        p = QPainter(self)
        p.fillRect(QRectF(0, 0, self.win.sidebar.width(), TITLEBAR_H), QColor(SIDEBAR_BG))

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton and self.window().windowHandle():
            WindowState.dragging = True
            self.window().windowHandle().startSystemMove()

    def mouseDoubleClickEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.toggle_max()



class SoftEdge(QWidget):
    """Blur that keeps going below the title bar and fades out gradually, so the bar has no hard edge."""

    def __init__(self, bar):
        super().__init__(bar.win)
        self.bar = bar
        self.setAttribute(Qt.WA_TransparentForMouseEvents)

    def paintEvent(self, _):
        b = self.bar
        p = QPainter(self)
        if not b.blur or b.amount <= 0.0 or self.height() <= 0:
            return
        img, bx, bw, dpr = b.blur
        page = b.win.current_scroll_area()
        if page is None:
            return
        x, w = b.viewport_x(page), page.widget().width()
        if (x, w) != (bx, bw):
            b.schedule()
        p.setOpacity(b.amount)
        p.drawImage(QRectF(x, 0, w, self.height()), img, QRectF(0, 0, img.width(), img.height()))



class EdgeGrip(QWidget):
    """Invisible strip on a window edge or corner that starts a native resize."""

    def __init__(self, win, edges, cursor):
        super().__init__(win)
        self.edges = edges
        self.setCursor(cursor)

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton and self.window().windowHandle():
            self.window().windowHandle().startSystemResize(self.edges)


class Sidebar(QFrame):
    """Sidebar whose selection highlight follows the active item on a spring: both edges chase the target,
    the leading edge stiffer than the trailing one (so it stretches), and a new click mid-flight keeps
    its momentum. The divider fades out at both ends."""
    FADE = SIDE_FADE
    MAX_STRETCH = 1.7  # tallest the moving highlight may get, in item heights

    def __init__(self):
        super().__init__()
        self.current = None
        self.edges = None
        self.goal = None
        self.vel = [0.0, 0.0]
        self.mid = [0.0, 0.0]
        self.mvel = [0.0, 0.0]
        self.omega = (30.0, 30.0)
        self.lead_k = 1
        self.last = 0.0
        self.fresh = False
        self.timer = QTimer(self)
        self.timer.setTimerType(Qt.PreciseTimer)
        self.timer.setInterval(8)
        self.timer.timeout.connect(self.tick)

    def _set_edges(self, edges):
        old, self.edges = self.edges, edges
        if self.current is None or old is None:
            self.update()
            return
        top = int(min(old[0], edges[0])) - 2
        bottom = int(max(old[1], edges[1])) + 3
        self.update(QRect(0, top, self.width(), bottom - top))

    def select(self, btn):
        """Make btn the highlighted item; the highlight springs over if the sidebar is showing."""
        self.current = btn
        scale = self.devicePixelRatioF()
        goal = (round(btn.y() * scale) / scale, round((btn.y() + btn.height()) * scale) / scale)
        if self.edges is None or not self.isVisible():
            self.edges = self.goal = goal
            self.vel = [0.0, 0.0]
            self.mid, self.mvel = list(goal), [0.0, 0.0]
            self.timer.stop()
            self.update()
            return
        if goal[0] != self.goal[0]:
            down = goal[0] > self.edges[0]
            self.lead_k = 1 if down else 0
            self.omega = (31.0, 52.0) if down else (52.0, 31.0)
        self.goal = goal
        if not self.timer.isActive():
            self.mid, self.mvel = list(self.edges), [0.0, 0.0]
            hz = self.screen().refreshRate() if self.screen() else 60.0
            self.timer.setInterval(max(4, int(1000 / max(hz, 30.0)) - 1))
            self.fresh = False
            self.last = time.monotonic() - 1 / 60
            self.timer.start()
        self.tick()
        self.repaint()

    @staticmethod
    def spring(pos, vel, goal, omega, dt):
        d0 = pos - goal
        b = vel + omega * d0
        decay = math.exp(-omega * dt)
        d = (d0 + b * dt) * decay
        v = (b - omega * (d0 + b * dt)) * decay
        return goal + d, v

    def tick(self):
        now = time.monotonic()
        if self.fresh:
            self.fresh = False
            self.last = now
            return
        dt = min(now - self.last, 1 / 20)
        self.last = now
        pos = list(self.edges)
        lead, trail = self.lead_k, 1 - self.lead_k
        # Two springs in a chain: an invisible target eases toward the goal, and the highlight eases toward that
        # target. Motion starts and ends with smoothly changing acceleration instead of a hard kick, and the
        # leading edge still moves faster than the trailing one so the highlight stretches. Stepped in slices of
        # about 8 ms so a late frame doesn't change the motion.
        steps = max(1, math.ceil(dt / 0.008))
        h = dt / steps
        for _ in range(steps):
            for k, w in ((lead, 45.0), (trail, 34.0)):
                self.mid[k], self.mvel[k] = self.spring(self.mid[k], self.mvel[k], self.goal[k], w, h)
                pos[k], self.vel[k] = self.spring(pos[k], self.vel[k], self.mid[k], w, h)
        if all(abs(pos[k] - self.goal[k]) < 0.05 and abs(self.vel[k]) < 1.0
               and abs(self.mid[k] - self.goal[k]) < 0.05 and abs(self.mvel[k]) < 1.0 for k in (0, 1)):
            pos = list(self.goal)
            self.vel = [0.0, 0.0]
            self.mid, self.mvel = list(self.goal), [0.0, 0.0]
            self.timer.stop()
        self._set_edges((pos[0], pos[1]))

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if self.current is not None:
            self.timer.stop()
            self.vel = [0.0, 0.0]
            self.edges = self.goal = (float(self.current.y()), float(self.current.y() + self.current.height()))
            self.mid, self.mvel = list(self.goal), [0.0, 0.0]
            self.update()

    def paintEvent(self, e):
        super().paintEvent(e)
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        if self.current is not None and self.edges is not None:
            top, bottom = self.edges
            # On a long jump the trailing edge lags far behind and the highlight stretches into a tall smear.
            # Cap the stretch so it stays a pill that travels, and let the trailing edge catch up as it settles.
            most = self.current.height() * self.MAX_STRETCH
            if bottom - top > most:
                if self.lead_k:
                    top = bottom - most
                else:
                    bottom = top + most
            scale = self.devicePixelRatioF()
            settled = not self.timer.isActive()
            if settled:
                top, bottom = round(top * scale) / scale, round(bottom * scale) / scale
            r = QRectF(self.current.x(), top, self.current.width(), max(1.0, bottom - top))
            body = QPainterPath()
            body.addPath(squircle(r, 10))
            p.fillPath(body, QColor(20, 20, 20))
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(QColor(255, 255, 255, 8), 1))
            p.drawPath(squircle(r.adjusted(0.5, 0.5, -0.5, -0.5), 9.5))


class Kernel(QWidget):
    logged = Signal(str)
    popup_log = Signal(int, str)
    tweak_progress = Signal(int, float, str)
    found = Signal(list)
    icon_ready = Signal(str, QImage)
    specs_ready = Signal(list, str)
    updates_ready = Signal(object)
    drives_ready = Signal(list)
    uninstall_done = Signal(object, str)
    app_removed = Signal(str)
    apps_sized = Signal(int, dict, bool)
    health_ready = Signal(dict)
    notes_ready = Signal(object)
    monitor_sample = Signal(dict)
    monitor_error = Signal(str)
    monitor_finished = Signal(int, str)
    update_checked = Signal(int, str, str, str)

    def __init__(self):
        super().__init__()
        self.cfg = Config()
        SmoothScroller.on = self.cfg.smooth_scroll
        self.jobs = JobManager(os.path.join(self.cfg.dir, "downloads.json"))
        self.icons, self.icon_widgets, self.icon_pending = {}, {}, set()
        self.icon_q = queue.Queue()
        self.icon_done = queue.Queue()
        self.info_q, self.info_done, self.info_rows = queue.Queue(), queue.Queue(), {}
        self.info_deferred = []
        QTimer.singleShot(2000, self.flush_info)
        self.info_cache_path = os.path.join(self.cfg.dir, "apps_info.json")
        self.info_dirty = False
        try:
            with open(self.info_cache_path, encoding="utf-8") as f:
                self.info_cache = json.load(f)
        except (OSError, ValueError):
            self.info_cache = {}
        if not isinstance(self.info_cache, dict):
            self.info_cache = {}
        for _ in range(4):
            threading.Thread(target=self.info_loop, daemon=True).start()
        self.icon_timer = QTimer(self)
        self.icon_timer.timeout.connect(self.drain_icons)
        self.icon_timer.start(100)
        self.catalog_domain = {c[2]: c[3] for c in apps.CATALOG}
        for _ in range(6):
            threading.Thread(target=self.icon_loop, daemon=True).start()
        self.anim = None
        self.tweak_job = None
        self.tweak_run = 0
        self.tweak_key = None
        self.tweak_queue = []

        self.setObjectName("window")
        self.setWindowTitle("Kernel")
        avail = QApplication.primaryScreen().availableGeometry()
        self.resize(min(1180, avail.width() - 80), min(820, avail.height() - 80))
        if self.cfg.win_size:
            self.resize(min(max(self.cfg.win_size[0], 640), avail.width()), min(max(self.cfg.win_size[1], 480), avail.height()))
        self.setMinimumSize(640, 480)
        if CUSTOM_TITLEBAR:
            self.setWindowFlags(self.windowFlags() | Qt.FramelessWindowHint | Qt.WindowMinMaxButtonsHint
                                | Qt.WindowSystemMenuHint)
            try:
                native_frame(int(self.winId()))
            except Exception:
                pass

        outer = QHBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        side = Sidebar()
        self.sidebar = side
        side.setObjectName("sidebar")
        side.setFixedWidth(self.fontMetrics().height() * 12)
        sl = QVBoxLayout(side)
        sl.setContentsMargins(14, 24, 14, 14)
        sl.setSpacing(4)
        logo = QLabel("Kernel")
        logo.setObjectName("h1")
        if CUSTOM_TITLEBAR:
            sl.addSpacing(logo.sizeHint().height())
        else:
            sl.addWidget(logo)
        sl.addSpacing(6)
        outer.addWidget(side)

        right = QWidget()
        rv = QVBoxLayout(right)
        rv.setContentsMargins(0, 0, 0, 0)
        rv.setSpacing(0)
        outer.addWidget(right, 1)
        self.stack = QStackedWidget()
        rv.addWidget(self.stack, 1)

        self.rows = []
        self.action_rows = []
        self.stack.addWidget(self.build_tweaks())
        self.stack.addWidget(self.build_apps())
        self.stack.addWidget(self.build_gaming())
        self.stack.addWidget(self.build_storage())
        self.stack.addWidget(self.build_specs())
        self.stack.addWidget(self.build_activity())
        self.stack.addWidget(self.build_settings())

        self.navs = []
        group = QButtonGroup(self)
        for text, idx, g in (("Tweaks", TWEAKS, "tweaks"), ("Performance", GAMING, "gaming"),
                             ("Applications", APPS, "apps"), ("Storage", STORAGE, "storage"),
                             ("Specifications", SPECS, "specs"), ("Activity", ACTIVITY, "activity")):
            sl.addWidget(self.nav(text, idx, g, group))
        sl.addStretch()
        sl.addWidget(self.nav("Settings", SETTINGS, "settings", group))
        self.navs.sort(key=lambda b: b[0])
        self.navs[0][1].setChecked(True)
        self.sidebar.select(self.navs[0][1])

        self.build_overlay()

        self.logged.connect(self.log.appendPlainText)
        self.jobs.logged.connect(self.log.appendPlainText)
        self.jobs.added.connect(self.add_job_row)

        self.applied_states = {}
        for r, key, _, fn in self.rows:
            active = is_active(fn)
            self.applied_states[key] = active
            r.set_active(active)
        for job in self.jobs.load():
            self.add_job_row(job)
        self.update_pill()
        if not is_admin():
            self.logged.emit("Not running as administrator - admin tasks will fail.")


    def build_overlay(self):
        self.overlay = Overlay(self)
        self.overlay.closed.connect(self.collapse_downloads)
        panel = Panel(self.overlay)
        self.overlay.panel = panel
        pl = QVBoxLayout(panel)
        pl.setContentsMargins(18, 16, 0, 18)
        pl.setSpacing(10)
        head = QHBoxLayout()
        head.setContentsMargins(0, 0, 18, 0)
        h = QLabel("Downloads")
        h.setStyleSheet("font-size: 22px; font-weight: 500;")
        head.addWidget(h)
        head.addStretch()
        clear = Button("Clear completed")
        clear.setCursor(Qt.PointingHandCursor)
        clear.setFixedWidth(max(ROW_ACTION_BUTTON_WIDTH, QFontMetrics(clear.font()).horizontalAdvance("Clear completed") + 44))
        clear.setFixedHeight(clear.sizeHint().height())
        clear.clicked.connect(self.clear_finished)
        head.addWidget(clear)
        pl.addLayout(head)
        self.dl_hint = FlatLabel("No downloads yet. Anything you download or install shows up here.", 13)
        self.dl_hint.setContentsMargins(0, 4, 18, 0)
        pl.addWidget(self.dl_hint)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setObjectName("dlscroll")
        scroll.setStyleSheet("#dlscroll { background: transparent; border: none; }")
        scroll.viewport().setObjectName("dlvp")
        scroll.viewport().setStyleSheet("#dlvp { background: transparent; }")
        inner = QWidget()
        inner.setObjectName("dlinner")
        inner.setStyleSheet("#dlinner { background: transparent; }")
        self.dl_list = QVBoxLayout(inner)
        self.dl_list.setContentsMargins(0, 0, 18, 0)
        self.dl_list.setSpacing(2)
        self.dl_list.addStretch()
        scroll.setWidget(inner)
        SmoothScroller(scroll)
        self.dl_bar = IOSScrollBar(scroll, top=4, bottom=4, pill=(4, 6), strip=12)
        pl.addWidget(scroll, 1)
        self.job_rows = []
        self.overlay.hide()

        self.pill = Button("Downloads", "pill")
        self.pill.setParent(self)
        self.pill.setCheckable(True)
        self.pill.setIcon(button_icon("Downloads"))
        self.pill.setCheckable(True)
        self.pill.clicked.connect(self.toggle_downloads)
        self.badge = CountBadge(self)
        self.badge.follow(self.pill)
        self.pill_tick = QTimer(self)
        self.pill_tick.setInterval(250)
        self.pill_tick.timeout.connect(self.refresh_pill_backdrop)
        self.pill_tick.start()
        for i in range(self.stack.count()):
            w = self.stack.widget(i)
            for sa in ([w] if isinstance(w, QScrollArea) else w.findChildren(QScrollArea)):
                sa.verticalScrollBar().valueChanged.connect(self.refresh_pill_backdrop)
        self.fade = None
        if CUSTOM_TITLEBAR:
            self.titlebar = TitleBar(self)
            self.titlebar.soft = self.softedge = SoftEdge(self.titlebar)
            for i in range(self.stack.count()):
                w = self.stack.widget(i)
                for sa in ([w] if isinstance(w, QScrollArea) else w.findChildren(QScrollArea)):
                    sa.verticalScrollBar().valueChanged.connect(self.titlebar.refresh)
            self.grips = [
                EdgeGrip(self, Qt.LeftEdge, Qt.SizeHorCursor), EdgeGrip(self, Qt.RightEdge, Qt.SizeHorCursor),
                EdgeGrip(self, Qt.TopEdge, Qt.SizeVerCursor), EdgeGrip(self, Qt.BottomEdge, Qt.SizeVerCursor),
                EdgeGrip(self, Qt.LeftEdge | Qt.TopEdge, Qt.SizeFDiagCursor),
                EdgeGrip(self, Qt.RightEdge | Qt.TopEdge, Qt.SizeBDiagCursor),
                EdgeGrip(self, Qt.LeftEdge | Qt.BottomEdge, Qt.SizeBDiagCursor),
                EdgeGrip(self, Qt.RightEdge | Qt.BottomEdge, Qt.SizeFDiagCursor)]
        self.result_popup = ResultPopup(self)
        self.result_popup.view_log.connect(self.open_log)
        self.popup_log.connect(self.on_popup_log)
        self.tweak_progress.connect(self.on_tweak_progress)
        self.confirm_dialog = ConfirmDialog(self)
        self.notes_dialog = NotesDialog(self)
        self.notes_manual = False
        self.notes_ready.connect(self.show_whats_new)
        self.place_overlay()

    def current_scroll_area(self):
        cur = self.stack.currentWidget()
        return cur if isinstance(cur, QScrollArea) else cur.findChild(QScrollArea)

    def raise_chrome(self):
        if hasattr(self, "titlebar"):
            self.softedge.raise_()
            self.titlebar.raise_()
            for g in self.grips:
                g.raise_()
        self.pill.raise_()
        self.badge.raise_()

    def changeEvent(self, e):
        super().changeEvent(e)
        if e.type() == QEvent.WindowStateChange and hasattr(self, "titlebar"):
            self.titlebar.sync()
            self.place_overlay()

    def refresh_pill_backdrop(self):
        if (not self.pill.isVisible() or not self.isActiveWindow() or self.overlay.isVisible()
                or self.fade or self.anim or self.pill.isDown() or WindowState.moving):
            return
        g = self.pill.geometry()
        cur = self.stack.currentWidget()
        page = cur if isinstance(cur, QScrollArea) else cur.findChild(QScrollArea)
        if page is None:
            self.pill.backdrop = None
            return
        m = 24
        area = QRect(page.mapTo(self, QPoint(0, 0)), page.size())
        region = g.adjusted(-m, -m, m, m) & area
        if region.isEmpty():
            return
        shot = page.grab(QRect(page.mapFrom(self, region.topLeft()), region.size()))
        if shot.isNull():
            return
        shot.setDevicePixelRatio(1.0)
        pm = blurred(shot, radius=10)
        k = pm.width() / region.width()
        off = g.topLeft() - region.topLeft()
        self.pill.backdrop = (pm, QRectF(off.x() * k, off.y() * k, g.width() * k, g.height() * k))
        self.pill.update()

    def place_overlay(self):
        w, h = self.width(), self.height()
        self.overlay.setGeometry(0, 0, w, h)
        if hasattr(self, "confirm_dialog"):
            self.confirm_dialog.setGeometry(0, 0, w, h)
            self.confirm_dialog.place()
            self.notes_dialog.setGeometry(0, 0, w, h)
            self.notes_dialog.place()
        if hasattr(self, "result_popup"):
            self.result_popup.place()
        pw = min(520, w - 48)
        ph = min(600, h - 137)
        shift = TITLEBAR_H - 16 if hasattr(self, "titlebar") else 0
        self.overlay.panel.setGeometry(w - 36 - pw, 89 + shift, pw, ph)
        self.pill.adjustSize()
        self.pill.move(w - 36 - self.pill.width(), 33 + shift)
        self.badge.attach(self.pill)
        if hasattr(self, "titlebar"):
            self.titlebar.setGeometry(0, 0, w, TITLEBAR_H)
            self.softedge.setGeometry(0, 0, w, TITLEBAR_H + TITLEBAR_SOFT)
            t, c = 4, 8
            full = not (self.isMaximized() or self.isFullScreen())
            geo = [(0, c, t, h - 2 * c), (w - t, c, t, h - 2 * c), (c, 0, w - 2 * c - CAPTION_W, t),
                   (c, h - t, w - 2 * c, t), (0, 0, c, c), (w - c, 0, c, c), (0, h - c, c, c), (w - c, h - c, c, c)]
            for g, r in zip(self.grips, geo):
                g.setGeometry(*r)
                g.setVisible(full)
            self.titlebar.schedule()
        self.raise_chrome()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if hasattr(self, "overlay"):
            self.place_overlay()

    def toggle_downloads(self):
        if self.pill.isChecked():
            self.expand_downloads()
        else:
            self.collapse_downloads()

    def expand_downloads(self):
        closing = bool(self.fade) and not self.fade_show
        if self.overlay.isVisible() and not closing:
            return
        start = 0.0
        if closing:
            start = self.overlay.graphicsEffect().opacity() if self.overlay.graphicsEffect() else 1.0
        else:
            badge_shown = not self.badge.isHidden()
            self.pill.hide()
            self.badge.hide()
            shot = self.grab()
            self.pill.show()
            self.badge.setVisible(badge_shown)
            self.overlay.panel.bg = blurred(shot)
        self.place_overlay()
        self.pill.setChecked(True)
        self.run_fade(start, 1.0, show=True)
        self.overlay.raise_()
        self.raise_chrome()

    def collapse_downloads(self):
        self.pill.setChecked(False)
        if self.overlay.isVisible():
            self.run_fade(1.0, 0.0, show=False)

    def run_fade(self, a, b, show):
        if self.fade:
            self.fade.stop()
        fx = PanelPopEffect(self.overlay.panel)
        fx.set_state(a)
        self.overlay.setGraphicsEffect(fx)
        self.overlay.show()
        anim = QVariantAnimation(self)
        anim.setDuration(FluentCombo.FADE_IN_MS if show else FluentCombo.FADE_OUT_MS)
        anim.setStartValue(a)
        anim.setEndValue(b)
        anim.setEasingCurve(bezier_curve(0.16, 1.0, 0.3, 1.0) if show else bezier_curve(0.4, 0.0, 0.2, 1.0))
        anim.valueChanged.connect(lambda v: self.set_fade_progress(fx, float(v)))
        anim.finished.connect(self.fade_done)
        self.fade, self.fade_show = anim, show
        anim.start()

    def set_fade_progress(self, fx, v):
        if isValid(fx):
            fx.set_state(v)

    def fade_done(self):
        if not self.fade_show:
            self.overlay.hide()
        self.overlay.setGraphicsEffect(None)
        self.fade = None

    def update_pill(self):
        active = [j for j in self.jobs.jobs if j.active and not getattr(j, "hidden", False)]
        self.pill.setText("  Downloads")
        self.badge.set_count(len(active))
        self.place_overlay()

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape and self.notes_dialog.isVisible():
            self.notes_dialog.finish(True)
        elif e.key() == Qt.Key_Escape and self.confirm_dialog.isVisible():
            self.confirm_dialog.finish(False)
        elif e.key() == Qt.Key_Escape and self.result_popup.isVisible():
            self.result_popup.dismiss()
        elif e.key() == Qt.Key_Escape and self.overlay.isVisible():
            self.collapse_downloads()
        else:
            super().keyPressEvent(e)


    def nav(self, text, index, glyph, group):
        b = NavButton(text, GLYPH[glyph])
        b.clicked.connect(lambda: self.goto(index))
        group.addButton(b)
        self.navs.append((index, b))
        return b

    def flush_info(self):
        """Start the queued app version/size lookups (once)."""
        pending, self.info_deferred = self.info_deferred, []
        for pkg in pending:
            self.info_q.put(pkg)

    def start_specs_scan(self):
        """Hardware and Windows Update detection run once, when Specifications is first opened or shortly after launch."""
        if getattr(self, "specs_scan_started", False):
            return
        self.specs_scan_started = True
        threading.Thread(target=self.specs_scan, daemon=True).start()

    def goto(self, index):
        if self.overlay.isVisible():
            self.collapse_downloads()
        for i, b in self.navs:
            b.setChecked(i == index)
            if i == index:
                self.sidebar.select(b)
        if index == self.stack.currentIndex():
            return
        self.finish_anim()
        self.pill.backdrop = None
        self.pill.update()
        self.stack.setCurrentIndex(index)
        if hasattr(self, "titlebar"):
            self.titlebar.schedule(instant=True)
        if index == APPS:
            self.flush_info()
        if index == APPS and time.time() - getattr(self, "info_stamp", 0) > 1800:
            self.info_stamp = time.time()
            for key in list(self.info_rows):
                self.info_q.put(key)
        if index == GAMING:
            self.refresh_display_status()
        if index == SPECS:
            self.start_specs_scan()
            self.start_monitor()
        if index == STORAGE:
            self.refresh_drives()
        if not hasattr(self, "page_cover"):
            self.page_cover = FadeCover(self.stack, BG)
            self.page_cover.anim.finished.connect(self.finish_anim)
        self.page_cover.start()
        self.anim, self.anim_page = self.page_cover.anim, self.stack.currentWidget()

    def finish_anim(self):
        if self.anim is None:
            return
        self.anim = None
        self.page_cover.stop()
        QTimer.singleShot(0, self.refresh_pill_backdrop)


    def make_icon(self, key, domain, name):
        domain = domain or self.catalog_domain.get(key)
        w = AppIcon(name)
        self.icon_widgets.setdefault(key, []).append(w)
        if key in self.icons:
            w.set_image(self.icons[key])
        elif key not in self.icon_pending and domain != "github.com":
            self.icon_pending.add(key)
            self.icon_q.put((key, domain))
        return w

    def icon_loop(self):
        while True:
            key, domain = self.icon_q.get()
            img = QImage()
            for attempt in range(4):
                data = apps.icon_bytes(key, domain, google_only=attempt % 2 == 1)
                ok = bool(data) and img.loadFromData(data)
                if ok and not img.isNull():
                    break
                img = QImage()
                time.sleep(1.5)
            if not img.isNull():
                self.icon_done.put((key, img))

    def drain_icons(self):
        while True:
            try:
                key, img = self.icon_done.get_nowait()
            except queue.Empty:
                break
            self.on_icon(key, img)
        while True:
            try:
                key, version, size, url = self.info_done.get_nowait()
            except queue.Empty:
                return
            row = self.info_rows.get(key)
            if row is not None and isValid(row) and version:
                row.set_info(version, size, url)
                if self.info_cache.get(key) != [version, size, url]:
                    self.info_cache[key] = [version, size, url]
                    self.info_dirty = True

    def info_loop(self):
        while True:
            key = self.info_q.get()
            version, size, url = "", 0, ""
            for attempt in range(3):
                try:
                    version, size, url = apps.info(key)
                except Exception:
                    version = ""
                if version:
                    break
                time.sleep(4 * (attempt + 1))
            if version:
                self.info_done.put((key, version, size, url))

    def on_icon(self, key, img):
        self.icons[key] = img
        for w in self.icon_widgets.get(key, []):
            if isValid(w):
                w.set_image(img)


    def build_gaming(self):
        self.nvidia_control = None
        self.nvidia_error = None
        try:
            self.nvidia_control = display_controls.NVIDIAControl()
        except display_controls.NVIDIAUnavailable as ex:
            self.nvidia_error = str(ex)
        page = self.build_tweaks("Performance", ("Performance", "NVIDIA"))
        self.add_display_controls(page)
        page.col.addStretch()
        return page

    @staticmethod
    def display_key(name):
        return (name or "").casefold()

    def add_display_controls(self, page):
        page.section("Display")
        self.display_applied = {}
        self.vibrance_range = None

        try:
            displays = display_controls.get_all_displays()
        except OSError:
            displays = []
        try:
            primary = display_controls._primary_device_name()
        except OSError:
            primary = None
        self.display_combo = FluentCombo()
        for name, label in displays:
            self.display_combo.addItem(label, name)
        if not displays:
            self.display_combo.addItem("Primary display", primary)
        for i in range(self.display_combo.count()):
            if self.display_key(self.display_combo.itemData(i)) == self.display_key(primary):
                self.display_combo.setCurrentIndex(i)
        self.current_display = self.display_combo.currentData()
        display_row = Row("Display", "Choose which monitor the settings below apply to")
        display_row.right.addWidget(self.display_combo)
        page.add(display_row)

        self.refresh_row = Row(
            "Highest refresh rate",
            "Checking this display's highest rate at its current resolution...")
        self.refresh_row.setObjectName("row")
        self.highest_refresh_button = Button("Check")
        self.highest_refresh_button.clicked.connect(self.apply_highest_refresh)
        self.refresh_row.right.addWidget(self.highest_refresh_button)
        page.add(self.refresh_row)
        self.display_status = QLabel("")
        self.display_status.setObjectName("muted")
        self.display_status.setWordWrap(True)
        self.display_status.setContentsMargins(16, 10, 16, 14)
        page.col.addWidget(self.display_status)

        def make_input():
            edit = CenteredLineEdit()
            edit.setAlignment(Qt.AlignCenter)
            tf = QFont(QApplication.font())
            tf.setPixelSize(15)
            tf.setStyleStrategy(QFont.PreferAntialias | QFont.NoSubpixelAntialias)
            tf.setHintingPreference(QFont.PreferNoHinting)
            edit.setFont(tf)
            fm = edit.fontMetrics()
            edit.setFixedSize(fm.horizontalAdvance("0.00") + 30, fm.height() + 16)
            metrics = QFontMetricsF(edit.font())
            ink = metrics.tightBoundingRect("0123456789")
            shift = (metrics.descent() - metrics.ascent()) / 2 - ink.center().y()
            top, bottom = (round(2 * shift), 0) if shift >= 0 else (0, round(-2 * shift))
            edit.setStyleSheet(
                "QLineEdit { background: transparent; border: 1px solid transparent; "
                "padding: %dpx 4px %dpx 4px; selection-background-color: #444444; }" % (top, bottom))
            return edit

        def add_slider_row(title, subtitle, value_label, edit, slider):
            row = Row(title, subtitle)
            row.right.addWidget(value_label)
            row.right.addWidget(edit)
            row.right.addWidget(slider)
            page.add(row)

        self.gamma_slider = FineSlider()
        self.gamma_slider.setRange(40, 280)
        self.gamma_slider.setFixedWidth(220)
        self.gamma_value = QLabel()
        self.gamma_input = make_input()
        add_slider_row("Gamma", "Adjust the NVIDIA driver gamma correction",
                       self.gamma_value, self.gamma_input, self.gamma_slider)

        self.contrast_slider = FineSlider()
        self.contrast_slider.setRange(0, 100)
        self.contrast_slider.setFixedWidth(220)
        self.contrast_value = QLabel()
        self.contrast_input = make_input()
        add_slider_row("Contrast", "Adjust contrast through the NVIDIA driver",
                       self.contrast_value, self.contrast_input, self.contrast_slider)

        self.brightness_slider = FineSlider()
        self.brightness_slider.setRange(0, 100)
        self.brightness_slider.setFixedWidth(220)
        self.brightness_value = QLabel()
        self.brightness_input = make_input()
        add_slider_row("Brightness", "Adjust brightness through the NVIDIA driver",
                       self.brightness_value, self.brightness_input, self.brightness_slider)

        self.vibrance_slider = FineSlider()
        self.vibrance_slider.setFixedWidth(220)
        self.vibrance_value = QLabel()
        self.vibrance_input = make_input()
        add_slider_row("Digital vibrance", "Adjust NVIDIA digital vibrance",
                       self.vibrance_value, self.vibrance_input, self.vibrance_slider)

        self.gamma_contrast_timer = QTimer(self)
        self.gamma_contrast_timer.setSingleShot(True)
        self.gamma_contrast_timer.timeout.connect(self.push_gamma_contrast)
        self.vibrance_timer = QTimer(self)
        self.vibrance_timer.setSingleShot(True)
        self.vibrance_timer.timeout.connect(self.push_vibrance)
        self.gamma_slider.valueChanged.connect(self.queue_gamma_contrast)
        self.contrast_slider.valueChanged.connect(self.queue_gamma_contrast)
        self.brightness_slider.valueChanged.connect(self.queue_gamma_contrast)
        self.brightness_slider.sliderReleased.connect(lambda: self.gamma_contrast_timer.start(0))
        self.brightness_input.editingFinished.connect(self.brightness_input_changed)
        self.vibrance_slider.valueChanged.connect(self.queue_vibrance)
        self.gamma_slider.sliderReleased.connect(lambda: self.gamma_contrast_timer.start(0))
        self.contrast_slider.sliderReleased.connect(lambda: self.gamma_contrast_timer.start(0))
        self.vibrance_slider.sliderReleased.connect(lambda: self.vibrance_timer.start(0))
        self.gamma_input.editingFinished.connect(self.gamma_input_changed)
        self.contrast_input.editingFinished.connect(self.contrast_input_changed)
        self.vibrance_input.editingFinished.connect(self.vibrance_input_changed)

        controls = Row("")
        self.display_reset_button = Button("Reset")
        self.display_reset_button.setFixedWidth(ROW_ACTION_BUTTON_WIDTH)
        self.display_reset_button.clicked.connect(self.reset_display_values)
        self.display_apply_button = Button("Apply")
        self.display_apply_button.setFixedWidth(ROW_ACTION_BUTTON_WIDTH)
        self.display_apply_button.clicked.connect(self.apply_display_settings)
        controls.right.addWidget(self.display_reset_button)
        controls.right.addWidget(self.display_apply_button)
        page.add(controls)

        self.migrate_legacy_display_cfg()
        self.apply_saved_display_settings()
        self.load_display(self.current_display)
        self.refresh_display_status()
        self.display_combo.currentIndexChanged.connect(self.on_display_changed)

    def migrate_legacy_display_cfg(self):
        legacy, self.cfg.legacy_display = self.cfg.legacy_display, None
        if not legacy:
            return
        try:
            primary = display_controls._primary_device_name()
        except OSError:
            primary = None
        if primary:
            self.cfg.nvidia_displays.setdefault(
                self.display_key(primary), {"gamma": legacy[0], "contrast": legacy[1]})

    def apply_saved_display_settings(self):
        control = self.nvidia_control
        if control is None or not control.supports_gamma_contrast:
            return
        for name in control.display_names:
            saved = self.cfg.nvidia_displays.get(self.display_key(name))
            if not saved or (saved["gamma"], saved["contrast"], saved.get("brightness", 50)) == (100, 50, 50):
                continue
            if control.select(name):
                try:
                    control.set_gamma_contrast(saved["gamma"] / 100, saved["contrast"], saved.get("brightness", 50))
                except display_controls.DisplayError as ex:
                    self.logged.emit(f"NVIDIA display adjustment failed for {name}: {ex}")

    def load_display(self, name):
        """Show the kept (applied) values of a display in the controls and enable what it supports."""
        control = self.nvidia_control
        supported = control is not None and control.select(name)
        gamma_ok = supported and control.supports_gamma_contrast
        vibrance_ok = supported and control.supports_vibrance
        if control is None:
            status = f"NVIDIA display controls are unavailable: {self.nvidia_error}"
        elif not supported:
            status = ("This display is not connected to an NVIDIA output, so gamma, contrast, brightness and "
                      "digital vibrance can't be changed for it.")
        else:
            status = ("Settings are applied through the NVIDIA driver; the NVIDIA App is not required. "
                      "Changes preview live and are only kept once you press Apply.")
            if not gamma_ok:
                status += " NVIDIA gamma-correction control is unavailable."

        self.vibrance_range = None
        state = None
        if supported:
            key = self.display_key(name)
            state = self.display_applied.get(key)
            if state is None:
                saved = self.cfg.nvidia_displays.get(key, {})
                state = {"gamma": saved.get("gamma", 100), "contrast": saved.get("contrast", 50),
                         "brightness": saved.get("brightness", 50), "vibrance": None}
                self.display_applied[key] = state
            if vibrance_ok:
                try:
                    low, high, current = control.vibrance_info()
                except display_controls.DisplayError as ex:
                    vibrance_ok = False
                    status += f" {ex}"
                else:
                    self.vibrance_range = (low, high)
                    if state["vibrance"] is None:
                        state["vibrance"] = current
            else:
                status += " NVIDIA digital-vibrance control is unavailable."

        self.display_status.setText(status)
        for widget in (self.gamma_slider, self.gamma_input, self.contrast_slider, self.contrast_input,
                       self.brightness_slider, self.brightness_input):
            widget.setEnabled(bool(gamma_ok))
        for widget in (self.vibrance_slider, self.vibrance_input):
            widget.setEnabled(bool(vibrance_ok))
        self.display_reset_button.setEnabled(bool(gamma_ok or vibrance_ok))
        self.display_apply_button.setEnabled(bool(gamma_ok or vibrance_ok))
        self.set_display_controls(
            state["gamma"] if gamma_ok else None,
            state["contrast"] if gamma_ok else None,
            state["brightness"] if gamma_ok else None,
            state["vibrance"] if vibrance_ok else None)

    def set_display_controls(self, gamma, contrast, brightness, vibrance):
        """Move the sliders without triggering a live preview; None shows a control as unavailable."""
        sliders = (self.gamma_slider, self.contrast_slider, self.brightness_slider, self.vibrance_slider)
        for slider in sliders:
            slider.blockSignals(True)
        if gamma is not None:
            self.gamma_slider.setValue(gamma)
            self.contrast_slider.setValue(contrast)
            self.brightness_slider.setValue(brightness)
        if vibrance is not None and self.vibrance_range:
            self.vibrance_slider.setRange(*self.vibrance_range)
            self.vibrance_slider.setValue(vibrance)
        for slider in sliders:
            slider.blockSignals(False)
        if gamma is None:
            for label, edit in ((self.gamma_value, self.gamma_input), (self.contrast_value, self.contrast_input),
                                (self.brightness_value, self.brightness_input)):
                label.setText("Unavailable")
                edit.setText("")
        else:
            self.show_gamma_contrast()
        if vibrance is None:
            self.vibrance_value.setText("Unavailable")
            self.vibrance_input.setText("")
        else:
            self.show_vibrance()

    def display_values(self):
        """((gamma, contrast, brightness) or None, vibrance or None) currently shown for the selected display."""
        gamma = ((self.gamma_slider.value(), self.contrast_slider.value(), self.brightness_slider.value())
                 if self.gamma_slider.isEnabled() else None)
        vibrance = (self.vibrance_slider.value()
                    if self.vibrance_slider.isEnabled() and self.vibrance_range else None)
        return gamma, vibrance

    def display_dirty(self):
        state = self.display_applied.get(self.display_key(self.current_display))
        if state is None or self.nvidia_control is None:
            return False
        gamma, vibrance = self.display_values()
        return bool((gamma is not None and gamma != (state["gamma"], state["contrast"], state["brightness"]))
                    or (vibrance is not None and vibrance != state["vibrance"]))

    def revert_display(self):
        """Drop live previews: put the driver back to the kept values of the selected display."""
        self.gamma_contrast_timer.stop()
        self.vibrance_timer.stop()
        if not self.display_dirty():
            return
        control = self.nvidia_control
        state = self.display_applied[self.display_key(self.current_display)]
        gamma, vibrance = self.display_values()
        if not control.select(self.current_display):
            return
        try:
            if gamma is not None and gamma != (state["gamma"], state["contrast"], state["brightness"]):
                control.set_gamma_contrast(state["gamma"] / 100, state["contrast"], state["brightness"])
            if vibrance is not None and vibrance != state["vibrance"]:
                control.set_vibrance(state["vibrance"])
        except display_controls.DisplayError as ex:
            self.logged.emit(f"Could not restore the previous display settings: {ex}")

    def on_display_changed(self, *_):
        self.revert_display()
        self.current_display = self.display_combo.currentData()
        self.load_display(self.current_display)
        self.refresh_display_status()

    def reset_display_values(self):
        """Preview gamma 1.00, contrast 50, brightness 50 and vibrance 50; Apply keeps them."""
        if self.gamma_slider.isEnabled():
            self.gamma_slider.setValue(100)
            self.contrast_slider.setValue(50)
            self.brightness_slider.setValue(50)
        if self.vibrance_slider.isEnabled() and self.vibrance_range:
            low, high = self.vibrance_range
            self.vibrance_slider.setValue(max(low, min(high, 50)))

    def apply_display_settings(self):
        control = self.nvidia_control
        if control is None or not control.select(self.current_display):
            return
        self.gamma_contrast_timer.stop()
        self.vibrance_timer.stop()
        self.push_gamma_contrast()
        self.push_vibrance()
        gamma, vibrance = self.display_values()
        key = self.display_key(self.current_display)
        state = self.display_applied[key]
        if gamma is not None:
            state["gamma"], state["contrast"], state["brightness"] = gamma
            self.cfg.nvidia_displays[key] = {"gamma": gamma[0], "contrast": gamma[1], "brightness": gamma[2]}
        if vibrance is not None:
            state["vibrance"] = vibrance
        self.cfg.save()
        self.notify("Display", f"Applied display settings to {self.display_combo.currentText()}.")

    def set_refresh_row(self, text, button, enabled, attention=False):
        self.refresh_row.sub.setText(text)
        self.highest_refresh_button.setText(button)
        self.highest_refresh_button.setEnabled(enabled)
        self.refresh_row.setObjectName("attention" if attention else "row")
        self.refresh_row.style().unpolish(self.refresh_row)
        self.refresh_row.style().polish(self.refresh_row)

    def refresh_display_status(self):
        try:
            info = display_controls.refresh_info(self.current_display)
        except (display_controls.DisplayError, OSError) as ex:
            self.set_refresh_row(str(ex), "Unavailable", False)
            return
        current, highest = info["current"], info["highest"]
        size = f"{info['width']}×{info['height']}"
        if highest > current:
            self.set_refresh_row(
                f"Highest refresh rate not applied · Current {current} Hz · Available {highest} Hz at {size}.",
                f"Apply {highest} Hz", True, True)
        else:
            self.set_refresh_row(
                f"Highest available rate is active · {current} Hz at {size}.", "Applied", False)

    def apply_highest_refresh(self):
        try:
            display_controls.apply_highest_refresh(self.current_display)
        except (display_controls.DisplayError, OSError) as ex:
            self.display_status.setText(f"Could not apply the highest refresh rate: {ex}")
            self.notify("Display", f"Display refresh-rate change failed: {ex}")
            return
        self.refresh_display_status()
        self.notify("Display", f"Applied the highest refresh rate available for {self.display_combo.currentText()}.")

    @staticmethod
    def vibrance_text(value):
        return f"{value}%" if 0 <= value <= 100 else str(value)

    def show_gamma_contrast(self):
        gamma, contrast = self.gamma_slider.value(), self.contrast_slider.value()
        self.gamma_value.setText(f"{gamma / 100:.2f}")
        self.gamma_input.setText(f"{gamma / 100:.2f}")
        self.contrast_value.setText(f"{contrast}%")
        self.contrast_input.setText(str(contrast))
        brightness = self.brightness_slider.value()
        self.brightness_value.setText(f"{brightness}%")
        self.brightness_input.setText(str(brightness))

    def show_vibrance(self):
        value = self.vibrance_slider.value()
        self.vibrance_value.setText(self.vibrance_text(value))
        self.vibrance_input.setText(str(value))

    def queue_gamma_contrast(self, *_):
        self.show_gamma_contrast()
        self.gamma_contrast_timer.start(300)

    def queue_vibrance(self, *_):
        self.show_vibrance()
        self.vibrance_timer.start(300)

    def gamma_input_changed(self):
        try:
            value = round(float(self.gamma_input.text().replace(",", ".")) * 100)
        except ValueError:
            value = self.gamma_slider.value()
        self.gamma_slider.setValue(max(40, min(280, value)))
        self.show_gamma_contrast()

    def contrast_input_changed(self):
        try:
            value = int(self.contrast_input.text())
        except ValueError:
            value = self.contrast_slider.value()
        self.contrast_slider.setValue(max(0, min(100, value)))
        self.show_gamma_contrast()

    def brightness_input_changed(self):
        try:
            value = int(self.brightness_input.text())
        except ValueError:
            value = self.brightness_slider.value()
        self.brightness_slider.setValue(max(0, min(100, value)))
        self.show_gamma_contrast()

    def vibrance_input_changed(self):
        if not self.vibrance_range:
            return
        try:
            value = int(self.vibrance_input.text())
        except ValueError:
            value = self.vibrance_slider.value()
        self.vibrance_slider.setValue(max(self.vibrance_range[0], min(self.vibrance_range[1], value)))
        self.show_vibrance()

    def push_gamma_contrast(self):
        control = self.nvidia_control
        if control is None or not self.gamma_slider.isEnabled() or not control.select(self.current_display):
            return
        try:
            control.set_gamma_contrast(self.gamma_slider.value() / 100, self.contrast_slider.value(),
                                       self.brightness_slider.value())
        except display_controls.DisplayError as ex:
            for widget in (self.gamma_slider, self.gamma_input, self.contrast_slider, self.contrast_input,
                       self.brightness_slider, self.brightness_input):
                widget.setEnabled(False)
            self.display_status.setText(f"NVIDIA gamma or contrast adjustment failed: {ex}")
            self.logged.emit(f"NVIDIA display adjustment failed: {ex}")

    def push_vibrance(self):
        control = self.nvidia_control
        if (control is None or self.vibrance_range is None or not self.vibrance_slider.isEnabled()
                or not control.select(self.current_display)):
            return
        try:
            control.set_vibrance(self.vibrance_slider.value())
        except display_controls.DisplayError as ex:
            for widget in (self.vibrance_slider, self.vibrance_input):
                widget.setEnabled(False)
            self.display_status.setText(f"NVIDIA digital-vibrance adjustment failed: {ex}")
            self.logged.emit(f"NVIDIA digital-vibrance adjustment failed: {ex}")

    def build_tweaks(self, title="Tweaks", SECTION_ORDER=("Appearance", "System"), prefix=None):
        page = Page(title)
        if prefix:
            prefix(page)
        CATEGORY_MAP = {
            "Privacy": "System",
            "Apps": "System",
            "Input": "System",
            "Security": "System",
        }
        INLINE = {"Appearance", "Performance", "NVIDIA", "System"}
        visible = [(CATEGORY_MAP.get(cat, cat), name, desc, fn)
                   for cat, name, desc, fn in TASKS]
        toggles = [t for t in visible if t[3].__name__ not in ONE_SHOT]
        run_row = self.run_row
        for cat in SECTION_ORDER:
            page.section(cat)
            items = [t for t in visible if t[0] == cat and (t[3].__name__ not in ONE_SHOT or cat in INLINE)]
            for _, name, desc, fn in sorted(items, key=lambda t: t[1].lower()):
                if fn.__name__ in ONE_SHOT:
                    page.add(run_row(name, fn))
                    continue
                r = TaskRow(
                    name, desc,
                    lambda _=False, n=name, f=fn: self.run_tasks([(n, f)]),
                    lambda _=False, n=name, f=fn: self.run_reverts([(n, f)]),
                    reversible=fn.__name__ not in IRREVERSIBLE)
                r.always = fn.__name__ in ALWAYS_APPLY
                r.set_active(is_active(fn))
                self.rows.append((r, fn.__name__, name, fn))
                page.add(r)
        if title != "Performance":
            page.col.addStretch()
        return page

    def run_row(self, name, fn, show_revert=True):
        row = RunRow(name, next(t[2] for t in TASKS if t[3] is fn),
                     lambda _=False, n=name, f=fn: self.run_tasks([(n, f)]),
                     is_active(fn), warn=show_revert and fn.__name__ not in ("t_system_repair", "t_nvidia_cache"), show_revert=show_revert)
        if fn.__name__ == "t_system_repair":
            row.b.warns, row.b.TIP_TEXT = True, "May take a few minutes"
        self.action_rows.append((row, fn))
        return row

    def build_storage(self):
        page = Page("Storage")
        page.col.addSpacing(26)
        label = QLabel("Drives")
        label.setObjectName("section")
        page.col.addWidget(label)
        page.col.addSpacing(8)
        self.drive_box = QVBoxLayout()
        self.drive_box.setSpacing(2)
        page.col.addLayout(self.drive_box)

        page.section("Clean up")
        for cat, name, desc, fn in TASKS:
            if cat == "Storage":
                page.add(self.run_row(name, fn, show_revert=False))
        page.col.addSpacing(26)
        apps_header = QHBoxLayout()
        apps_header.setContentsMargins(0, 0, 16, 0)
        apps_label = QLabel("Apps & games")
        apps_label.setObjectName("section")
        apps_header.addWidget(apps_label)
        apps_header.addStretch()
        self.apps_drive = ""
        self.drive_filter = FluentCombo()
        self.drive_filter.setFixedWidth(260)
        self.drive_filter.addItem("All drives", "")
        self.drive_filter.activated.connect(self.on_apps_filter)
        self.sort_filter = SegmentedFilter([("Biggest", True), ("Smallest", False)],
                                          self.drive_filter.sizeHint().height())
        self.sort_filter.activated.connect(self.on_apps_filter)
        apps_header.addWidget(self.drive_filter)
        apps_header.addSpacing(8)
        apps_header.addWidget(self.sort_filter)
        page.col.addLayout(apps_header)
        page.col.addSpacing(16)
        self.apps_box = QVBoxLayout()
        self.apps_box.setSpacing(2)
        page.col.addLayout(self.apps_box)
        page.col.addStretch()
        self.storage_apps = {}
        self.apps_gen = 0
        self.apps_flat = None
        self.apps_done = False
        self.apps_stamp = 0.0
        self.apps_signature = None
        self.apps_rest = None
        self.apps_expanded = False
        self.apps_anim = self.apps_extra = self.apps_more = None
        self.drive_rows = {}
        self.drive_health, self.health_busy, self.health_stamp = {}, False, 0.0
        self.health_ready.connect(self.on_drive_health)
        self.uninstalling = set()
        self.uninstall_buttons = {}
        self.install_seen = self.install_last = install_stamp()
        self.install_timer = QTimer(self)
        self.install_timer.timeout.connect(self.check_installs)
        self.install_timer.start(2000)
        self.uninstall_done.connect(self.on_uninstall_done)
        self.app_removed.connect(self.on_app_removed)
        self.apps_sized.connect(self.on_apps_sized)
        self.drives_ready.connect(self.show_drives)
        self.show_drives(windows_drives())
        return page

    def refresh_drives(self):
        self.show_drives(windows_drives())

    def check_installs(self):
        """Rescan the app list once something was installed or removed outside the app."""
        if self.stack.currentIndex() != STORAGE or self.isMinimized() or self.uninstalling:
            return
        now = install_stamp()
        settled, self.install_last = now == self.install_last, now
        if not settled or now == self.install_seen:  # wait until the installer stops writing
            return
        self.install_seen = now
        SIZE_CACHE.clear()  # a size measured mid-install would be too small
        self.apps_done = False
        self.refresh_drives()

    def set_uninstall_busy(self, btn, busy):
        if busy:
            btn.show_progress(None)
        else:
            btn.end_progress(False)
        btn.lifted = busy
        btn.setText("Removing" if busy else "Uninstall")

    def manage_drive(self, root):
        """Open Windows' own storage settings. Windows has no link to one drive's page, so the system drive
        goes to Storage (which breaks C: down) and other drives to Disks & volumes (Windows 11), where each
        drive is a click away; older builds without that page get Storage."""
        system = os.environ.get("SystemDrive", "C:").upper()
        page = "storagesense"
        if root[:2].upper() != system and sys.getwindowsversion().build >= 22000:
            page = "disksandvolumes"
        try:
            os.startfile(f"ms-settings:{page}")
        except OSError:
            pass

    def uninstall_app(self, app, btn):
        if app["uri"]:
            os.startfile(app["uri"])
            return
        key = apps.norm(app["name"])
        if key in self.uninstalling:
            return
        if btn.text() != "Confirm":
            btn.setText("Confirm")

            def reset():
                if isValid(btn) and btn.text() == "Confirm":
                    btn.setText("Uninstall")
            QTimer.singleShot(3000, reset)
            return
        args, shell = uninstall_command(app)
        try:
            proc = subprocess.Popen(args, shell=shell)
        except OSError:
            btn.setText("Uninstall")
            return
        self.uninstalling.add(key)
        self.set_uninstall_busy(btn, True)
        threading.Thread(target=self.watch_uninstall, args=(app, proc), daemon=True).start()

    def watch_uninstall(self, app, proc):
        key = apps.norm(app["name"])
        started = time.time()
        exited = None
        while True:
            time.sleep(1.5)
            try:
                present = any(apps.norm(n) == key for n in apps.uninstall_names())
            except Exception:
                present = True
            if not present:
                self.app_removed.emit(app["name"])
                return
            now = time.time()
            if proc.poll() in (1223, 1602):  # cancelled by the user
                break
            if proc.poll() is not None:
                exited = exited or now
                if now - exited > 90:
                    break
            elif now - started > 1800:
                break
        self.uninstall_done.emit(app["name"], "Uninstall")

    def on_app_removed(self, name):
        """Fill the bar to the end, then drop the row."""
        btn = self.uninstall_buttons.get(apps.norm(name))
        if btn is None or not isValid(btn):
            self.drop_app(name)
            return
        btn.show_progress(1.0)
        btn.end_progress(True)
        QTimer.singleShot(700, lambda: self.drop_app(name))

    def drop_app(self, name):
        key = apps.norm(name)
        self.uninstalling.discard(key)
        for root in list(self.storage_apps):
            self.storage_apps[root] = [a for a in self.storage_apps[root] if apps.norm(a["name"]) != key]
        self.apps_flat = [a for items in self.storage_apps.values() for a in items]
        self.apps_signature = tuple(sorted((a["name"], a["size"]) for a in self.apps_flat))
        self.render_apps()

    def on_uninstall_done(self, name, text):
        key = apps.norm(name)
        self.uninstalling.discard(key)
        btn = self.uninstall_buttons.get(key)
        if btn is not None and isValid(btn):
            self.set_uninstall_busy(btn, False)

    def app_row(self, app, top):
        kind = "Store app" if app["uwp"] else ("Game" if app["game"] else "App")
        loc = app["location"]
        openable = bool(loc) and os.path.isdir(loc)
        details = [html.escape(app["publisher"] or "Unknown publisher")]
        if loc and not openable:
            details.append(html.escape(loc))
        row = Row(app["name"], " · ".join(details))
        row.sub.setWordWrap(True)
        row.sub.setTextFormat(Qt.RichText)
        row.text_col.setSpacing(6)
        if openable:
            link = PathChip(loc)
            link.clicked.connect(lambda path=loc: os.startfile(path))
            row.text_col.addWidget(link, 0, Qt.AlignLeft)
            row.chip = link
        row.add_badge(PillLabel(kind, (160, 160, 166), (190, 190, 196)))
        row.title_label.setWordWrap(False)
        row.title_label.setMinimumWidth(60)
        row.text_col.setContentsMargins(0, 0, 0, 0)
        row.title_row.setContentsMargins(0, 0, 0, 0)
        row.sub.setContentsMargins(0, 0, 0, 0)
        row.sub.setIndent(0)
        bar = Bar()
        bar.setFixedHeight(8)
        bar.setFixedWidth(140)
        bar.track_color = BAR_TRACK_COLOR
        bar.set_value(0.0)
        bar.set_segments([(max(app["size"] / top, 0.03), "#ffffff")])
        sz = QLabel(apps.human(app["size"]))
        sz.setStyleSheet("font-size: 15px;")
        sz.setFixedWidth(70)
        sz.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        u = Button("Uninstall")
        u.setCursor(Qt.PointingHandCursor)
        u.setFixedWidth(ROW_ACTION_BUTTON_WIDTH)
        u.clicked.connect(lambda _=False, a=app, b=u: self.uninstall_app(a, b))
        key = apps.norm(app["name"])
        self.uninstall_buttons[key] = u
        if key in self.uninstalling:  # the list was rebuilt mid-uninstall
            self.set_uninstall_busy(u, True)
        row.right.addWidget(bar)
        row.right.addWidget(sz)
        row.right.addSpacing(14)
        row.right.addWidget(u)
        return row

    def update_drive_filter(self, items):
        """Keep the drive filter in step with the drives that exist, remembering the current pick."""
        self.drive_filter.blockSignals(True)
        self.drive_filter.clear()
        self.drive_filter.addItem("All drives", "")
        for root, label, _free, total, _kind in items:
            tail = f" ({root[:2]}) - {apps.human(total)}"
            self.drive_filter.addItem(f"{label}{tail}", root)
            self.drive_filter.setItemData(self.drive_filter.count() - 1, tail, COMBO_TAIL_ROLE)
        idx = self.drive_filter.findData(self.apps_drive)
        if idx < 0:
            idx, self.apps_drive = 0, ""
        self.drive_filter.setCurrentIndex(idx)
        self.drive_filter.blockSignals(False)
        self.drive_filter.setVisible(True)

    def on_apps_filter(self, _=None):
        self.apps_drive = self.drive_filter.currentData() or ""
        self.render_apps()

    def render_apps(self):
        if self.apps_anim is not None:
            self.apps_anim.stop()
            self.apps_anim = None
        self.apps_extra = self.apps_more = None
        self.apps_rest = None
        while self.apps_box.count():
            item = self.apps_box.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        biggest_first = self.sort_filter.currentData() is not False
        everything = sorted((a for root, items in self.storage_apps.items()
                             if not self.apps_drive or root == self.apps_drive for a in items),
                            key=lambda a: a["size"], reverse=biggest_first)[:60]
        if not everything:
            hint = QLabel("No apps found.")
            hint.setObjectName("muted")
            hint.setContentsMargins(16, 0, 16, 0)
            self.apps_box.addWidget(hint)
            return
        top = max(a["size"] for a in everything) or 1
        rows = []
        for app in everything[:8]:
            rows.append(self.app_row(app, top))
            self.apps_box.addWidget(rows[-1])
        self.equalize_chips(rows)
        if len(everything) > 8:
            extra = QWidget()
            lay = QVBoxLayout(extra)
            lay.setContentsMargins(0, 0, 0, 0)
            lay.setSpacing(2)
            self.apps_rest = (everything[8:], top, rows, lay)
            extra.setVisible(self.apps_expanded)
            self.apps_extra = extra
            if self.apps_expanded:
                self.fill_rest()
            self.apps_box.addWidget(extra)
            more = Button("Show less" if self.apps_expanded else "Show more")
            more.setFixedWidth(ROW_ACTION_BUTTON_WIDTH)
            more.clicked.connect(self.toggle_apps)
            self.apps_more = more
            holder = QHBoxLayout()
            holder.setContentsMargins(0, 8, 16, 0)
            holder.addStretch()
            holder.addWidget(more)
            wrap = QWidget()
            wrap.setLayout(holder)
            self.apps_box.addWidget(wrap)

    def equalize_chips(self, rows):
        """Every path chip the same width: the longest full path. A row only cuts it when it has no room."""
        chips = [r.chip for r in rows if hasattr(r, "chip")]
        if chips:
            width = max(c.natural_width() for c in chips)
            for c in chips:
                c.set_wanted_width(width)

    def fill_rest(self):
        rest = self.apps_rest
        if not rest:
            return
        remaining, top, rows, lay = rest
        self.apps_rest = None
        for app in remaining:
            rows.append(self.app_row(app, top))
            lay.addWidget(rows[-1])
        self.equalize_chips(rows)
        extra = self.apps_extra
        QTimer.singleShot(0, lambda: isValid(extra) and [w.ensurePolished() for w in extra.findChildren(QWidget)])

    def toggle_apps(self):
        extra = self.apps_extra
        if extra is None:
            return
        self.apps_expanded = expanding = not self.apps_expanded
        if expanding:
            self.fill_rest()
        self.apps_more.setText("Show less" if expanding else "Show more")
        if self.apps_anim is not None:
            self.apps_anim.stop()
            self.apps_anim.deleteLater()
        fx = extra.graphicsEffect()
        if fx is None:
            fx = QGraphicsOpacityEffect(extra)
            fx.setOpacity(1.0 if extra.isVisible() else 0.0)
            extra.setGraphicsEffect(fx)
        if expanding:
            extra.show()
        anim = QPropertyAnimation(fx, b"opacity", self)
        anim.setDuration(240 if expanding else 150)
        anim.setStartValue(fx.opacity())
        anim.setEndValue(1.0 if expanding else 0.0)
        anim.setEasingCurve(QEasingCurve.OutCubic)

        def done():
            self.apps_anim = None
            if isValid(extra):
                extra.setGraphicsEffect(None)
                extra.setVisible(expanding)
        anim.finished.connect(done)
        self.apps_anim = anim
        anim.start()

    def show_drives(self, items):
        roots = [i[0] for i in items]
        changed = roots != list(self.drive_rows)
        if changed:
            while self.drive_box.count():
                w = self.drive_box.takeAt(0).widget()
                if w:
                    w.deleteLater()
            self.drive_rows = {}
            for root, label, free, total, kind in items:
                row = Row(f"{label} ({root[:2]})", kind)
                row.text_col.setSpacing(3)
                row.sub.setWordWrap(False)
                row.sub.setTextFormat(Qt.PlainText)
                row.sub.setStyleSheet("color: #b4b4b9; font-size: 13px;")
                bar = Bar()
                bar.setFixedHeight(10)
                bar.setFixedWidth(320)
                bar.track_color = BAR_TRACK_COLOR
                usage = QLabel("")
                usage.setObjectName("muted")
                usage.setStyleSheet("font-size: 14px;")
                meter = QWidget()
                meter_lay = QVBoxLayout(meter)
                meter_lay.setContentsMargins(0, 4, 0, 0)
                meter_lay.setSpacing(6)
                meter_lay.addWidget(bar)
                meter_lay.addWidget(usage)
                row.text_col.addWidget(meter, 0, Qt.AlignLeft)
                row.right.setSpacing(12)
                manage = Button("Manage")
                manage.setCursor(Qt.PointingHandCursor)
                manage.setFixedWidth(ROW_ACTION_BUTTON_WIDTH)
                manage.clicked.connect(lambda _=False, r=root: self.manage_drive(r))
                row.right.addWidget(manage)
                self.drive_box.addWidget(row)
                self.drive_rows[root] = {"row": row, "bar": bar, "usage": usage, "kind": kind, "usage_base": ""}
        for root, label, free, total, kind in items:
            info = self.drive_rows[root]
            info["kind"] = kind
            used = max(0, total - free)
            info["usage_base"] = f"{drive_size(used, total)} used of {drive_size(total)}"
            info["bar"].setToolTip(f"{round(used / total * 100)}% used")
            info["bar"].set_value(total_fraction(total, free))
        self.apply_drive_health()
        self.load_drive_health()
        if changed:
            self.update_drive_filter(items)
        self.apps_gen += 1
        if self.apps_done and time.time() - self.apps_stamp < 600:
            self.on_apps_sized(self.apps_gen, group_apps(roots, self.apps_flat), True)
            return
        threading.Thread(target=self.load_apps, args=(self.apps_gen, roots), daemon=True).start()

    def apply_drive_health(self):
        for root, info in self.drive_rows.items():
            parts, usage = [info["kind"]], info["usage_base"]
            text, life, warn, tip = health_summary(self.drive_health[root]) if root in self.drive_health else ("", "", False, "")
            if text:
                parts.append(text)
            if life:
                usage = f"{usage} {life}"
            sub, label = info["row"].sub, info["usage"]
            sub.setText("  ·  ".join(parts))
            label.setText(usage)
            sub.setToolTip(tip)
            label.setToolTip(tip)
            sub.setStyleSheet(f"color: {'#e09e38' if warn else '#b4b4b9'}; font-size: 13px;")
            label.setStyleSheet("font-size: 14px;" + (" color: #e09e38;" if warn else ""))

    def load_drive_health(self):
        if self.health_busy or time.time() - self.health_stamp < 120:
            return
        self.health_busy = True
        roots = list(self.drive_rows)

        def work():
            try:
                data = disk_health(roots)
            except Exception:
                data = {}
            self.health_ready.emit(data)
        threading.Thread(target=work, daemon=True).start()

    def on_drive_health(self, data):
        self.health_busy = False
        self.health_stamp = time.time()
        if data:
            self.drive_health = data
            self.apply_drive_health()

    def load_apps(self, gen, roots):
        found = collect_apps()
        known = [a for a in found if a["size"] >= APP_MIN_SIZE]
        pending = [a for a in found if a["size"] < APP_MIN_SIZE]
        self.apps_sized.emit(gen, group_apps(roots, known), not pending)
        measured = []
        for app in pending:
            if gen != self.apps_gen:
                return
            size = max(app["size"], folder_size(app["location"]))
            if size >= APP_MIN_SIZE:
                measured.append({**app, "size": size})
        everything = known + measured
        if pending:
            self.apps_sized.emit(gen, group_apps(roots, everything), True)
        cache = load_publishers()
        todo = sorted((a for a in everything if a.get("appid") and a["appid"] not in cache),
                      key=lambda a: a["size"], reverse=True)[:60]
        changed = False
        for app in todo:
            try:
                name = fetch_steam_publisher(app["appid"])
            except Exception:
                name = None
            if name is None:
                continue
            cache[app["appid"]] = name
            if name:
                app["publisher"] = name
                changed = True
            time.sleep(0.25)
        if todo:
            save_publishers(cache)
        if changed and gen == self.apps_gen:
            self.apps_sized.emit(gen, group_apps(roots, everything), True)

    def on_apps_sized(self, gen, grouped, final):
        if gen != self.apps_gen or (not final and self.apps_signature is not None):
            return  # on a rescan, wait for the full result so rows don't blink out and back
        self.apps_done = final
        self.apps_flat = [a for apps_here in grouped.values() for a in apps_here]
        self.apps_stamp = time.time()
        signature = tuple(sorted((a["name"], a["size"]) for a in self.apps_flat))
        self.storage_apps = grouped
        if signature == self.apps_signature:
            return
        self.apps_signature = signature
        self.render_apps()

    def show_path(self, path, is_dir):
        if is_dir:
            os.startfile(path)
        else:
            subprocess.Popen(["explorer", "/select,", os.path.normpath(path)])

    def app_actions(self, pkg_id):
        def dl(job):
            try:
                result = apps.download(pkg_id, self.cfg.download_dir, job)
                path = fix_extension(job.path)
                if path != job.path:
                    job.update(path=path)
                return result
            finally:  # also after a cancel or failure, so a removed partial file disappears too
                refresh_shell(self.cfg.download_dir, job.path)
        return [("Download", "Download", "download", dl)]

    def detect_vcredists(self, row):
        """Background check: Repair when every runtime in apps.VCREDISTS is installed, otherwise Install."""
        try:
            complete = apps.vcredists_complete()
        except Exception:
            return
        label = "Repair" if complete else "Install"
        row.label_ready.emit(0, label, "Repair" if complete else "Installed")

    def build_apps(self):
        page = Page("Applications")
        page.col.setContentsMargins(0, 34 + (TITLEBAR_H - 16 if CUSTOM_TITLEBAR else 0), 0, 120)
        page.col.addSpacing(16)
        self.order_filter = SegmentedFilter([("Item Type", "type"), ("A-Z", "az")], SearchDock.H, text_pad=36, radius=18, flat=True)
        self.apps_page = page
        self.order_pending = "type"
        self.order_filter.activated.connect(lambda i: self.select_apps_order(self.order_filter.options[i][1]))
        self.search_box = QLineEdit()
        self.search_box.setObjectName("search")
        self.search_box.setPlaceholderText("Search apps")
        self.search_box.textChanged.connect(self.filter_apps)
        self.app_groups = []
        self.no_match = QLabel("No matching apps.")
        self.no_match.setObjectName("section")
        self.no_match.hide()

        runtime = ActionRow(
            "C++ Redistributables", "Install missing and repair existing 2005 - 2022 (x86 + x64)",
            [("Install", "Installed", "install", apps.vcredists)], self,
            "kernel.vcredist", "microsoft.com")
        runtime.on_finish = lambda row: threading.Thread(target=self.detect_vcredists, args=(row,), daemon=True).start()
        threading.Thread(target=self.detect_vcredists, args=(runtime,), daemon=True).start()
        rbox = QWidget()
        rl = QVBoxLayout(rbox)
        rl.setContentsMargins(0, 0, 0, 0)
        rl.setSpacing(2)
        rl.addSpacing(26)
        rs = QLabel("Runtimes")
        rs.setObjectName("section")
        rl.addWidget(rs)
        rl.addSpacing(6)
        rl.addWidget(runtime)
        page.col.addWidget(rbox)
        self.apps_list = QWidget()
        self.apps_list_layout = QVBoxLayout(self.apps_list)
        self.apps_list_layout.setContentsMargins(0, 2, 0, 0)
        self.apps_list_layout.setSpacing(2)
        page.col.addWidget(self.apps_list)
        self.order_overlay = FadeOverlay(page.viewport())
        self.runtime_group = (rbox, [("c++ redistributables visual runtime vcredist", runtime)])
        self.app_groups.append(self.runtime_group)

        def section_header(text):
            header = QWidget(self.apps_list)
            hl = QVBoxLayout(header)
            hl.setContentsMargins(0, 24, 0, 6)
            label = QLabel(text)
            label.setObjectName("section")
            hl.addWidget(label)
            return header

        self.cat_groups = []
        for cat in dict.fromkeys(c[0] for c in apps.CATALOG):
            header = section_header(cat)
            self.apps_list_layout.addWidget(header)
            items = []
            for _, name, pkg, domain in sorted((c for c in apps.CATALOG if c[0] == cat), key=lambda c: c[1].lower()):
                row = ActionRow(name, "", self.app_actions(pkg), self, pkg, domain)
                self.info_rows[pkg] = row
                cached = self.info_cache.get(pkg)
                if isinstance(cached, list) and len(cached) == 3 and cached[0]:
                    row.set_info(*cached)
                self.info_deferred.append(pkg)
                self.info_stamp = time.time()
                self.apps_list_layout.addWidget(row)
                items.append((f"{cat} {name} {pkg}".lower(), row, name))
            self.app_groups.append((header, [(hay, row) for hay, row, _ in items]))
            self.cat_groups.append((header, items))
        self.az_header = section_header("All apps")
        self.az_header.hide()
        page.col.addWidget(self.no_match)
        page.col.addStretch()
        host = ApplicationsHost(page, self.search_box, self.order_filter)
        self.apps_host = host
        return host

    def select_apps_order(self, mode):
        self.order_pending = mode
        self.apps_host.dock.hold_backdrop(480)
        self.switch_apps_order()

    def switch_apps_order(self):
        """Snapshot what is on screen (a running fade included, so quick switches blend from where they are),
        rearrange the list underneath, then fade the snapshot away. Each frame is a single pixmap draw."""
        if self.order_pending == getattr(self, "apps_order", "type"):
            return
        self.order_overlay.snapshot()
        self.apply_apps_order()
        self.order_overlay.play()

    def apply_apps_order(self):
        self.apps_page.setUpdatesEnabled(False)
        try:
            self.set_apps_order(self.order_pending)
        finally:
            self.apps_page.setUpdatesEnabled(True)

    def set_apps_order(self, mode):
        """mode: "type" (grouped by category) or "az" (one list, sorted by name). Only the layout's order changes:
        every row keeps its parent, so nothing is re-polished by the stylesheet and the switch stays cheap."""
        if mode == getattr(self, "apps_order", "type"):
            return
        self.apps_order = mode
        lay = self.apps_list_layout
        while lay.count():
            lay.takeAt(0)
        if mode == "az":
            everything = sorted((item for _, items in self.cat_groups for item in items), key=lambda it: it[2].lower())
            for header, _ in self.cat_groups:
                header.hide()
            lay.addWidget(self.az_header)
            self.az_header.show()
            for _, row, _ in everything:
                lay.addWidget(row)
            self.app_groups = [self.runtime_group, (self.az_header, [(hay, row) for hay, row, _ in everything])]
        else:
            self.az_header.hide()
            self.app_groups = [self.runtime_group]
            for header, items in self.cat_groups:
                lay.addWidget(header)
                header.show()
                for _, row, _ in items:
                    lay.addWidget(row)
                self.app_groups.append((header, [(hay, row) for hay, row, _ in items]))
        self.filter_apps(self.search_box.text())

    def filter_apps(self, text):
        q = text.strip().lower()
        shown = 0
        for box, entries in self.app_groups:
            vis = 0
            for hay, row in entries:
                m = all(w in hay for w in q.split())
                row.setVisible(m)
                vis += m
            box.setVisible(vis > 0)
            shown += vis
        self.no_match.setVisible(bool(q) and shown == 0)

    def build_specs(self):
        page = Page("Specifications")
        self.add_monitor(page)

        page.col.addSpacing(26)
        header = QHBoxLayout()
        header.setContentsMargins(0, 0, 16, 0)
        label = QLabel("Hardware")
        label.setObjectName("section")
        header.addWidget(label)
        header.addStretch()
        self.copy_specs_btn = Button("Copy all")
        self.copy_specs_btn.setFixedWidth(96)
        self.copy_specs_btn.setEnabled(False)
        self.copy_specs_btn.clicked.connect(self.copy_all_specs)
        header.addWidget(self.copy_specs_btn)
        page.col.addLayout(header)
        page.col.addSpacing(8)

        self.spec_rows = []
        self.spec_text = ""
        self.spec_placeholder = QLabel("Detecting your hardware...")
        self.spec_placeholder.setObjectName("muted")
        self.spec_placeholder.setContentsMargins(16, 0, 16, 0)
        page.col.addWidget(self.spec_placeholder)
        self.spec_box = QVBoxLayout()
        self.spec_box.setSpacing(2)
        page.col.addLayout(self.spec_box)
        self.update_row = None
        page.col.addStretch()
        self.specs_ready.connect(self.show_specs)
        self.updates_ready.connect(self.show_updates)

        def work():
            try:
                pairs, windows = specs.collect()
            except Exception as ex:
                self.specs_ready.emit([("Error", f"Could not detect specs ({ex})")], "")
                return
            self.specs_ready.emit(pairs, windows)
            self.updates_ready.emit(specs.check_updates())
        self.specs_scan = work
        QTimer.singleShot(20000, self.start_specs_scan)
        return page

    def show_specs(self, pairs, windows):
        self.spec_placeholder.hide()
        lines = []
        merged, i = [], 0
        while i < len(pairs):
            key, value = pairs[i]
            if i + 1 < len(pairs) and pairs[i + 1][0] in ("Cores", f"{key} cores", f"{key} driver"):
                value = f"{value} · {pairs[i + 1][1]}"
                i += 1
            merged.append((key, value))
            i += 1
        for key, value in merged:
            row = SpecRow(key, value)
            self.spec_box.addWidget(row)
            lines.append(f"{key}: " + value.replace("\n", "\n    "))
        if windows:
            button = Button("Windows Update")
            button.setFixedWidth(140)
            button.clicked.connect(lambda: os.startfile("ms-settings:windowsupdate"))
            self.spec_box.addWidget(SpecRow("Windows version", windows))
            self.update_row = SpecRow("Windows Update", "Checking for updates…", button, copyable=False)
            self.spec_box.addWidget(self.update_row)
            lines.append(f"Windows version: {windows}")
        self.spec_text = "\n".join(lines)
        self.copy_specs_btn.setEnabled(bool(lines))

    def show_updates(self, result):
        row = self.update_row
        if row is None:
            return
        if result is None:
            status = "Could not check for updates · open Windows Update to check manually"
        else:
            count, titles, optional = result
            plain = []
            rich = []
            if count == 0:
                plain.append("Windows is up to date")
                rich.append("Windows is up to date")
            else:
                noun = "update" if count == 1 else "updates"
                plain.append(f"{count} {noun} available")
                rich.append(f"{count} {noun} available")
                if titles:
                    detail = titles[0] + (f" and {count - 1} more" if count > 1 else "")
                    plain.append(detail)
                    rich.append(f'<span style="color:#8a8a90; font-size:13px;">{html.escape(detail)}</span>')
            if optional:
                noun = "optional update" if optional == 1 else "optional updates"
                detail = f"{optional} {noun} (e.g. drivers) under Windows Update > Advanced options > Optional updates"
                plain.append(detail)
                rich.append(f'<span style="color:#8a8a90; font-size:13px;">{html.escape(detail)}</span>')
            row.set_value("<br>".join(rich), "\n".join(plain))
            row.set_attention(count > 0)
            return
        row.set_value(status)
        row.set_attention(result is not None and result[0] > 0)

    def copy_all_specs(self):
        QApplication.clipboard().setText(self.spec_text)
        self.copy_specs_btn.setText("Copied")
        QTimer.singleShot(1200, lambda: self.copy_specs_btn.setText("Copy all"))

    def build_activity(self):
        page = QWidget()
        pl = QVBoxLayout(page)
        pl.setContentsMargins(20, 34 + (TITLEBAR_H - 16 if CUSTOM_TITLEBAR else 0), 20, 28)
        t = QLabel("Activity")
        t.setObjectName("title")
        pl.addWidget(t)
        pl.addSpacing(16)
        self.log = LogView()
        self.log.setReadOnly(True)
        self.log.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.log.viewport().setAutoFillBackground(False)
        SmoothScroller(self.log)
        self.log_bar = IOSScrollBar(self.log, top=10, bottom=10)
        pl.addWidget(self.log, 1)
        buttons = QHBoxLayout()
        buttons.setContentsMargins(0, 12, 0, 0)
        buttons.setSpacing(8)
        buttons.addWidget(self.log.copy_btn)
        buttons.addWidget(self.log.clear_btn)
        buttons.addStretch(1)
        pl.addLayout(buttons)
        return page

    def add_monitor(self, page):
        page.col.addSpacing(26)
        head = QHBoxLayout()
        head.setContentsMargins(12, 0, 16, 0)
        self.monitor_status = StatusPill("Starting hardware sensors…")
        head.addWidget(self.monitor_status)
        head.addStretch()
        page.col.addLayout(head)
        page.col.addSpacing(8)

        self.monitor_cards = {}
        groups = (
            ("CPU", (
                ("cpu_package", "CPU package temperature"),
                ("cpu_hottest", "CPU core (Hottest)"),
                ("cpu_temperature", "CPU core Average"),
                ("cpu_clock", "CPU clock (avg / max)"),
                ("cpu_power", "CPU package power"),
                ("cpu_voltage", "CPU core voltage"),
            )),
            ("GPU", (
                ("gpu_temperature", "GPU core temperature"),
                ("gpu_hotspot", "GPU core (Hottest)"),
                ("gpu_memory_junction", "VRAM (Hottest)"),
                ("gpu_clock", "GPU clock"),
                ("gpu_memory", "GPU memory clock"),
                ("gpu_load", "GPU load"),
                ("gpu_vram", "VRAM usage"),
                ("gpu_power", "GPU board power"),
                ("gpu_voltage", "GPU core voltage"),
                ("gpu_fan", "GPU fan speed"),
            )),
            ("Memory", (
                ("ram", "Memory usage"),
                ("ram_available", "Available memory"),
                ("ram_committed", "Committed memory"),
                ("ram_cached", "Cached memory"),
            )),
            ("System", (
                ("cpu_utilization", "CPU utilization"),
                ("processes", "Processes"),
                ("threads", "Threads"),
                ("handles", "Handles"),
                ("uptime", "Uptime"),
            )),
        )
        for group, items in groups:
            label = page.section(group)
            grid = FlowGrid(min_width=270, spacing=10)
            grid.setContentsMargins(13, 0, 16, 0)
            for key, title in items:
                card = MetricCard(title)
                if key in METRIC_TIPS:
                    card.setToolTip(METRIC_TIPS[key])
                self.monitor_cards[key] = card
                grid.addWidget(card)
            page.col.addLayout(grid)
            if group == "CPU":
                self.core_temperature_section = page.section("CPU core temperatures")
                self.core_temperature_hint = QLabel("Per-core temperatures are hidden in average mode.")
                self.core_temperature_hint.setObjectName("muted")
                self.core_temperature_hint.setContentsMargins(16, 0, 16, 8)
                page.col.addWidget(self.core_temperature_hint)
                self.core_temperature_box = QWidget()
                self.core_temperature_grid = FlowGrid(self.core_temperature_box, min_width=270, spacing=10)
                self.core_temperature_grid.setContentsMargins(13, 0, 16, 0)
                page.col.addWidget(self.core_temperature_box)

        per_core = self.cfg.cpu_temp_mode == "per_core"
        self.core_temperature_section.setVisible(per_core)
        self.core_temperature_hint.setVisible(per_core)
        self.core_temperature_box.setVisible(per_core)
        self.monitor_cards["cpu_temperature"].setVisible(not per_core)

        self.core_temperature_cards = []
        self.monitor_process = None
        self.monitor_thread = None
        self.monitor_lock = threading.Lock()
        self.monitor_started = False
        self.monitor_stop = threading.Event()
        self.monitor_sample.connect(self.update_monitor)
        self.monitor_error.connect(self.show_monitor_error)
        self.monitor_finished.connect(self.monitor_helper_finished)

    def monitor_helper_path(self):
        base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
        candidates = [
            os.path.join(base, "monitor-helper", "kernel-monitor.exe"),
            os.path.join(base, "monitor-helper", "out", "kernel-monitor.exe"),
        ]
        if not getattr(sys, "frozen", False):
            candidates.append(os.path.join(os.environ.get("TEMP", ""), "kernel-monitor-build", "kernel-monitor.exe"))
        return next((path for path in candidates if os.path.isfile(path)), None)

    def start_monitor(self):
        if self.monitor_started:
            return
        path = self.monitor_helper_path()
        if not path:
            self.monitor_status.setText(
                "Hardware sensor helper is unavailable. Rebuild the app to include the monitor.")
            return
        self.monitor_started = True
        self.monitor_stop.clear()
        self.monitor_status.setText("Starting hardware sensors…")
        self.monitor_thread = threading.Thread(
            target=self.run_monitor_helper, args=(path,), name="kernel-monitor", daemon=True)
        self.monitor_thread.start()

    def run_monitor_helper(self, path):
        process = None
        exit_code = -1
        details = ""
        try:
            process = subprocess.Popen(
                [path], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                text=True, encoding="utf-8", errors="replace", bufsize=1,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            with self.monitor_lock:
                self.monitor_process = process
            for raw in process.stdout:
                if self.monitor_stop.is_set():
                    break
                if not raw.strip():
                    continue
                try:
                    data = json.loads(raw)
                except json.JSONDecodeError as ex:
                    self.monitor_error.emit(f"Sensor helper returned invalid data: {ex}")
                    continue
                if not isinstance(data, dict):
                    self.monitor_error.emit(
                        "Sensor helper returned an unexpected data format.")
                    continue
                self.monitor_sample.emit(data)
            if self.monitor_stop.is_set() and process.poll() is None:
                process.stdin.close()
            try:
                exit_code = process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                process.terminate()
                exit_code = process.wait(timeout=2)
            details = process.stderr.read().strip()
        except OSError as ex:
            details = str(ex)
            self.monitor_error.emit(f"Could not start the hardware sensor helper: {ex}")
        finally:
            if process is not None:
                with self.monitor_lock:
                    self.monitor_process = None
                if process.stdout:
                    process.stdout.close()
                if process.stderr:
                    process.stderr.close()
                if process.stdin and not process.stdin.closed:
                    process.stdin.close()
            self.monitor_finished.emit(exit_code, details)

    def update_monitor(self, data):
        self.latest_monitor_data = data
        cards = self.monitor_cards

        def number(key):
            value = data.get(key)
            return value if isinstance(value, (int, float)) and math.isfinite(value) else None

        def show(card, key, fmt):
            value = number(key)
            cards[card].set_value("Unavailable" if value is None else fmt.format(value))

        show("cpu_utilization", "cpuLoadPercent", "{:.0f}%")
        show("cpu_power", "cpuPowerW", "{:.1f} W")
        show("cpu_voltage", "cpuVoltageV", "{:.3f} V")
        show("gpu_memory", "gpuMemoryClockMHz", "{:.0f} MHz")
        show("gpu_clock", "gpuClockMHz", "{:.0f} MHz")
        show("gpu_load", "gpuLoadPercent", "{:.0f}%")
        show("gpu_power", "gpuPowerW", "{:.1f} W")
        show("gpu_voltage", "gpuVoltageV", "{:.3f} V")
        show("gpu_fan", "gpuFanRpm", "{:.0f} RPM")
        clock, clock_max = number("cpuClockMHz"), number("cpuClockMaxMHz")
        if clock is None:
            cards["cpu_clock"].set_value("Unavailable")
        elif clock_max is not None:
            cards["cpu_clock"].set_value(f"{clock:.0f} / {clock_max:.0f} MHz")
        else:
            cards["cpu_clock"].set_value(f"{clock:.0f} MHz")
        self.set_temperature_card(cards["cpu_package"], number("cpuPackageTemperature"))
        self.set_temperature_card(cards["cpu_hottest"], number("cpuHottestCoreTemperature"))
        self.set_temperature_card(cards["gpu_temperature"], number("gpuTemperature"))
        self.set_temperature_card(cards["gpu_hotspot"], number("gpuHotSpotTemperature"))
        self.set_temperature_card(cards["gpu_memory_junction"], number("gpuMemoryJunctionTemperature"))

        vram_used, vram_total = number("gpuMemoryUsedMB"), number("gpuMemoryTotalMB")
        if vram_used is not None and vram_total:
            percent = vram_used * 100 / vram_total
            cards["gpu_vram"].set_value(
                f"{vram_used / 1024:.1f} / {vram_total / 1024:.1f} GB ({percent:.0f}%)")
            cards["gpu_vram"].set_alert(percent >= 90)
        else:
            cards["gpu_vram"].set_value("Unavailable")
            cards["gpu_vram"].set_alert(False)
        cards["ram"].set_value("Unavailable")
        cards["ram"].set_alert(False)
        used, total = number("ramUsedBytes"), number("ramTotalBytes")
        gb = 1024 ** 3
        if used is not None and total:
            percent = used * 100 / total
            cards["ram"].set_value(f"{used / gb:.1f} / {total / gb:.1f} GB ({percent:.0f}%)")
            cards["ram"].set_alert(percent >= 90)
        available, cached = number("ramAvailableBytes"), number("cachedBytes")
        cards["ram_available"].set_value(
            "Unavailable" if available is None else f"{available / gb:.1f} GB")
        cards["ram_cached"].set_value("Unavailable" if cached is None else f"{cached / gb:.1f} GB")
        commit, limit = number("commitTotalBytes"), number("commitLimitBytes")
        if commit is not None and limit:
            percent = commit * 100 / limit
            cards["ram_committed"].set_value(f"{commit / gb:.1f} / {limit / gb:.1f} GB ({percent:.0f}%)")
            cards["ram_committed"].set_alert(percent >= 90)
        else:
            cards["ram_committed"].set_value("Unavailable")
            cards["ram_committed"].set_alert(False)
        for card, key in (("processes", "processCount"), ("threads", "threadCount"),
                          ("handles", "handleCount")):
            count = number(key)
            cards[card].set_value("Unavailable" if count is None else f"{count:,.0f}")
        uptime = number("uptimeSeconds")
        if uptime is None:
            cards["uptime"].set_value("Unavailable")
        else:
            days, rest = divmod(int(uptime), 86400)
            hours, rest = divmod(rest, 3600)
            minutes, seconds = divmod(rest, 60)
            cards["uptime"].set_value(
                f"{days}d {hours}h {minutes}m" if days else f"{hours}h {minutes}m {seconds}s")

        def fill(card, fraction, alert=False):
            cards[card].set_bar(fraction, alert)

        load = number("cpuLoadPercent")
        fill("cpu_utilization", None if load is None else load / 100)
        load = number("gpuLoadPercent")
        fill("gpu_load", None if load is None else load / 100)
        fill("cpu_clock", None if clock is None or not clock_max else clock / clock_max)
        peaks = self.__dict__.setdefault("clock_peak", {})
        for card, key, max_key in (("gpu_clock", "gpuClockMHz", "gpuClockMaxMHz"),
                                   ("gpu_memory", "gpuMemoryClockMHz", "gpuMemoryClockMaxMHz")):
            value, top = number(key), number(max_key)
            if value is not None:
                peaks[key] = max(peaks.get(key, 0.0), value)
                top = top or peaks[key]
            fill(card, None if value is None or not top else value / top)
        percent = vram_used * 100 / vram_total if vram_used is not None and vram_total else None
        fill("gpu_vram", None if percent is None else percent / 100, percent is not None and percent >= 90)
        percent = used * 100 / total if used is not None and total else None
        fill("ram", None if percent is None else percent / 100, percent is not None and percent >= 90)
        fill("ram_available", None if available is None or not total else available / total)
        percent = commit * 100 / limit if commit is not None and limit else None
        fill("ram_committed", None if percent is None else percent / 100, percent is not None and percent >= 90)

        temperatures = data.get("cpuCoreTemperatures")
        if not isinstance(temperatures, list):
            temperatures = []
        temperatures = [value for value in temperatures
                        if isinstance(value, (int, float)) and math.isfinite(value)]
        average_card = self.monitor_cards["cpu_temperature"]
        if self.cfg.cpu_temp_mode == "average":
            average_card.show()
            self.core_temperature_section.hide()
            self.core_temperature_hint.hide()
            self.core_temperature_box.hide()
            if temperatures:
                self.set_temperature_card(average_card, sum(temperatures) / len(temperatures))
            else:
                self.set_temperature_card(average_card, None)
        else:
            average_card.hide()
            self.core_temperature_section.show()
            self.core_temperature_box.show()
            self.core_temperature_hint.setText(
                "Each available CPU core temperature is shown separately."
                if temperatures else "CPU core temperature sensors are unavailable.")
            self.core_temperature_hint.show()
            while len(self.core_temperature_cards) < len(temperatures):
                index = len(self.core_temperature_cards)
                card = MetricCard(f"Core {index + 1}")
                self.core_temperature_grid.addWidget(card)
                self.core_temperature_cards.append(card)
            for index, card in enumerate(self.core_temperature_cards):
                visible = index < len(temperatures)
                card.setVisible(visible)
                if visible:
                    self.set_temperature_card(card, temperatures[index])
        errors = data.get("hardwareErrors")
        if isinstance(errors, list) and errors:
            details = "; ".join(str(error) for error in errors[:3])
            self.monitor_status.setText(f"Live · some sensors unavailable: {details}")
        elif data.get("nvidiaGpuDetected") is False:
            self.monitor_status.setText(
                "NVIDIA GPU sensors not detected · CPU, memory, and process tracking remain active.")
        else:
            status = f"Live · updated {time.strftime('%H:%M:%S')}"
            if data.get("cpuClockMHz") is None:
                status += " · CPU clock unavailable"
            if data.get("cpuTemperatureAvailable") is False:
                if data.get("cpuDetected") is False:
                    status += " · CPU hardware not detected"
                elif data.get("isElevated") is False:
                    status += " · run as administrator for CPU sensor access"
                elif not self.pawnio_installed():
                    status += " · CPU temperature needs the free PawnIO driver (pawnio.eu), which is not installed"
                elif isinstance(data.get("cpuTemperatureSensorCount"), (int, float)) \
                        and data["cpuTemperatureSensorCount"] > 0:
                    status += " · CPU temperature sensors detected but returning no readings"
                else:
                    status += " · CPU temperature sensor unavailable"
            self.monitor_status.setText(status)

    @staticmethod
    def pawnio_installed():
        try:
            import winreg
            winreg.CloseKey(winreg.OpenKey(
                winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\PawnIO",
                0, winreg.KEY_READ | winreg.KEY_WOW64_64KEY))
            return True
        except OSError:
            return False

    @staticmethod
    def set_temperature_card(card, temperature):
        if temperature is None:
            card.set_value("Unavailable")
            card.set_temperature(None)
        else:
            card.set_value(f"{temperature:.0f} °C")
            card.set_temperature(temperature)

    def show_monitor_error(self, message):
        self.monitor_status.setText(message)

    def monitor_helper_finished(self, exit_code, details):
        self.monitor_started = False
        if exit_code == 0:
            return
        message = f"Hardware sensor helper stopped (exit code {exit_code})."
        if details:
            message = f"{message} {details}"
        self.monitor_status.setText(message)

    def build_settings(self):
        page = Page("Settings")
        page.section("Interface")
        smooth = TaskRow("Smooth scrolling", "Eased, inertial mouse-wheel scrolling")
        smooth.toggle.set_quiet(self.cfg.smooth_scroll)
        smooth.toggle.toggled.connect(self.set_smooth)
        self.smooth_toggle = smooth.toggle
        page.add(smooth)
        temp = Row(
            "CPU temperature tracking",
            "Show the average of available CPU core sensors or each core separately")
        self.cpu_temp_combo = FluentCombo()
        self.cpu_temp_combo.addItem("Average of cores", "average")
        self.cpu_temp_combo.addItem("Per core", "per_core")
        self.cpu_temp_combo.setCurrentIndex(self.cpu_temp_combo.findData(self.cfg.cpu_temp_mode))
        self.cpu_temp_combo.currentIndexChanged.connect(lambda: self.set_cpu_temp_mode())
        temp.right.addWidget(self.cpu_temp_combo)
        page.add(temp)
        caption = Row("Window buttons", "Minimize, maximize and close: Windows or macOS style")
        self.caption_combo = FluentCombo()
        self.caption_combo.addItem("Windows", "windows")
        self.caption_combo.addItem("macOS", "mac")
        self.caption_combo.setCurrentIndex(self.caption_combo.findData(self.cfg.caption_style))
        self.caption_combo.currentIndexChanged.connect(lambda: self.set_caption_style())
        caption.right.addWidget(self.caption_combo)
        page.add(caption)
        scale = Row("Interface scale", "Make everything in Kernel larger or smaller")
        self.scale_restart = Button("Restart to apply")
        self.scale_restart.clicked.connect(self.restart_app)
        self.scale_restart.setVisible(abs(self.cfg.ui_scale - UI_SCALE) > 0.001)
        scale.right.addWidget(self.scale_restart)
        self.scale_combo = FluentCombo()
        for value, label in UI_SCALES:
            self.scale_combo.addItem(label, value)
        self.scale_combo.setCurrentIndex(max(0, min(range(len(UI_SCALES)), key=lambda i: abs(UI_SCALES[i][0] - self.cfg.ui_scale))))
        self.scale_combo.currentIndexChanged.connect(lambda: self.set_ui_scale())
        scale.right.addWidget(self.scale_combo)
        page.add(scale)
        page.section("Downloads")
        self.dl_row = Row("Download location", self.cfg.download_dir)
        for text, fn in (("Change", self.pick_dir), ("Open", self.open_dir)):
            b = Button(text)
            b.setFixedWidth(ACTION_W)
            b.clicked.connect(fn)
            self.dl_row.right.addWidget(b)
        page.add(self.dl_row)
        page.section("Feedback")
        self.bug_row = Row("Report a bug", BUG_HINT)
        self.bug_send = Button("Report")
        self.bug_send.setFixedWidth(ACTION_W)
        self.bug_send.clicked.connect(self.send_bug_report)
        self.bug_row.right.addWidget(self.bug_send)
        page.add(self.bug_row)
        self.bug_text = QPlainTextEdit()
        self.bug_text.setObjectName("bugText")
        self.bug_text.setStyleSheet(
            f"QPlainTextEdit#bugText {{ font-family: '{QApplication.font().family()}'; font-size: 15px; "
            f"color: {TEXT}; padding: 12px 15px; }}")
        SquircleOutline(self.bug_text, 14)
        self.bug_text.setPlaceholderText("What happened?")
        self.bug_text.setFixedHeight(120)
        bug_wrap = QWidget()
        bug_lay = QHBoxLayout(bug_wrap)
        bug_lay.setContentsMargins(16, 0, 16, 0)
        bug_lay.addWidget(self.bug_text)
        page.col.addSpacing(12)
        page.add(bug_wrap)
        page.section("About")
        self.update_url = self.update_tag = self.update_file = ""
        self.update_job = None
        self.update_serial, self.update_pending = 0, False
        self.about_row = Row("Kernel", f"Version {VERSION}")
        self.update_note = ""
        self.about_row.sub.setTextFormat(Qt.RichText)
        self.about_row.sub.setTextInteractionFlags(Qt.LinksAccessibleByMouse)
        self.about_row.sub.linkActivated.connect(lambda _: self.open_version_info())
        self.refresh_version_line()
        self.update_installs = bool(getattr(sys, "frozen", False))
        self.update_label = "Update" if self.update_installs else "Download"
        self.update_download = Button(self.update_label)
        self.update_download.clicked.connect(self.on_update_download_clicked)
        self.update_download.hide()
        self.update_button = Button("Check for updates")
        self.update_button.clicked.connect(self.check_for_updates)
        self.update_bar = UpdateBar()
        self.update_bar.hide()
        self.about_row.text_col.addWidget(self.update_bar, 0, Qt.AlignLeft)
        self.about_row.right.addWidget(self.update_download)
        self.about_row.right.addWidget(self.update_button)
        self.update_checked.connect(self.show_update_result)
        page.add(self.about_row)

        page.col.addSpacing(34)
        links = QHBoxLayout()
        links.setContentsMargins(0, 0, 0, 0)
        links.setSpacing(26)
        links.addStretch(1)
        links.addWidget(FooterLink("github", "GitHub", GITHUB_URL))
        links.addWidget(FooterLink("heart", "Sponsors", SPONSORS_URL))
        if DONATE_URL:
            links.addWidget(FooterLink(
                "coffee", "Ko-fi", DONATE_URL,
                "100% optional. Kernel is free and always will be; donations help keep it going."))
        links.addStretch(1)
        page.col.addLayout(links)
        page.col.addStretch()
        return page

    def set_bug_status(self, text, color="", reset_ms=0):
        self.bug_row.sub.setStyleSheet(f"color: {color};" if color else "")
        self.bug_row.sub.setText(text)
        if reset_ms:
            QTimer.singleShot(reset_ms, lambda: self.set_bug_status(BUG_HINT))

    def send_bug_report(self):
        """Open a pre-filled "new issue" page in the browser: no sign-in inside the app, no secret link."""
        import platform
        from urllib.parse import quote
        text = self.bug_text.toPlainText().strip()
        body = (f"{text or 'Describe what happened and what you expected to happen.'}\n\n---\n"
                f"App version: {VERSION}\nWindows: {platform.platform()}\n")
        url = f"{ISSUES_URL}?title={quote('Bug report: ')}&body={quote(body[:5000])}&labels=bug"
        QDesktopServices.openUrl(QUrl(url))
        self.set_bug_status("Opened GitHub in your browser. Sign in there to submit.", "#6ccf6c", 8000)

    def check_for_updates(self):
        if self.update_pending:
            return
        self.update_serial += 1
        serial = self.update_serial
        self.update_pending = True
        self.update_button.setEnabled(False)
        self.update_download.hide()
        self.set_update_status("Checking...")
        try:
            threading.Thread(target=self.fetch_latest_release, args=(serial,), daemon=True).start()
        except Exception:
            self.update_timed_out(serial)
            return
        QTimer.singleShot(25000, lambda: self.update_timed_out(serial))

    UPDATE_HEADERS = {"User-Agent": "Kernel-Updater", "Cache-Control": "no-cache", "Pragma": "no-cache"}

    def latest_from_redirect(self):
        import urllib.request
        from urllib.parse import unquote
        req = urllib.request.Request(
            f"https://github.com/{UPDATE_REPO}/releases/latest?nocache={int(time.time())}",
            method="HEAD", headers=self.UPDATE_HEADERS)
        with apps._open(req, 5) as r:
            final = r.geturl()
        if "/releases/tag/" not in final:
            raise LookupError("none")
        return unquote(final.rsplit("/releases/tag/", 1)[1].split("?")[0])

    def latest_from_api(self):
        import urllib.request
        req = urllib.request.Request(
            f"https://api.github.com/repos/{UPDATE_REPO}/releases?per_page=30",
            headers={**self.UPDATE_HEADERS, "Accept": "application/vnd.github+json"})
        with apps._open(req, 5) as r:
            data = json.loads(r.read().decode("utf-8"))
        releases = [x for x in data if not x.get("draft") and x.get("tag_name")]
        if not releases:
            raise LookupError("none")
        newest = max(releases, key=lambda x: str(x.get("published_at") or x.get("created_at") or ""))
        return str(newest["tag_name"])

    def fetch_latest_release(self, serial):
        tags, error, none = [], "", False
        for _ in range(2):
            for method in (self.latest_from_api, self.latest_from_redirect):
                try:
                    tags.append(method())
                    break
                except LookupError:
                    none = True
                except Exception as ex:
                    error = str(ex) or "failed"
            if tags:
                break
        if tags:
            tag = tags[0]
            self.update_checked.emit(serial, tag, f"https://github.com/{UPDATE_REPO}/releases/tag/{tag}", "")
        else:
            self.update_checked.emit(serial, "", "", "none" if none and not error else (error or "failed"))

    def on_update_download_clicked(self):
        if not self.update_installs and self.update_file and os.path.isfile(self.update_file):
            subprocess.Popen(["explorer", "/select,", os.path.normpath(self.update_file)])
            return
        self.download_update()

    def update_kind(self):
        """"setup" for an installed copy (it has an uninstaller beside it), "portable" for the single-file exe."""
        if self.update_installs and not os.path.isfile(os.path.join(os.path.dirname(sys.executable), "unins000.exe")):
            return "portable"
        return "setup"

    @staticmethod
    def update_version(tag):
        match = re.fullmatch(r"[vV]?(\d+(?:\.\d+){1,3})", str(tag or "").strip())
        return tuple(int(x) for x in match.group(1).split(".")) if match else None

    def resolve_update_asset(self, tag):
        """(url, file name, size, sha256 digest) of the release file that matches this copy of the app."""
        import urllib.request
        from urllib.parse import quote
        kind = self.update_kind()
        name = f"Kernel-{'Portable' if kind == 'portable' else 'Setup'}-{tag.lstrip('vV')}.exe"
        prefix = f"https://github.com/{UPDATE_REPO}/releases/download/"
        guess = (f"{prefix}{quote(tag)}/{name}", name, 0, "")
        try:
            req = urllib.request.Request(
                f"https://api.github.com/repos/{UPDATE_REPO}/releases/tags/{quote(tag)}",
                headers={**self.UPDATE_HEADERS, "Accept": "application/vnd.github+json"})
            with apps._open(req, 8) as r:
                data = json.loads(r.read().decode("utf-8"))
            exes = [a for a in data.get("assets", [])
                    if str(a.get("name", "")).lower().endswith(".exe")
                    and str(a.get("browser_download_url") or "").startswith(prefix)]
            exes.sort(key=lambda a: kind not in str(a.get("name", "")).lower())
            if exes:
                a = exes[0]
                return a["browser_download_url"], apps.safe_name(a["name"]), int(a.get("size") or 0), str(a.get("digest") or "")
        except Exception:
            pass
        return guess

    def download_update(self):
        tag = self.update_tag
        if not tag:
            return

        def work(job):
            import urllib.request
            url, name, total, digest = self.resolve_update_asset(tag)
            expected = digest.lower().split(":", 1)[1] if digest.lower().startswith("sha256:") else ""
            folder = apps.secure_dir("updates") if self.update_installs else self.cfg.download_dir
            os.makedirs(folder, exist_ok=True)
            if self.update_installs:
                for old in os.listdir(folder):
                    try:
                        os.remove(os.path.join(folder, old))
                    except OSError:
                        pass
            dest = os.path.join(folder, name)
            part = dest + ".part"
            req = urllib.request.Request(url, headers={"User-Agent": "Kernel-Updater"})
            got = 0
            sha = hashlib.sha256()
            with apps._open(req, 30) as r, open(part, "wb") as f:
                total = int(r.headers.get("Content-Length") or total or 0)
                while not job.cancelled:
                    chunk = r.read(262144)
                    if not chunk:
                        break
                    f.write(chunk)
                    sha.update(chunk)
                    got += len(chunk)
                    if total:
                        job.update(progress=got / total, message=f"{apps.human(got)} / {apps.human(total)}")
            if job.cancelled or (total and got < total) or not expected or sha.hexdigest() != expected:
                try:
                    os.remove(part)
                except OSError:
                    pass
                if not job.cancelled and (not expected or sha.hexdigest() != expected):
                    self.logged.emit("Update rejected: the download does not match the checksum GitHub published for it"
                                     if expected else "Update rejected: the release has no published checksum to verify")
                return False
            os.replace(part, dest)
            job.update(path=dest, size=got)
            self.logged.emit(f"Update downloaded to {dest}")
            return True

        job = Job(f"Kernel {tag.lstrip('vV')} update", "download", fn=work)
        job.done_msg = "Downloaded"
        self.update_job = job
        job.changed.connect(self.on_update_job_changed)
        self.update_download.setEnabled(False)
        self.update_bar.set_value(0)
        self.update_bar.setVisible(self.update_installs)
        self.set_update_status("Downloading update...", "#ffb454")
        self.jobs.submit(job, parallel=True)

    def on_update_job_changed(self):
        self.show_update_download(self.update_job)

    def show_update_download(self, job):
        if job.state in ("queued", "running"):
            pct = f" {int(job.progress * 100)}%" if job.progress >= 0 else "..."
            if job.progress >= 0:
                self.update_bar.set_value(job.progress)
            self.set_update_status(f"Downloading update{pct}", "#ffb454")
        elif job.state == "done" and self.update_installs:
            self.update_bar.set_value(1)
            self.apply_update(job.path)
        elif job.state == "done":
            self.update_file = job.path
            self.update_download.setText("Show file")
            self.update_download.setEnabled(True)
            self.set_update_status(f"Update downloaded: {os.path.basename(job.path)}", "#4fd08a")
        else:
            self.update_bar.hide()
            self.update_download.setText(self.update_label)
            self.update_download.setEnabled(True)
            self.set_update_status("Download failed, try again", "#ffb454")

    def apply_update(self, path):
        """Replace the running app with the downloaded one and restart it."""
        flags = 0x00000008 | 0x00000200
        self.set_update_status("Installing update, Kernel will restart", "#4fd08a")
        try:
            if self.update_kind() == "setup":
                subprocess.Popen([path, "/VERYSILENT", "/NORESTART", "/NORESTARTAPPLICATIONS", "/SUPPRESSMSGBOXES"],
                                 creationflags=flags, close_fds=True)
            else:
                exe = sys.executable
                folder = os.path.dirname(exe)
                new_exe = os.path.join(folder, os.path.basename(path))
                old = exe + ".old"
                if os.path.exists(old):
                    os.remove(old)
                os.replace(exe, old)
                try:
                    shutil.move(path, new_exe)
                except Exception:
                    os.replace(old, exe)
                    raise
                subprocess.Popen([new_exe], cwd=folder, creationflags=flags, close_fds=True)
                subprocess.Popen(f'ping -n 8 127.0.0.1 >nul & del /f /q "{old}"', shell=True,
                                 creationflags=flags | 0x08000000, close_fds=True)
        except Exception as e:
            self.logged.emit(f"Update could not be installed: {e}")
            self.update_bar.hide()
            self.update_download.setText(self.update_label)
            self.update_download.setEnabled(True)
            self.set_update_status("Couldn't install the update, try again", "#ffb454")
            return
        QTimer.singleShot(400, self.close)

    def set_update_status(self, text, color=""):
        self.about_row.sub.setStyleSheet(f"color: {color};" if color else "")
        self.update_note = text
        self.refresh_version_line()

    def refresh_version_line(self):
        line = f'<a href="notes" style="color: #b4b4ba; text-decoration: underline;">Version {html.escape(str(VERSION))}</a>'
        if self.update_note:
            line += f"&nbsp; \u00b7 &nbsp;{html.escape(self.update_note)}"
        self.about_row.sub.setText(line)

    def update_timed_out(self, serial):
        if serial == self.update_serial and self.update_pending:
            self.update_pending = False
            self.update_button.setEnabled(True)
            self.set_update_status("Couldn't reach the update server, try again")

    def show_update_result(self, serial, tag, url, error):
        if serial != self.update_serial or not self.update_pending:
            return
        self.update_pending = False
        self.update_button.setEnabled(True)
        if error == "none":
            self.set_update_status("No release published yet")
        elif error or not tag:
            self.set_update_status("Couldn't reach the update server, try again")
        elif self.update_version(tag) is None:
            self.set_update_status("Couldn't read the update version, try again")
        elif self.update_version(tag) > self.update_version(VERSION):
            self.update_url, self.update_tag, self.update_file = url, tag, ""
            self.update_download.setText(self.update_label)
            self.update_download.setEnabled(True)
            self.set_update_status(f"Update available: {tag.lstrip('vV')}", "#ffb454")
            self.update_download.show()
        else:
            self.set_update_status("Up to date", "#4fd08a")

    def set_cpu_temp_mode(self):
        self.cfg.cpu_temp_mode = self.cpu_temp_combo.currentData()
        self.cfg.save()
        if hasattr(self, "latest_monitor_data"):
            self.update_monitor(self.latest_monitor_data)

    def sync_nvidia_controls(self, apply=False):
        self.revert_display()
        self.migrate_legacy_display_cfg()
        self.display_applied.clear()
        if apply:
            self.apply_saved_display_settings()
        self.load_display(self.current_display)

    def set_caption_style(self):
        self.cfg.caption_style = self.caption_combo.currentData()
        self.cfg.save()
        if hasattr(self, "titlebar"):
            self.titlebar.set_caption_style(self.cfg.caption_style)

    def set_ui_scale(self):
        self.cfg.ui_scale = float(self.scale_combo.currentData())
        self.cfg.save()
        self.scale_restart.setVisible(abs(self.cfg.ui_scale - UI_SCALE) > 0.001)

    def restart_app(self):
        self.cfg.save()
        relaunch_as_admin()
        QApplication.instance().quit()

    def set_smooth(self, on):
        SmoothScroller.on = on
        self.cfg.smooth_scroll = on
        self.cfg.save()


    def add_job_row(self, job):
        row = JobRow(job, self)
        self.job_rows.insert(0, row)
        self.dl_list.insertWidget(0, row)
        self.dl_hint.setVisible(False)
        job.changed.connect(self.update_pill)
        self.update_pill()

    def clear_finished(self):
        leaving = []
        for row in list(self.job_rows):
            if not row.job.active:
                self.job_rows.remove(row)
                if row.job in self.jobs.jobs:
                    self.jobs.jobs.remove(row.job)
                leaving.append(row)
        self.jobs.save()
        if not leaving:
            self.dl_hint.setVisible(not self.job_rows)
            return
        self.dismiss_rows(leaving)

    def dismiss_rows(self, rows):
        host = rows[0].parentWidget()
        spacing = self.dl_list.spacing()
        removed = [(row.y(), row.height()) for row in rows]
        movers = []
        for row in self.job_rows:
            if not isValid(row) or row.isHidden():
                continue
            shift = sum(h + spacing for y, h in removed if y < row.y())
            if shift > 0:
                movers.append((row, row.geometry(), row.y() - shift, row.grab()))
        fade = RowGhosts(host)
        for row in rows:
            fade.add(row.geometry(), row.grab())
        fade.fit()
        for row in rows:
            policy = row.sizePolicy()
            policy.setRetainSizeWhenHidden(True)
            row.setSizePolicy(policy)
            row.hide()
        fade.show()
        fade.raise_()
        self.leaving_rows = getattr(self, "leaving_rows", 0) + 1
        run_timed(fade, 260, bezier_curve(0.4, 0.0, 0.2, 1.0), lambda v: fade.set_alpha(1.0 - v),
                  lambda: self.slide_rows_up(host, rows, movers, fade))

    def slide_rows_up(self, host, rows, movers, fade):
        fade.deleteLater()
        movers = [m for m in movers if isValid(m[0]) and not m[0].isHidden()]
        slide = RowGhosts(host)
        for row, rect, target, pixmap in movers:
            slide.add(rect, pixmap, target)
        slide.fit()
        for row, rect, target, pixmap in movers:
            policy = row.sizePolicy()
            policy.setRetainSizeWhenHidden(True)
            row.setSizePolicy(policy)
            row.hide()
        for row in rows:
            self.dl_list.removeWidget(row)
            row.deleteLater()
        self.dl_list.activate()

        def finish():
            for row, _, _, _ in movers:
                if isValid(row):
                    row.show()
            slide.deleteLater()
            self.leaving_rows = max(0, self.leaving_rows - 1)
            if self.leaving_rows == 0:
                self.dl_hint.setVisible(not self.job_rows)

        if not movers:
            finish()
            return
        slide.show()
        slide.raise_()
        run_timed(slide, 380, bezier_curve(0.4, 0.0, 0.1, 1.0), slide.set_travel, finish)

    def pick_dir(self):
        d = QFileDialog.getExistingDirectory(self, "Download location", self.cfg.download_dir)
        if d:
            self.cfg.download_dir = os.path.normpath(d)
            self.dl_row.sub.setText(self.cfg.download_dir)
            self.cfg.save()

    def open_dir(self):
        os.makedirs(self.cfg.download_dir, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(self.cfg.download_dir))

    def save_applied_states(self):
        self.cfg.applied = dict(self.applied_states)

    def refresh_tweak_rows(self):
        for row, key, _, fn in self.rows:
            active = is_active(fn)
            self.applied_states[key] = active
            row.set_active(active)
        for row, fn in self.action_rows:
            row.set_active(is_active(fn))

    def closeEvent(self, e):
        self.hide()
        stop_running_tools()
        self.revert_display()
        self.save_applied_states()
        if not (self.isMaximized() or self.isFullScreen()):
            self.cfg.win_size = [self.width(), self.height()]
        self.cfg.save()
        if self.info_dirty:
            try:
                with open(self.info_cache_path, "w", encoding="utf-8") as f:
                    json.dump(self.info_cache, f)
            except OSError:
                pass
        if getattr(self, "monitor_started", False):
            self.monitor_stop.set()
            with self.monitor_lock:
                process = self.monitor_process
            if process is not None and process.poll() is None:
                try:
                    process.kill()
                except OSError:
                    pass
        for j in self.jobs.jobs:
            j.request_cancel()
        super().closeEvent(e)

    def nativeEvent(self, event_type, message):
        if bytes(event_type) == b"windows_generic_MSG":
            raw = wintypes.MSG.from_address(int(message))
            m = raw.message
            if m == 0x0231:
                WindowState.moving = True
                self.titlebar.schedule(instant=True)
            elif m == 0x0232:
                WindowState.moving = WindowState.dragging = False
                self.titlebar.schedule(instant=True)
            elif m == 0x0046 and WindowState.dragging:
                wp = WINDOWPOS.from_address(raw.lParam)
                if not wp.flags & 0x0001:
                    rect = wintypes.RECT()
                    ctypes.windll.user32.GetWindowRect(wintypes.HWND(raw.hWnd), ctypes.byref(rect))
                    if (abs(wp.cx - (rect.right - rect.left)) <= 3 and abs(wp.cy - (rect.bottom - rect.top)) <= 3
                            and not ctypes.windll.user32.IsZoomed(wintypes.HWND(raw.hWnd))):
                        wp.flags |= 0x0001
        if CUSTOM_TITLEBAR and bytes(event_type) == b"windows_generic_MSG":
            msg = wintypes.MSG.from_address(int(message))
            if msg.message == 0x0083:
                if msg.wParam and ctypes.windll.user32.IsZoomed(wintypes.HWND(msg.hWnd)):
                    params = NCCALCSIZE_PARAMS.from_address(msg.lParam)
                    gm = ctypes.windll.user32.GetSystemMetrics
                    bx, by = gm(32) + gm(92), gm(33) + gm(92)
                    r = params.rgrc[0]
                    r.left += bx
                    r.right -= bx
                    r.top += by
                    r.bottom -= by
                return True, 0
        return super().nativeEvent(event_type, message)

    def prewarm_layout(self):
        """The first maximize is slow because the whole UI is laid out and painted at screen size for the
        first time while Windows is already animating. Do that once now, before the window exists on
        screen (nothing visible, no Windows animation involved), then go back to the normal size."""
        try:
            normal = self.size()
            screen = self.screen() or QApplication.primaryScreen()
            self.resize(screen.availableGeometry().size())
            self.grab()
            self.resize(normal)
            self.grab()
        except Exception:
            pass

    def prepolish_pages(self, index=0):
        """Applying the style sheet to a page's widgets happens the first time it is shown, which is the lag on
        a page's first visit. Do it ahead of time, one page per idle slice."""
        if index >= self.stack.count():
            return
        page = self.stack.widget(index)
        for w in [page] + page.findChildren(QWidget):
            w.ensurePolished()
        if page.layout() is not None:
            page.layout().activate()
        inner = page.widget() if hasattr(page, "widget") else None
        if inner is not None and inner.layout() is not None:
            inner.layout().activate()
        if index != self.stack.currentIndex() and not WindowState.moving:
            page.resize(self.stack.size())
            page.grab()
        QTimer.singleShot(120, lambda: self.prepolish_pages(index + 1))

    def warm_up(self):
        """Run the blur pipeline once on tiny images so the first maximize doesn't pay its start-up cost."""
        try:
            blurred(QPixmap(32, 32))
            TitleBar._blur_levels(QImage(32, 32, QImage.Format_ARGB32_Premultiplied), 3.0, 18.0)
        except Exception:
            pass

    def showEvent(self, e):
        super().showEvent(e)
        if not hasattr(self, "_warmed"):
            self._warmed = True
            QTimer.singleShot(700, self.warm_up)
            QTimer.singleShot(900, self.prepolish_pages)
        if CUSTOM_TITLEBAR:
            try:
                native_frame(int(self.winId()))
            except Exception:
                pass
        try:
            ctypes.windll.dwmapi.DwmSetWindowAttribute(
                int(self.winId()), 20, ctypes.byref(ctypes.c_int(1)), 4)
        except Exception:
            pass
        try:
            gdi, user = ctypes.windll.gdi32, ctypes.windll.user32
            gdi.CreateSolidBrush.restype = ctypes.c_void_p
            user.SetClassLongPtrW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p]
            user.SetClassLongPtrW.restype = ctypes.c_void_p
            if not hasattr(self, "_bg_brush"):
                self._bg_brush = gdi.CreateSolidBrush(0x000000)
            user.SetClassLongPtrW(int(self.winId()), -10, self._bg_brush)
        except Exception:
            pass


    def irreversible_names(self, operations):
        return [name for name, fn, target in operations if target and fn.__name__ in IRREVERSIBLE]

    def run_tasks(self, sel):
        operations = [(name, fn, True) for name, fn in sel]
        risky = self.irreversible_names(operations)
        if risky:
            note = "Once applied, this cannot be reverted." if len(risky) == 1 else "Once applied, these cannot be reverted."
            self.ask_confirm("This action cannot be undone", risky, note, "Apply",
                             lambda: self.run_operations(operations))
            return
        self.run_operations(operations)

    def ask_confirm(self, title, names, text, accept, on_accept):
        self.confirm_dialog.ask(title, names, text, accept, on_accept)
        if hasattr(self, "titlebar"):
            self.softedge.raise_()
            self.titlebar.raise_()
            for g in self.grips:
                g.raise_()

    def check_whats_new(self):
        if WHATS_NEW is None:
            if self.cfg.seen_version == VERSION:
                return
            current, seen = self.update_version(VERSION), self.update_version(self.cfg.seen_version)
            if self.cfg.fresh or current is None or (seen and seen >= current):
                self.mark_notes_seen()
                return
        threading.Thread(target=self.load_notes, daemon=True).start()

    def load_notes(self):
        if WHATS_NEW:
            try:
                with open(WHATS_NEW, encoding="utf-8") as f:
                    text = f.read()
            except OSError:
                text = None
        else:
            text = release_notes(WHATS_NEW is not None)
        self.notes_ready.emit(text)

    def open_version_info(self):
        if self.notes_manual:
            return
        self.notes_manual = True
        threading.Thread(target=self.load_notes, daemon=True).start()

    def show_whats_new(self, text):
        manual, self.notes_manual = self.notes_manual, False
        if text is None:
            if not manual:
                return
            text = "Couldn't load the patch notes. Check your internet connection and try again."
        elif not text.strip():
            if not manual:
                self.mark_notes_seen()
                return
            text = "No patch notes were published for this version."
        self.notes_dialog.show_notes(f"What's New in {VERSION}", text, self.mark_notes_seen)
        if hasattr(self, "titlebar"):
            self.softedge.raise_()
            self.titlebar.raise_()
            for g in self.grips:
                g.raise_()

    def mark_notes_seen(self):
        if WHATS_NEW is None:
            self.cfg.seen_version = VERSION
            self.cfg.save()

    def run_reverts(self, sel):
        self.run_operations([(name, fn, False) for name, fn in sel])

    def run_operations(self, operations):
        if not operations:
            return
        key = tuple((fn.__name__, target) for _, fn, target in operations)
        if self.tweak_job and self.tweak_job.active:
            notify_trace("run_busy", f"key={key} current={self.tweak_key} queued={len(self.tweak_queue)}")
            if key != self.tweak_key and all(key != k for k, _ in self.tweak_queue):
                self.tweak_queue.append((key, operations))
            if self.result_popup.isVisible():
                self.result_popup.bump()
            else:
                self.show_result("Applying", self.tweak_title or "", None)
            return
        self.tweak_key = key
        self.tweak_operation_fns = {fn for _, fn, _ in operations}
        names = [name for name, _, _ in operations]
        title = ", ".join(names[:3]) + (f" +{len(names) - 3} more" if len(names) > 3 else "")
        self.tweak_title = title
        self.tweak_run += 1
        notify_trace("run_start", f"{title!r} run={self.tweak_run}")
        run = self.tweak_run
        targets = {target for _, _, target in operations}
        self.tweak_targets = targets
        self.show_result("Applying" if targets == {True} else "Reverting" if targets == {False} else "Working", title, None)

        def work(job):
            def log(msg):
                job.log(msg)
                self.popup_log.emit(run, str(msg))
            log.progress = lambda fraction, text: self.tweak_progress.emit(run, -1.0 if fraction is None else float(fraction), str(text))
            for name, fn, target in operations:
                log(f"{HEADER_MARK}{'Apply ' if target else 'Revert '}{name}")
                use_log(log, name)
                ok = True
                try:
                    if target and is_active(fn):
                        log(f"Skipped {name}: already active.")
                    elif not target:
                        revert_tweak(fn, log)
                    else:
                        fn(log)
                except Exception as e:
                    ok = False
                    tb = e.__traceback__
                    while tb.tb_next:
                        tb = tb.tb_next
                    log(f"FAILED: {e} (at {os.path.basename(tb.tb_frame.f_code.co_filename)}:"
                        f"{tb.tb_lineno} in {tb.tb_frame.f_code.co_name})")
                log(f"{'Completed' if ok else 'Failed'} @ {clock_text()}")
            use_log(None)
            return True
        self.tweak_job = Job("Tweaks", "task", fn=work, hidden=True)
        self.tweak_job.changed.connect(self.tweaks_changed)
        self.jobs.submit(self.tweak_job)

    def run_queued(self):
        if self.tweak_queue and not (self.tweak_job and self.tweak_job.active):
            self.run_operations(self.tweak_queue.pop(0)[1])

    def show_result(self, title, sub, ok=True):
        """Slide the result badge in at the top of the window (the old behaviour was to jump to Activity).
        ok: True success, False failure, None still working."""
        self.result_popup.failed, self.result_popup.note = False, ""
        self.result_popup.show_text(title, sub, ok, fresh=True)
        self.raise_chrome()

    def notify(self, title, text):
        """An instant result (applied / failed): logged as before and shown in the result card."""
        self.logged.emit(text)
        self.show_result(title, text, "failed" not in text.lower())

    def open_log(self):
        if self.result_popup.ok is not None:
            self.result_popup.dismiss()
        self.goto(ACTIVITY)

    def on_popup_log(self, run, text):
        if run == self.tweak_run:
            self.result_popup.add_line(text)

    def on_tweak_progress(self, run, fraction, text):
        if run == self.tweak_run:
            self.result_popup.show_progress(fraction, text)

    def tweaks_changed(self):
        sender = self.sender()
        if isinstance(sender, Job) and sender is not self.tweak_job:
            return
        if self.tweak_job and not self.tweak_job.active:
            if getattr(self, "tweak_title", None) is not None:
                notify_trace("run_finished", f"{self.tweak_title!r} run={self.tweak_run} failed={self.result_popup.failed}")
                targets = getattr(self, "tweak_targets", {True})
                if self.result_popup.failed:
                    note = self.result_popup.note
                    head = "Couldn't apply" if targets == {True} else "Couldn't revert" if targets == {False} else "Something went wrong"
                    self.result_popup.show_text(head, note or self.tweak_title, False)
                else:
                    head = "Applied" if targets == {True} else "Reverted" if targets == {False} else "Done"
                    self.result_popup.show_text(head, self.tweak_title, "reverted" if targets == {False} else True)
                self.tweak_title = None
                if self.tweak_queue:
                    QTimer.singleShot(700, self.run_queued)
            self.refresh_tweak_rows()
            self.save_applied_states()
            self.cfg.save()


if __name__ == "__main__":
    harden_subprocess()
    os.environ.setdefault("QT_QPA_PLATFORM", "windows:fontengine=freetype")
    if not is_admin():
        relaunch_as_admin()
        sys.exit()
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("kernel.app")
    UI_SCALE = Config().ui_scale
    os.environ.pop("QT_SCREEN_SCALE_FACTORS", None)
    os.environ["QT_SCALE_FACTOR"] = f"{UI_SCALE:g}"
    app = QApplication(sys.argv)
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    app.setWindowIcon(QIcon(os.path.join(base, "icon.ico")))
    family = "Segoe UI Variable Text"
    fdir = os.path.join(base, "fonts")
    if os.path.isdir(fdir):
        loaded = []
        for fn in sorted(os.listdir(fdir)):
            if not fn.lower().endswith((".ttf", ".otf")):
                continue
            fid = QFontDatabase.addApplicationFont(os.path.join(fdir, fn))
            if fid >= 0:
                loaded += QFontDatabase.applicationFontFamilies(fid)
        allo = [f for f in loaded if f.lower().startswith("allo") and "oblique" not in f.lower()]
        if allo:
            family = allo[0]
        elif loaded:
            family = loaded[-1]
    QSS = QSS.replace("'Segoe UI Variable Text'", f"'{family}', 'Segoe UI Variable Text'")
    base_font = QFont(family)
    base_font.setPixelSize(15)
    base_font.setStyleStrategy(QFont.PreferAntialias | QFont.NoSubpixelAntialias)
    base_font.setHintingPreference(QFont.PreferNoHinting)
    app.setFont(base_font)
    app.setStyleSheet(QSS)
    no_tips = NoToolTips(app)
    app.installEventFilter(no_tips)
    _t0 = time.perf_counter()
    w = Kernel()
    _t1 = time.perf_counter()
    w.start_monitor()
    w.prewarm_layout()
    _t2 = time.perf_counter()
    w.show()
    QTimer.singleShot(300, w.start_specs_scan)
    QTimer.singleShot(1500, w.check_whats_new)
    if os.environ.get("KERNEL_PROFILE"):
        print(f"startup: build UI {_t1 - _t0:.2f}s, prewarm layout {_t2 - _t1:.2f}s, show {time.perf_counter() - _t2:.2f}s",
              file=sys.stderr)
    code = app.exec()
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.flush()
        except (AttributeError, OSError, ValueError):
            pass
    os._exit(code)
