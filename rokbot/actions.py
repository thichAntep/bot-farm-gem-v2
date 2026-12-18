"""Chuỗi thao tác nhiều bước: đưa đạo tới vùng farm, reset hành quân."""
import logging
import random
import time

import pyautogui

from . import config as C
from .detectors import scan_find, scan_hanh_quan, scan_reset, scan_star
from .mouse import avoid_contested_mine, human_click, move_mouse_human, move_one_step

log = logging.getLogger(__name__)

# Tọa độ farm của từng đạo { 1: (x, y), ... }
dao_farm_coords: dict = {}


def set_farm_coordinates(coords: dict):
    dao_farm_coords.clear()
    dao_farm_coords.update(coords)


def _click_near(x, y, dx, dy, jitter_y=0, pause=(0.2, 0.35)):
    move_mouse_human(x + random.randint(*dx), y + random.randint(-jitter_y, jitter_y))
    time.sleep(random.uniform(*pause))
    pyautogui.click()


def _type_coord(value, label):
    log.info("%s = %s", label, value)
    time.sleep(random.uniform(0.2, 0.5))
    pyautogui.write(str(value), interval=random.uniform(0.05, 0.15))


def farm_region(dao_index) -> bool:
    """Nhập tọa độ vùng farm cho đạo. True nếu hoàn tất, False nếu không thấy giao diện."""
    star = scan_star.find(C.STAR_REGION)
    if not star:
        return False
    xs, ys = star
    move_mouse_human(xs - random.randint(40, 60), ys + random.randint(0, 3))
    time.sleep(random.uniform(0.3223, 0.533))
    pyautogui.click()

    find = scan_find.find(C.FIND_REGION)
    if not find:
        return False
    xf, yf = find

    coord = dao_farm_coords.get(dao_index)

    # ô X
    _click_near(xf, yf, (-200, -190), jitter_y=2)
    time.sleep(random.uniform(0.5, 1))
    if coord:
        _type_coord(coord[0], f"Đạo {dao_index} X")
    time.sleep(random.uniform(0.5, 1.5))

    # ô Y
    _click_near(xf, yf, (-90, -80), jitter_y=3)
    time.sleep(random.uniform(0.5, 1))
    if coord:
        _type_coord(coord[1], f"Đạo {dao_index} Y")
    time.sleep(random.uniform(0.5, 1.5))

    # nút đi tới
    move_mouse_human(xf + random.randint(-3, 3), yf + random.randint(-3, 3))
    pyautogui.click()
    time.sleep(random.uniform(0.5, 1))
    return True


def reset_hanh_quan(max_wait=8.0) -> bool:
    """Tìm icon hành quân và bấm reset. True nếu reset xong."""
    avoid_contested_mine(3, 0.5, log.info)
    move_one_step("down", 0.5)
    log.info("🔎 Bắt đầu vòng lặp quét hành quân...")

    deadline = time.monotonic() + max_wait
    while time.monotonic() < deadline:
        pos = scan_hanh_quan.find()
        if pos:
            x = pos[0] + random.randint(175, 185)
            y = pos[1] + random.randint(95, 105)
            log.info("✅ Phát hiện hành quân tại (%d, %d)", x, y)
            move_mouse_human(x, y)
            time.sleep(0.4)
            pyautogui.click()
            human_click(random.randint(1167, 1270), random.randint(281, 310))
            time.sleep(random.uniform(0.5, 0.8))

            reset = scan_reset.find(C.RESET_REGION)
            if not reset:
                log.warning("⚠ Không tìm thấy nút reset")
                return False
            move_mouse_human(reset[0] + random.randint(-2, 2), reset[1] + random.randint(-2, 2))
            pyautogui.click()

            move_mouse_human(random.randint(770, 920), random.randint(666, 683))
            pyautogui.click()
            return True

        log.info("❌ Chưa thấy hành quân → fake hành vi")
        move_mouse_human(random.randint(300, 1000), random.randint(200, 640))
        pyautogui.click()
        time.sleep(random.uniform(0.5, 0.8))

    log.warning("⏰ Hết thời gian chờ hành quân")
    return False
