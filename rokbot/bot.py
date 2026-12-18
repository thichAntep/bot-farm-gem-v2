"""Logic chính của bot (không dính tới GUI)."""
import logging
import random
import threading
import time
from dataclasses import dataclass, field

import keyboard
import pyautogui

from . import actions
from . import config as C
from . import mouse
from .detectors import (check_is_mine, count_survive_icon, scan_bug_multi_region, scan_gem,
                        scan_return, scan_stop, scan_tranh)

log = logging.getLogger(__name__)


@dataclass
class Settings:
    max_dao: int = 5
    move_time: float = C.DEFAULT_MOVE_TIME
    timeout: float = C.DEFAULT_TIMEOUT
    use_farm_region: bool = True
    coords: dict = field(default_factory=dict)  # {1: (x, y), ...}

    @staticmethod
    def parse(max_dao, move_time, timeout, use_farm_region, coords) -> "Settings":
        """Chuyển chuỗi nhập từ GUI thành Settings (giá trị sai -> mặc định như bản gốc)."""
        max_dao = int(max_dao)
        if not 1 <= max_dao <= C.MAX_DAO:
            raise ValueError("Số đạo phải trong khoảng 1–7")
        try:
            mt = float(move_time)
            if not C.MOVE_TIME_RANGE[0] <= mt <= C.MOVE_TIME_RANGE[1]:
                raise ValueError
        except ValueError:
            mt = C.DEFAULT_MOVE_TIME
        try:
            to = float(timeout)
            if to <= 0:
                raise ValueError
        except ValueError:
            to = C.DEFAULT_TIMEOUT
        return Settings(max_dao, mt, to, bool(use_farm_region), coords)


class Periodic:
    """Báo 'đến hạn' mỗi `interval` giây (lần đầu gọi là đến hạn ngay)."""

    def __init__(self, interval):
        self.interval = interval
        self._last = float("-inf")

    def due(self) -> bool:
        now = time.monotonic()
        if now - self._last < self.interval:
            return False
        self._last = now
        return True


