# bot-farm-gem v2

Bản viết lại của `bot-farm-gem`: cùng logic, code gọn hơn và đã sửa các lỗi.

## Chạy
```
pip install -r requirements.txt
python main.py            # có đăng nhập
python main.py --offline  # bỏ qua đăng nhập (dev)
```
Cần chạy bằng quyền Administrator (thư viện `keyboard`). Game để cửa sổ 1440x862.

## Cấu trúc
| File | Vai trò |
|---|---|
| `rokbot/config.py` | Mọi hằng số, tọa độ, ngưỡng, danh sách ảnh |
| `rokbot/vision.py` | Chụp màn hình (mss theo thread), cache template, `Detector` dùng chung |
| `rokbot/detectors.py` | return/stop/star/find/reset/hành quân/tranh/mỏ/gem/survive/bug |
| `rokbot/mouse.py` | Chuột/bàn phím giống người, thao tác map, kéo quân |
| `rokbot/actions.py` | `farm_region`, `reset_hanh_quan` |
| `rokbot/bot.py` | `BotController` (Event start/pause/stop) + `Settings` |
| `rokbot/auth.py`, `rokbot/gui.py` | Đăng nhập, heartbeat, giao diện |

## Đã sửa so với bản cũ
- `dao_index` không còn bị tăng 2 lần mỗi vòng (trước đây bỏ qua đạo xen kẽ).
- Pause không còn làm bot nhảy sang đạo khác; thời gian pause không tính vào timeout tìm gem.
- Stop/Pause dùng `threading.Event`, phản hồi ngay cả khi đang quét bug.
- Giữ chuột trái luôn được nhả (`try/finally`) khi kéo/cuộn/click.
- `farm_region` trả `True/False`; thất bại được log thay vì im lặng.
- 3 file trùng (`core.py`, `main.py`, `chorme.py`) gộp thành 1; 9 file `scan_*` gộp thành `Detector`.
- Template chỉ đọc đĩa 1 lần; mss dùng lại theo thread; `survive` chụp 1 lần cho cả cột.
- Không còn `except: pass`, dùng `logging`; log GUI giới hạn 2000 dòng.
- `wmic` -> PowerShell/registry; đăng nhập chạy thread phụ, timeout 15s; không log token.
- Heartbeat không đụng Tk từ thread phụ.

`ENABLE_RANDOM_CLICK` (config) bật lại hàm click ngẫu nhiên — bản gốc có hàm nhưng không gọi.
