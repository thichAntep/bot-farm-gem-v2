"""Phần chung của mọi hàm quét ảnh: chụp màn hình, cache template, matchTemplate."""
import logging
import threading
from functools import lru_cache

import cv2
import mss
import numpy as np
import pyautogui

from .config import resource_path

log = logging.getLogger(__name__)
Region = tuple  # (x, y, w, h)
Point = tuple   # (x, y)

# mss chỉ an toàn khi dùng trong đúng thread tạo ra nó -> mỗi thread một instance
_local = threading.local()


def _sct() -> "mss.base.MSSBase":
    sct = getattr(_local, "sct", None)
    if sct is None:
        sct = _local.sct = mss.mss()
    return sct


@lru_cache(maxsize=1)
def _screen_size() -> tuple:
    return tuple(pyautogui.size())


def safe_region(region: Region):
    """Trả về region nếu nằm trọn trong màn hình, ngược lại None."""
    sw, sh = _screen_size()
    x, y, w, h = region
    if x < 0 or y < 0 or w <= 0 or h <= 0 or x + w > sw or y + h > sh:
        return None
    return region


def grab(region: Region, gray: bool = False):
    """Chụp một vùng màn hình -> ảnh BGR (hoặc xám). Trả None nếu lỗi."""
    x, y, w, h = region
    try:
        shot = np.asarray(_sct().grab({"left": x, "top": y, "width": w, "height": h}))
    except Exception as e:  # noqa: BLE001
        log.error("MSS grab failed: %s", e)
        return None
    return cv2.cvtColor(shot, cv2.COLOR_BGRA2GRAY if gray else cv2.COLOR_BGRA2BGR)


def grab_screen_gray():
    """Chụp toàn bộ màn hình chính (xám) -> (ảnh, monitor)."""
    monitor = _sct().monitors[1]
    return cv2.cvtColor(np.asarray(_sct().grab(monitor)), cv2.COLOR_BGRA2GRAY), monitor


@lru_cache(maxsize=None)
def load_template(name: str, gray: bool = False):
    """Đọc template đúng 1 lần (kể cả khi thiếu file -> chỉ cảnh báo 1 lần)."""
    img = cv2.imread(resource_path(name), cv2.IMREAD_GRAYSCALE if gray else cv2.IMREAD_COLOR)
    if img is None:
        log.error("Không load được ảnh: %s", name)
    return img


def match_first(screen, template, threshold: float):
    """Điểm khớp đầu tiên (theo thứ tự quét hàng) có score >= threshold.

    Trả về (x, y) góc trên-trái trong `screen`, hoặc None.
    """
    th, tw = template.shape[:2]
    if screen.shape[0] < th or screen.shape[1] < tw:
        return None
    result = cv2.matchTemplate(screen, template, cv2.TM_CCOEFF_NORMED)
    hits = result >= threshold
    flat = hits.ravel()
    i = int(flat.argmax())
    if not flat[i]:
        return None
    y, x = divmod(i, result.shape[1])
    return x, y


def match_best(screen, template):
    """(score, (x, y)) của điểm khớp tốt nhất, hoặc (0.0, None) nếu template quá lớn."""
    th, tw = template.shape[:2]
    if screen.shape[0] < th or screen.shape[1] < tw:
        return 0.0, None
    result = cv2.matchTemplate(screen, template, cv2.TM_CCOEFF_NORMED)
    _, max_val, _, max_loc = cv2.minMaxLoc(result)
    return float(max_val), max_loc


class Detector:
    """Tìm 1 trong các template trong một vùng màn hình.

    Thay thế toàn bộ scan_return/stop/star/reset/region/find/hanh_quan/tranh...
    """

    def __init__(self, images, threshold: float, region: Region = None, gray: bool = False):
        self.images = [images] if isinstance(images, str) else list(images)
        self.threshold = threshold
        self.region = region
        self.gray = gray

    def find(self, region: Region = None, best: bool = False):
        """Trả về (x, y) tâm của template trong tọa độ màn hình, hoặc None.

        best=False: lấy điểm đầu tiên vượt ngưỡng (như bản gốc).
        best=True : lấy điểm có score cao nhất, phải >= ngưỡng.
        """
        region = region or self.region
        if region is None or safe_region(region) is None:
            log.warning("scan_region không hợp lệ: %s", region)
            return None
        screen = grab(region, self.gray)
        if screen is None:
            return None
        x0, y0 = region[0], region[1]
        for name in self.images:
            tpl = load_template(name, self.gray)
            if tpl is None:
                continue
            if best:
                score, loc = match_best(screen, tpl)
                if loc is None or score < self.threshold:
                    continue
                x, y = loc
            else:
                hit = match_first(screen, tpl, self.threshold)
                if hit is None:
                    continue
                x, y = hit
            th, tw = tpl.shape[:2]
            return int(x0 + x + tw // 2), int(y0 + y + th // 2)
        return None


def check_assets(names) -> list:
    """Kiểm tra tất cả template 1 lần lúc khởi động, trả về danh sách file thiếu."""
    return [n for n in names if load_template(n) is None]