class BotController:
    def __init__(self):
        self._stop = threading.Event()
        self._pause = threading.Event()
        self._thread = None
        self.settings = Settings()
        self._hq_timer = Periodic(C.HANH_QUAN_INTERVAL)
        self._bug_timer = Periodic(C.BUG_SCAN_INTERVAL)
        self._rand_timer = Periodic(C.RANDOM_CLICK_INTERVAL)
        self._miss_count = 0

    # ------------------------------------------------------------ điều khiển
    @property
    def running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def start(self, settings: Settings):
        if self.running and self._stop.is_set():
            log.warning("⏳ Bot đang dừng, vui lòng đợi vài giây rồi bấm Start lại")
            return
        if self.running:
            self._pause.clear()
            log.info("▶ Resume bot")
            return
        self.settings = settings
        if settings.use_farm_region:
            actions.set_farm_coordinates(settings.coords)
            log.info("✅ Đã truyền tọa độ farm cho %d đạo.", settings.max_dao)
        self._stop.clear()
        self._pause.clear()
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()
        log.info("🚀 Bot started")

    def pause(self):
        self._pause.set()
        log.info("⏸ Bot pause")

    def stop(self):
        self._stop.set()
        self._pause.clear()
        log.info("🛑 Bot stop")

    def _sleep(self, seconds):
        """Ngủ nhưng thức ngay khi bấm Stop."""
        self._stop.wait(seconds)

    def _wait_if_paused(self) -> float:
        """Chờ trong lúc pause. Trả về thời gian đã chờ."""
        t0 = time.monotonic()
        while self._pause.is_set() and not self._stop.is_set():
            self._stop.wait(0.3)
        return time.monotonic() - t0

    # --------------------------------------------------------- tác vụ định kỳ
    def _check_survive(self):
        if not self._hq_timer.due():
            return
        log.info("⏱️ Đến thời điểm quét ICON TỒN TẠI")
        try:
            n = count_survive_icon()
            log.info("🧮 Số icon tồn tại: %d/%d", n, self.settings.max_dao)
            if n >= self.settings.max_dao:
                self._miss_count = 0
                log.info("✅ Đủ đạo → OK")
                return
            self._miss_count += 1
            log.warning("⚠️ Thiếu đạo (%d/%d)", self._miss_count, C.MISS_LIMIT)
            if self._miss_count >= C.MISS_LIMIT:
                log.warning("♻️ Thiếu đạo ổn định → RESET HÀNH QUÂN")
                self._miss_count = 0
                actions.reset_hanh_quan()
        except Exception:  # noqa: BLE001
            log.exception("❌ Lỗi khi quét survive")

    def _check_bug(self):
        if not self._bug_timer.due():
            return
        log.info("🐞 Đến thời điểm quét BUG")
        result = scan_bug_multi_region(self._stop.is_set)
        if not result:
            log.info("✅ Không phát hiện BUG")
            return
        name, (bx, by) = result["bug"], result["pos"]
        log.warning("⚠️ Phát hiện BUG: %s tại (%d, %d)", name, bx, by)
        cx, cy = C.BUG_CLICK_POS.get(name, (bx, by))
        mouse.move_mouse_human(cx, cy)
        time.sleep(0.2)
        pyautogui.click(cx, cy)
        time.sleep(0.5)

    def _random_click(self):
        if not self._rand_timer.due() or random.random() > C.RANDOM_CLICK_PROB:
            return
        log.info("🎲 Random action")
        for _ in range(2):
            mouse.move_mouse_human(random.randint(1363, 1396), random.randint(795, 820))
            time.sleep(random.uniform(0.15, 0.3))
            pyautogui.click()
            time.sleep(random.uniform(0.6, 0.8))

    # --------------------------------------------------------------- tìm gem
    def _avoid(self):
        mouse.mo_rong_map()
        time.sleep(0.5)
        mouse.avoid_contested_mine(3, self.settings.move_time, log.info)

    def _find_gem(self, dao_pos):
        """'FOUND' | 'TIMEOUT' | None (khi bị Stop)."""
        s = self.settings
        deadline = time.monotonic() + s.timeout
        spiral = mouse.spiral_step_generator()
        dx, dy = dao_pos
        log.info("🌀 Bắt đầu tìm gem (giữ vị trí khi gặp mỏ tranh)")

        while not self._stop.is_set():
            deadline += self._wait_if_paused()  # thời gian pause không tính vào timeout
            if time.monotonic() >= deadline:
                log.warning("⏱️ Timeout → bỏ đạo")
                mouse.thu_nho_map()
                time.sleep(0.5)
                return "TIMEOUT"

            gem = scan_gem()
            time.sleep(random.uniform(0.6, 1))
            if gem:
                gx, gy = gem
                log.info("💎 Phát hiện GEM")
                mouse.move_mouse_human(gx + random.randint(-2, 2), gy + random.randint(-2, 2))
                time.sleep(random.uniform(0.2, 0.4))
                pyautogui.click(gx + random.randint(-2, 2), gy + random.randint(-2, 2))
                time.sleep(random.uniform(0.5, 1) + 0.8)

                if not check_is_mine():
                    log.info("❌ Không phải mỏ → xử lý như mỏ tranh")
                    self._avoid()
                    spiral = mouse.spiral_step_generator()
                    continue

                log.info("🔍 Kiểm tra mỏ tranh")
                tranh = scan_tranh.find()
                time.sleep(random.uniform(0.6, 1))
                if tranh:
                    log.warning("⚠️ Mỏ bị tranh → né vị trí này rồi tìm tiếp")
                    self._avoid()
                    spiral = mouse.spiral_step_generator()
                    continue

                log.info("✅ Mỏ trống → kéo farm")
                mouse.drag_to_mine(dx, dy, gx, gy)
                return "FOUND"

            mouse.move_one_step(next(spiral), s.move_time)
        return None

    # -------------------------------------------------------------- vòng lặp
    @staticmethod
    def _dao_region(index):
        x, y, w, h = C.DAO_START_REGION
        return x, y + (index - 1) * C.DAO_OFFSET_Y, w, h

    def _loop(self):
        s = self.settings
        dao = 1
        farm_count = 0
        log.info("🤖 Bot loop start")
        try:
            while not self._stop.is_set():
                if self._pause.is_set():
                    self._wait_if_paused()
                    continue
                try:
                    self._check_bug()
                except Exception:  # noqa: BLE001
                    log.exception("❌ Lỗi khi quét bug")
                if C.ENABLE_RANDOM_CLICK:
                    self._random_click()

                if dao > s.max_dao:
                    dao = 1
                log.info("🔎 Quét đạo %d", dao)
                self._sleep(2)
                region = self._dao_region(dao)
                self._check_survive()

                ret = scan_return.find(region)
                if ret:
                    log.info("↩️ Đạo %d có RETURN → chỉ dừng, không farm", dao)
                    mouse.move_mouse_human(*mouse.random_point_in_dao(*ret))
                    time.sleep(0.3)
                    pyautogui.click()
                    time.sleep(random.uniform(0.3, 0.5))
                    keyboard.press_and_release("s")
                    time.sleep(1)
                    dao += 1
                    continue

                stop = scan_stop.find(region)
                time.sleep(random.uniform(0.3, 0.6))
                if not stop:
                    log.info("❌ Đạo %d không rảnh", dao)
                    dao += 1
                    time.sleep(0.4)
                    continue

                log.info("🟢 Đạo %d rảnh", dao)
                dao_pos = mouse.random_point_in_dao(*stop)
                mouse.click_dao(*dao_pos)
                time.sleep(0.3)

                if s.use_farm_region:
                    log.info("🚜 Đang đưa đạo %d đến khu vực farm...", dao)
                    try:
                        if not actions.farm_region(dao):
                            log.warning("⚠️ Không thấy giao diện tọa độ → bỏ qua bước farm region")
                    except Exception:  # noqa: BLE001
                        log.exception("❌ Lỗi khi di chuyển region")
                else:
                    log.info("⏩ Bỏ qua di chuyển region do đã tắt trong Cấu hình.")

                log.info("🔍 Bắt đầu tìm gem")
                result = self._find_gem(dao_pos)
                if result == "FOUND":
                    farm_count += 1
                    log.info("✅ Farm xong đạo %d | Tổng farm: %d", dao, farm_count)
                    dao += 1
                elif result == "TIMEOUT":
                    log.info("⏭ Bỏ đạo %d → sang đạo khác", dao)
                    dao += 1
                self._sleep(0.5)
        except Exception:  # noqa: BLE001
            log.exception("❌ Bot loop dừng do lỗi")
        finally:
            log.info("⛔ Bot loop stop")
