"""AutoFit 미러 디스플레이 앱 진입점.

PySide6 기반 미러 UI를 실행하고, 파이프라인 루프를 시작한다.
GPU 초기화 및 QoS 설정은 이 모듈에서 수행한다.

사용법:
    cd pipeline && uv run python app.py
"""

try:
    from pipeline.core.logging import get_logger, setup_logging
except ModuleNotFoundError:
    from core.logging import get_logger, setup_logging


def main() -> None:
    """미러 앱을 시작한다.

    TODO: PySide6 QApplication 생성 및 메인 윈도우 표시
    TODO: 파이프라인 루프 스레드 시작
    """
    setup_logging()
    logger = get_logger(__name__)
    logger.info("AutoFit 미러 앱을 시작합니다")
    logger.warning("미러 UI 실행 로직은 아직 구현되지 않았습니다.")
    logger.info("Phase 1 구현 전까지는 드라이런 모드로 종료합니다.")


if __name__ == "__main__":
    main()
