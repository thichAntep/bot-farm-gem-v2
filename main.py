"""Điểm vào: đăng nhập rồi mở bot.   python main.py [--offline]"""
import sys

import pyautogui

pyautogui.FAILSAFE = True  # đưa chuột vào góc màn hình để dừng khẩn cấp


def main():
    from rokbot.gui import App, login_window

    if "--offline" in sys.argv:  # chạy không cần đăng nhập (dev/test)
        App().run()
        return
    session = login_window()
    if session:
        App(*session).run()


if __name__ == "__main__":
    main()
