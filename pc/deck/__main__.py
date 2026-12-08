import argparse
from pathlib import Path

from . import config, webui
from .app import App


def main() -> None:
    parser = argparse.ArgumentParser(prog="deck", description="DIY 스트림덱 PC 프로그램")
    parser.add_argument("--fake", action="store_true", help="보드 없이 가짜 기기로 실행")
    parser.add_argument("--fake-c", action="store_true", help="C로 빌드한 펌웨어 코어를 가짜 기기로 써서 실행")
    parser.add_argument("--config", type=Path, default=config.default_path(), help="설정 파일 경로")
    parser.add_argument("--hidden", action="store_true", help="창을 띄우지 않고 트레이로 시작")
    parser.add_argument("--port", help="시리얼 포트 (예: COM5). 없으면 자동으로 찾는다")
    args = parser.parse_args()

    fake = None
    if args.fake or args.fake_c:
        from .fake import CDevice, FakeDevice
        from .transport import pipe

        pc_end, device_end = pipe()
        try:
            fake = (CDevice if args.fake_c else FakeDevice)(device_end)
        except RuntimeError as error:
            parser.error(str(error))
        app = App(args.config, open_transport=lambda: pc_end)
    else:
        app = App(args.config)
        if args.port:
            app.cfg["port"] = args.port
    webui.run(app, fake, args.hidden)


if __name__ == "__main__":
    main()
