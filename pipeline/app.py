"""AutoFit 미러 디스플레이 앱 진입점.

PySide6 기반 미러 UI를 실행하고, 파이프라인 루프를 시작한다.
GPU 초기화 및 QoS 설정은 이 모듈에서 수행한다.

사용법:
    cd pipeline && uv run python app.py
"""

from __future__ import annotations

import sys

try:
    from core.logging import get_logger, setup_logging
except ModuleNotFoundError:
    from pipeline.core.logging import get_logger, setup_logging

try:
    from PySide6.QtWidgets import QApplication

    _HAS_PYSIDE6 = True
except ImportError:
    _HAS_PYSIDE6 = False
    QApplication = None  # type: ignore[assignment]

if _HAS_PYSIDE6:
    try:
        from display import gl_widget as gl_widget_module

        GLWidget = gl_widget_module.GLWidget
        HAS_GL_WIDGET = gl_widget_module.HAS_GL_WIDGET
        create_surface_format = gl_widget_module.create_surface_format
    except ImportError:
        HAS_GL_WIDGET = False
        GLWidget = None  # type: ignore[assignment]
        create_surface_format = None  # type: ignore[assignment]
else:
    HAS_GL_WIDGET = False
    GLWidget = None  # type: ignore[assignment]
    create_surface_format = None  # type: ignore[assignment]


def main() -> int:
    """미러 앱을 시작한다.

    PySide6 환경에서는 전체화면 GLWidget을 표시한다.
    미설치 환경에서는 드라이런 메시지를 출력한다.

    Returns:
        종료 코드 (0: 정상, 1: PySide6 미설치)
    """
    setup_logging()
    logger = get_logger(__name__)
    logger.info("AutoFit 미러 앱을 시작합니다")

    if not _HAS_PYSIDE6:
        logger.warning("PySide6 미설치 — 드라이런 모드로 종료합니다")
        logger.info("GPU 환경에서 'uv sync --extra gpu' 후 재실행하세요")
        return 1

    if not HAS_GL_WIDGET:
        logger.warning("PyOpenGL 미설치 또는 OpenGL 위젯 초기화 불가 — 드라이런 모드로 종료합니다")
        logger.info("GPU 환경에서 'uv sync --extra gpu' 후 재실행하세요")
        return 1

    # 서피스 포맷을 앱 생성 전에 전역 설정
    from PySide6.QtGui import QSurfaceFormat

    QSurfaceFormat.setDefaultFormat(create_surface_format())  # type: ignore[misc]

    app = QApplication(sys.argv)  # type: ignore[misc]
    app.setApplicationName("AutoFit Mirror")

    widget = GLWidget()  # type: ignore[misc]
    widget.showFullScreen()

    logger.info("미러 디스플레이 전체화면 시작 — ESC 키로 종료")

    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
