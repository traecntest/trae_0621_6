import sys
import os
import asyncio
import threading
import signal

from PySide6.QtWidgets import QApplication, QSplashScreen, QMessageBox
from PySide6.QtGui import QPixmap, QPainter, QColor, QFont, QBrush, QPen
from PySide6.QtCore import Qt, QTimer

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app.core.config import config
from gui.api_client import APIClient
from gui.main_window import MainWindow


def create_splash_pixmap() -> QPixmap:
    pm = QPixmap(520, 300)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing, True)

    p.setBrush(QBrush(QColor("#1e3a8a")))
    p.setPen(Qt.NoPen)
    p.drawRoundedRect(0, 0, 520, 300, 16, 16)

    p.setBrush(QBrush(QColor("#2563eb")))
    p.drawRoundedRect(0, 0, 520, 120, 16, 16)

    p.setPen(QPen(QColor("white")))
    title_font = QFont("Microsoft YaHei", 28, QFont.Bold)
    p.setFont(title_font)
    p.drawText(30, 40, 460, 60, Qt.AlignLeft | Qt.AlignVCenter, "智文公文工作台")

    sub_font = QFont("Microsoft YaHei", 11)
    p.setFont(sub_font)
    p.setPen(QPen(QColor("#bfdbfe")))
    p.drawText(30, 85, 460, 30, Qt.AlignLeft, "智能文档处理 · DOM清洗 · AI润色 · 国标格式 · 多源合并")

    p.setPen(QPen(QColor("#e2e8f0")))
    body_font = QFont("Microsoft YaHei", 10)
    p.setFont(body_font)
    p.setPen(QPen(QColor("#cbd5e1")))
    lines = [
        "✓  复制粘贴即自动清洗超链接/样式/脚本",
        "✓  AI大模型智能润色与错别字纠错",
        "✓  国家标准公文格式自动校验与修正",
        "✓  多DOCX合并，自动生成统一目录",
        "✓  数据本地存储，保障文档安全",
    ]
    y = 145
    for line in lines:
        p.drawText(30, y, 460, 24, Qt.AlignLeft, line)
        y += 26

    v_font = QFont("", 9)
    p.setFont(v_font)
    p.setPen(QPen(QColor("#94a3b8")))
    p.drawText(30, 280, 460, 20, Qt.AlignRight, f"Version {config.APP_VERSION}  |  Powered by PySide6 + FastAPI")

    p.end()
    return pm


def run_server():
    import uvicorn
    try:
        from app.api.main import app
        uvicorn.run(app, host=config.HOST, port=config.API_PORT, log_level="warning")
    except Exception as e:
        print(f"[SERVER ERROR] {e}")


def main():
    app = QApplication(sys.argv)
    app.setApplicationName(config.APP_NAME)
    app.setApplicationVersion(config.APP_VERSION)
    app.setOrganizationName("ZhiWen")

    splash_pm = create_splash_pixmap()
    splash = QSplashScreen(splash_pm)
    splash.show()
    app.processEvents()

    backend_started = False
    server_thread = None

    def try_start_backend():
        nonlocal backend_started, server_thread
        try:
            temp = APIClient(f"http://{config.HOST}:{config.API_PORT}")
            temp.health()
            temp.close()
            backend_started = True
            splash.showMessage("✓ 后端服务已就绪   ", Qt.AlignBottom | Qt.AlignRight, QColor("white"))
            app.processEvents()
        except Exception:
            splash.showMessage("🚀 正在启动后端服务...   ", Qt.AlignBottom | Qt.AlignRight, QColor("white"))
            app.processEvents()
            try:
                server_thread = threading.Thread(target=run_server, daemon=True)
                server_thread.start()
                import time
                for _ in range(25):
                    time.sleep(0.2)
                    try:
                        temp = APIClient(f"http://{config.HOST}:{config.API_PORT}")
                        temp.health()
                        temp.close()
                        backend_started = True
                        splash.showMessage("✓ 后端服务启动成功   ", Qt.AlignBottom | Qt.AlignRight, QColor("white"))
                        app.processEvents()
                        break
                    except Exception:
                        continue
            except Exception as e:
                pass

    try_start_backend()

    api_client = APIClient(f"http://{config.HOST}:{config.API_PORT}")

    if not backend_started:
        ret = QMessageBox.warning(None, "后端服务启动失败",
                                  "后端服务未能自动启动。\n\n您可以手动启动：\n  1. 打开终端\n  2. cd zhiwen_workstation\n  3. python -m uvicorn app.api.main:app --port 8765\n\n是否继续启动GUI（手动启动后端后可使用大部分功能）？",
                                  QMessageBox.Yes | QMessageBox.No, QMessageBox.Yes)
        if ret == QMessageBox.No:
            sys.exit(0)

    window = MainWindow(api_client)
    QTimer.singleShot(600, lambda: (splash.finish(window), window.show(), window.raise_(), window.activateWindow()))

    signal.signal(signal.SIGINT, lambda *args: (window.close(), app.quit()))

    try:
        sys.exit(app.exec())
    except KeyboardInterrupt:
        app.quit()


if __name__ == "__main__":
    main()
