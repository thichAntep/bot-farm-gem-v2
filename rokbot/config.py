"""Toàn bộ hằng số / tọa độ (cho game 1440x862) nằm ở đây để dễ chỉnh."""
import os
import sys

# ---------------------------------------------------------------- đường dẫn
if hasattr(sys, "_MEIPASS"):  # chạy từ file exe (PyInstaller)
    BASE_DIR = sys._MEIPASS
else:
    BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def resource_path(relative_path: str) -> str:
    """Đường dẫn tuyệt đối tới tài nguyên, không phụ thuộc thư mục chạy."""
    return os.path.join(BASE_DIR, relative_path)


# ------------------------------------------------------------------ server
API_BASE = os.environ.get("ROK_API_BASE", "https://rok-login-server.onrender.com/api")
LOGIN_URL = API_BASE + "/login"
VERIFY_URL = API_BASE + "/verify_session"
LOGIN_TIMEOUT = 15          # giây
HEARTBEAT_INTERVAL = 15     # giây
HEARTBEAT_TIMEOUT = 10

# ------------------------------------------------------------- game / bot
GAME_W, GAME_H = 1440, 862

DAO_START_REGION = (1390, 215, 110, 45)  # vùng nút của đạo 1
DAO_OFFSET_Y = 60                        # mỗi đạo lệch 60px
MAX_DAO = 7

HANH_QUAN_INTERVAL = 5 * 60              # quét icon tồn tại
MISS_LIMIT = 1                           # thiếu liên tiếp bao nhiêu lần thì reset
BUG_SCAN_INTERVAL = 3 * 60
RANDOM_CLICK_INTERVAL = 2 * 60
RANDOM_CLICK_PROB = 0.80
ENABLE_RANDOM_CLICK = False              # bản gốc có hàm này nhưng không gọi

DEFAULT_MOVE_TIME = 0.5
DEFAULT_TIMEOUT = 150.0
MOVE_TIME_RANGE = (0.1, 3.0)

# Click xử lý bug (nếu không có trong bảng thì click ngay vị trí bug)
BUG_CLICK_POS = {
    "lienminh": (1089, 180),
    "tuido": (1241, 174),
}
BUG_SCAN_TIME_PER_REGION = 2.0
BUG_SLEEP_BETWEEN_SCAN = 0.3

# --------------------------------------------------------------- nhận diện
# (danh sách ảnh, ngưỡng). Region cố định ghi ở nơi dùng.
THR_RETURN = 0.65
THR_STOP = 0.5
THR_STAR = 0.65
THR_FIND = 0.65
THR_REGION = 0.65
THR_RESET = 0.6
THR_HANH_QUAN = 0.8
THR_TRANH = 0.65
THR_MINE = 0.7
THR_GEM = 0.85
THR_SURVIVE = 0.5
THR_BUG = 0.6

GEM_REGIONS = [
    (5, 50, 500, 390),
    (0, 350, 600, 300),
    (460, 50, 520, 300),
    (560, 300, 450, 370),
    (520, 610, 500, 210),
    (950, 50, 320, 350),
    (950, 400, 350, 300),
]
GEM_IMAGES = [[f"images/gem_vung_{i}1.png", f"images/gem_vung_{i}2.png"] for i in range(1, 8)]

TRANH_IMAGES = [f"images/tranh{i}.png" for i in range(1, 5)]
TRANH_REGION = (650, 350, 200, 200)

MINE_IMAGES = ["images/mo1.png", "images/mo2.png"]
MINE_REGION = (450, 320, 500, 250)

SURVIVE_IMAGES = [f"images/survive{i}.png" for i in range(1, 6)]
SURVIVE_REGIONS = [(1365, 200 + 60 * i, 65, 60) for i in range(7)]

HANH_QUAN_REGION = (0, 0, 1350, 700)
RESET_REGION = (800, 550, 463, 307)
STAR_REGION = (100, 30, 300, 200)
FIND_REGION = (500, 150, 500, 300)

BUGS = [
    # (tên, ảnh, vùng quét)
    ("lienminh", "images/bug1.png", (202, 133, 1000, 600)),
    ("hienatai", "images/bug2.png", (10, 10, 300, 300)),
    ("hientai", "images/bug3.png", (600, 510, 250, 80)),
    ("hientai_2", "images/bug4.png", (202, 133, 1000, 600)),
    ("tuido", "images/bug5.png", (202, 133, 1000, 600)),
    ("hientai_4", "images/bug6.png", (1050, 190, 60, 60)),
]
