"""
智文公文工作台 - 后端服务启动脚本
单独启动后端服务（配合前端调试/浏览器扩展使用）

使用:
    python run_server.py        # 默认 http://127.0.0.1:8765
    python run_server.py --port 9000
"""
import sys
import os
import argparse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import uvicorn
from app.core.config import config
from app.api.main import app


def main():
    parser = argparse.ArgumentParser(description="智文公文工作台 - 后端API服务")
    parser.add_argument("--host", default=config.HOST, help="监听地址")
    parser.add_argument("--port", type=int, default=config.API_PORT, help="监听端口")
    parser.add_argument("--debug", action="store_true", help="调试模式")
    args = parser.parse_args()

    print()
    print("=" * 60)
    print("  智文公文工作台 - 后端服务")
    print(f"  API 地址: http://{args.host}:{args.port}")
    print(f"  WebSocket: ws://{args.host}:{args.port}/ws")
    print(f"  文档地址: http://{args.host}:{args.port}/docs")
    print("=" * 60)
    print()

    uvicorn.run(
        app,
        host=args.host,
        port=args.port,
        log_level="info",
        access_log=args.debug,
        reload=args.debug,
    )


if __name__ == "__main__":
    main()
