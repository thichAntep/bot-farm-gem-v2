"""Đăng nhập + kiểm tra phiên (chống đăng nhập nhiều máy)."""
import logging
import platform
import subprocess
import threading
import uuid

import requests

from . import config as C

log = logging.getLogger(__name__)


def get_device_id() -> str:
    """UUID máy: PowerShell/CIM -> MachineGuid trong registry -> MAC.

    (`wmic` đã bị Microsoft gỡ khỏi Windows 11 bản mới nên không dùng nữa.)
    """
    if platform.system() == "Windows":
        try:
            out = subprocess.check_output(
                ["powershell", "-NoProfile", "-Command",
                 "(Get-CimInstance Win32_ComputerSystemProduct).UUID"],
                timeout=10, creationflags=0x08000000,  # CREATE_NO_WINDOW
            ).decode().strip()
            if out:
                return out
        except Exception as e:  # noqa: BLE001
            log.debug("PowerShell UUID lỗi: %s", e)
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Cryptography") as k:
                return winreg.QueryValueEx(k, "MachineGuid")[0]
        except Exception as e:  # noqa: BLE001
            log.debug("Registry MachineGuid lỗi: %s", e)
    return str(uuid.getnode())


def login(username: str, password: str, device_id: str):
    """Trả về (ok: bool, thông báo lỗi). Ném RequestException khi mất mạng."""
    res = requests.post(C.LOGIN_URL, timeout=C.LOGIN_TIMEOUT,
                        json={"username": username, "password": password, "device_id": device_id})
    if res.status_code != 200:
        return False, f"Lỗi từ server (Code: {res.status_code})"
    data = res.json()
    if data.get("success") or data.get("status") == "ok":
        return True, ""
    return False, "Tài khoản hoặc mật khẩu không chính xác!"


class SessionGuard(threading.Thread):
    """Ping server định kỳ; gọi `on_invalid()` nếu tài khoản bị đăng nhập ở máy khác."""

    def __init__(self, username, device_id, on_invalid):
        super().__init__(daemon=True)
        self.username, self.device_id, self.on_invalid = username, device_id, on_invalid
        self._halt = threading.Event()

    def halt(self):
        self._halt.set()

    def run(self):
        payload = {"username": self.username, "device_id": self.device_id}
        while not self._halt.wait(C.HEARTBEAT_INTERVAL):
            try:
                res = requests.post(C.VERIFY_URL, json=payload, timeout=C.HEARTBEAT_TIMEOUT)
                if res.status_code != 200:
                    continue
                data = res.json()
                if data.get("valid") is False or data.get("success") is False:
                    log.error("TÀI KHOẢN ĐÃ ĐƯỢC ĐĂNG NHẬP Ở THIẾT BỊ KHÁC!")
                    self.on_invalid()
                    return
            except Exception as e:  # noqa: BLE001  (mất mạng tạm thời -> thử lại lượt sau)
                log.warning("Heartbeat lỗi: %s", e)
