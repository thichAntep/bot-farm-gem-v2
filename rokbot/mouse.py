"""Điều khiển chuột/bàn phím giống người + các thao tác bản đồ."""
import math
import random
import time
from contextlib import contextmanager

import keyboard
import pyautogui

from . import config as C
from .detectors import check_is_mine


def clamp(v, lo, hi):
    return max(lo, min(v, hi))


def _bezier(p0, p1, p2, p3, t):
    return ((1 - t) ** 3 * p0 + 3 * (1 - t) ** 2 * t * p1
            + 3 * (1 - t) * t ** 2 * p2 + t ** 3 * p3)


def move_mouse_human(x, y, min_time=0.25, max_time=0.6, steps_range=(25, 45), offset=8):
    sx, sy = pyautogui.position()
    sw, sh = pyautogui.size()
    ex = clamp(x + random.randint(-offset, offset), 5, sw - 5)
    ey = clamp(y + random.randint(-offset, offset), 5, sh - 5)

    c1x, c1y = sx + random.randint(-100, 100), sy + random.randint(-100, 100)
    c2x, c2y = ex + random.randint(-100, 100), ey + random.randint(-100, 100)

    steps = random.randint(*steps_range)
    step_sleep = random.uniform(min_time, max_time) / steps
    for i in range(steps + 1):
        t = math.sin(i / steps * math.pi / 2)
        px = clamp(int(_bezier(sx, c1x, c2x, ex, t)), 5, sw - 5)
        py = clamp(int(_bezier(sy, c1y, c2y, ey, t)), 5, sh - 5)
        pyautogui.moveTo(px, py, _pause=False)
        time.sleep(step_sleep * random.uniform(0.8, 1.2))


def human_click(x=None, y=None):
    if x is not None and y is not None:
        move_mouse_human(x, y)
    time.sleep(random.uniform(0.05, 0.15))
    pyautogui.mouseDown()
    time.sleep(random.uniform(0.06, 0.12))
    pyautogui.mouseUp()


@contextmanager
def hold_left():
    """Giữ chuột trái; luôn nhả chuột kể cả khi có lỗi giữa chừng."""
    pyautogui.mouseDown(button="left")
    try:
        yield
    finally:
        pyautogui.mouseUp(button="left")


# --------------------------------------------------------------- bản đồ
def random_point_in_dao(cx, cy):
    """Điểm click ngẫu nhiên (bán kính 3px) quanh vị trí nút đạo đã tịnh tiến."""
    center_x = cx + (1399 - 1411)
    center_y = cy + (345 - 358)
    angle = random.uniform(0, 2 * math.pi)
    dist = 3 * math.sqrt(random.random())
    return int(center_x + dist * math.cos(angle)), int(center_y + dist * math.sin(angle))


def _random_map_point():
    return random.randint(395, 1110), random.randint(180, 600)


def thu_nho_map():
    move_mouse_human(*_random_map_point())
    time.sleep(random.uniform(0.25, 0.3))
    human_click()
    time.sleep(random.uniform(0.2, 0.6))


def mo_rong_map(pause=True):
    """Cuộn chuột để mở rộng map (giữ chuột trái khi cuộn như bản gốc)."""
    move_mouse_human(*_random_map_point())
    time.sleep(random.uniform(0.25, 0.3))
    with hold_left():
        for _ in range(3):
            pyautogui.scroll(-1)
            if pause:
                time.sleep(random.uniform(0.2, 0.6))


def click_dao(x, y):
    """Chọn đội quân rảnh rồi mở rộng map."""
    time.sleep(0.3)
    move_mouse_human(x, y)
    with hold_left():
        time.sleep(random.uniform(0.15, 0.2))
    time.sleep(random.uniform(0.25, 0.3))
    mo_rong_map(pause=False)
    time.sleep(random.uniform(1, 2))


def drag_to_mine(dao_x, dao_y, gem_x, gem_y):
    """Click gem rồi kéo đội quân (đạo) tới mỏ."""
    move_mouse_human(gem_x, gem_y)
    human_click()
    time.sleep(random.uniform(0.5, 1))
    move_mouse_human(dao_x, dao_y)
    with hold_left():
        time.sleep(random.uniform(0.25, 0.35))
        mine = check_is_mine()
        if mine:
            move_mouse_human(*mine)
        else:
            move_mouse_human(720, 460)
    move_mouse_human(500, 500)


# ------------------------------------------------------------ bàn phím
def spiral_step_generator():
    """Sinh từng bước xoắn ốc: right, down, left, up với độ dài tăng dần."""
    step = 1
    while True:
        for d in ("right", "down", "left", "up"):
            for _ in range(step):
                yield d
            if d in ("down", "up"):
                step += 1


def move_one_step(direction, move_time):
    keyboard.press(direction)
    try:
        time.sleep(random.uniform(move_time - 0.15, move_time + 0.15))
    finally:
        keyboard.release(direction)
    time.sleep(random.uniform(1, 1.2))


def avoid_contested_mine(steps=3, move_time=C.DEFAULT_MOVE_TIME, log=print):
    """Đi ngẫu nhiên vài bước để né mỏ tranh."""
    for _ in range(steps):
        d = random.choice(("left", "right", "up", "down"))
        log(f"↪ Né mỏ tranh: {d}")
        move_one_step(d, move_time)
        time.sleep(random.uniform(0.4, 0.7))
