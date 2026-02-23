"""GLWidget 디스플레이 모듈 테스트.

PySide6 미설치 환경에서도 실행 가능하도록 목(mock) 기반 테스트를 작성한다.
OpenGL 컨텍스트 없이 GLWidget의 로직과 인터페이스를 검증한다.
"""

from __future__ import annotations

import importlib
import sys
from unittest.mock import MagicMock

# PySide6 미설치 환경에서 테스트를 위한 목 모듈 설정
_MOCK_MODULES = {
    "PySide6": MagicMock(),
    "PySide6.QtCore": MagicMock(),
    "PySide6.QtGui": MagicMock(),
    "PySide6.QtWidgets": MagicMock(),
    "PySide6.QtOpenGLWidgets": MagicMock(),
    "OpenGL": MagicMock(),
    "OpenGL.GL": MagicMock(),
}


def _patch_pyside6():
    """PySide6 목 모듈을 sys.modules에 등록한다."""
    for name, mock in _MOCK_MODULES.items():
        sys.modules[name] = mock


def _unpatch_pyside6():
    """PySide6 목 모듈을 sys.modules에서 제거한다."""
    for name in _MOCK_MODULES:
        sys.modules.pop(name, None)


# ---------------------------------------------------------------------------
# 스텁(PySide6 미설치) 환경 테스트
# ---------------------------------------------------------------------------


class TestGLWidget스텁:
    """PySide6 미설치 환경에서 GLWidget 스텁을 검증한다."""

    def test_스텁_생성_시_에러_없음(self) -> None:
        """PySide6 없이도 GLWidget import + 생성이 가능해야 한다."""
        # PySide6가 없는 현재 환경에서 import 시도
        from display.gl_widget import GLWidget

        widget = GLWidget()
        assert widget is not None

    def test_스텁_gl_initialized는_False(self) -> None:
        """스텁 GLWidget의 gl_initialized는 False여야 한다."""
        from display.gl_widget import GLWidget

        widget = GLWidget()
        assert widget.gl_initialized is False

    def test_스텁_viewport_size는_0x0(self) -> None:
        """스텁 GLWidget의 viewport_size는 (0, 0)이어야 한다."""
        from display.gl_widget import GLWidget

        widget = GLWidget()
        assert widget.viewport_size == (0, 0)


# ---------------------------------------------------------------------------
# 모듈 상수 검증
# ---------------------------------------------------------------------------


class TestGLWidget모듈상수:
    """gl_widget 모듈의 상수와 설정을 검증한다."""

    def test_윈도우_타이틀_상수(self) -> None:
        """윈도우 타이틀이 'AutoFit Mirror'여야 한다."""
        from display.gl_widget import _WINDOW_TITLE

        assert _WINDOW_TITLE == "AutoFit Mirror"

    def test_배경색_상수(self) -> None:
        """배경색이 RGBA 4요소 튜플이어야 한다."""
        from display.gl_widget import _BG_COLOR

        assert len(_BG_COLOR) == 4
        assert all(0.0 <= c <= 1.0 for c in _BG_COLOR)


# ---------------------------------------------------------------------------
# app.py 드라이런 테스트
# ---------------------------------------------------------------------------


class TestApp진입점:
    """app.py 진입점의 드라이런 모드를 검증한다."""

    def test_PySide6_미설치_시_드라이런_종료(self) -> None:
        """PySide6 미설치 환경에서 main()은 1을 반환해야 한다."""
        # app.py를 현재(PySide6 없는) 환경에서 실행
        import app

        result = app.main()
        assert result == 1


# ---------------------------------------------------------------------------
# PySide6 목 환경에서의 GLWidget 생성 테스트
# ---------------------------------------------------------------------------


class TestGLWidget목환경:
    """PySide6 목(mock) 환경에서 GLWidget 로직을 검증한다."""

    def setup_method(self) -> None:
        """각 테스트 전 PySide6 목을 설정한다."""
        _patch_pyside6()

        # display.gl_widget 모듈 캐시 제거 후 재임포트
        sys.modules.pop("display.gl_widget", None)

    def teardown_method(self) -> None:
        """각 테스트 후 PySide6 목을 정리한다."""
        sys.modules.pop("display.gl_widget", None)
        _unpatch_pyside6()

    def test_모듈_HAS_PYSIDE6_플래그(self) -> None:
        """PySide6 설치 시 _HAS_PYSIDE6가 True여야 한다."""
        mod = importlib.import_module("display.gl_widget")
        assert mod._HAS_PYSIDE6 is True

    def test_create_surface_format_호출_가능(self) -> None:
        """create_surface_format()이 호출 가능해야 한다."""
        mod = importlib.import_module("display.gl_widget")
        fmt = mod.create_surface_format()
        # 목 환경이므로 MagicMock 반환
        assert fmt is not None
