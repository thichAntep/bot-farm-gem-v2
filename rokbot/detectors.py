"""Các bộ nhận diện cụ thể, dựng trên vision.Detector."""
import itertools
import logging
import os
import time

from . import config as C
from .vision import (Detector, grab, grab_screen_gray, load_template, match_best,
                     safe_region)

log = logging.getLogger(__name__)

# ------------------------------------------------- các detector 1 ảnh đơn giản
scan_return = Detector("images/quay_ve.png", C.THR_RETURN)
scan_stop = Detector("images/stop.png", C.THR_STOP)
scan_star = Detector("images/star.png", C.THR_STAR)
scan_find = Detector("images/find_images.png", C.THR_FIND)
scan_reset = Detector("images/reset.png", C.THR_RESET)
scan_hanh_quan = Detector("images/hanh_quan.png", C.THR_HANH_QUAN, C.HANH_QUAN_REGION)
scan_tranh = Detector(C.TRANH_IMAGES, C.THR_TRANH, C.TRANH_REGION)
# check_is_mine lấy điểm khớp tốt nhất chứ không phải điểm đầu tiên
_mine = Detector(C.MINE_IMAGES, C.THR_MINE, C.MINE_REGION)


def check_is_mine():
    """Tâm mỏ (x, y) nếu đang chọn một mỏ, ngược lại None."""
    pos = _mine.find(best=True)
    log.debug("check_is_mine -> %s", pos)
    return pos


# ------------------------------------------------------------------- gem
def scan_gem():
    """Gem gần tâm màn hình nhất trong 7 vùng, hoặc None."""
    screen, monitor = grab_screen_gray()
    cx = monitor["left"] + monitor["width"] // 2
    cy = monitor["top"] + monitor["height"] // 2

    closest, min_d = None, float("inf")
    for (x, y, w, h), names in zip(C.GEM_REGIONS, C.GEM_IMAGES):
        region_img = screen[y:y + h, x:x + w]
        for name in names:
            tpl = load_template(name, True)
            if tpl is None:
                continue
            score, loc = match_best(region_img, tpl)
            if loc is None or score < C.THR_GEM:
                continue
            th, tw = tpl.shape
            gx, gy = x + loc[0] + tw // 2, y + loc[1] + th // 2
            d = (gx - cx) ** 2 + (gy - cy) ** 2
            if d < min_d:
                min_d, closest = d, (gx, gy)
    return closest


# ---------------------------------------------------------------- survive
def count_survive_icon():
    """Đếm số ô có icon 'tồn tại' (chụp 1 lần cho cả cột rồi cắt từng ô)."""
    xs = [r[0] for r in C.SURVIVE_REGIONS]
    ys = [r[1] for r in C.SURVIVE_REGIONS]
    x0, y0 = min(xs), min(ys)
    x1 = max(r[0] + r[2] for r in C.SURVIVE_REGIONS)
    y1 = max(r[1] + r[3] for r in C.SURVIVE_REGIONS)
    column = grab((x0, y0, x1 - x0, y1 - y0), gray=True)
    if column is None:
        return 0

    templates = [t for t in (load_template(n, True) for n in C.SURVIVE_IMAGES) if t is not None]
    count = 0
    for idx, (x, y, w, h) in enumerate(C.SURVIVE_REGIONS, start=1):
        cell = column[y - y0:y - y0 + h, x - x0:x - x0 + w]
        best, found = 0.0, False
        for tpl in templates:
            score, _ = match_best(cell, tpl)
            best = max(best, score)
            if score >= C.THR_SURVIVE:
                found = True
                break
        count += found
        log.info("%s Ô %d | score=%.2f", "✅" if found else "❌", idx, best)
    return count


# -------------------------------------------------------------------- bug
def scan_bug_multi_region(should_stop=lambda: False):
    """Quét lần lượt từng loại bug (mỗi loại tối đa 2s).

    Trả về {'bug': tên, 'pos': (x, y), 'score': float} hoặc None.
    """
    for idx, (name, image, region) in enumerate(C.BUGS, start=1):
        tpl = load_template(image)
        if tpl is None or safe_region(region) is None:
            continue
        log.info("🔍 Scan BUG %d | %s", idx, name)
        x0, y0, _, _ = region
        deadline = time.monotonic() + C.BUG_SCAN_TIME_PER_REGION
        while time.monotonic() < deadline and not should_stop():
            screen = grab(region)
            if screen is None:
                break
            score, loc = match_best(screen, tpl)
            if loc is not None and score >= C.THR_BUG:
                th, tw = tpl.shape[:2]
                pos = (int(x0 + loc[0] + tw // 2), int(y0 + loc[1] + th // 2))
                log.warning("🐞 BUG FOUND: %s | score=%.2f | pos=%s", name, score, pos)
                return {"bug": name, "pos": pos, "score": score}
            time.sleep(C.BUG_SLEEP_BETWEEN_SCAN)
    return None


# ------------------------------------------------------------ kiểm tra file
def all_template_names():
    names = set(itertools.chain.from_iterable(C.GEM_IMAGES))
    names.update(C.TRANH_IMAGES, C.MINE_IMAGES, C.SURVIVE_IMAGES)
    names.update(img for _, img, _ in C.BUGS)
    for d in (scan_return, scan_stop, scan_star, scan_find, scan_reset, scan_hanh_quan):
        names.update(d.images)
    return sorted(names)


def missing_templates():
    """Danh sách ảnh template không tồn tại (báo 1 lần lúc khởi động)."""
    return [n for n in all_template_names() if not os.path.exists(C.resource_path(n))]
