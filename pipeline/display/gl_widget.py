"""OpenGL 미러 디스플레이 위젯.

PySide6 QOpenGLWidget 기반의 전체화면 미러 디스플레이를 제공한다.
카메라 프레임과 의류 렌더링 결과를 합성하여 표시한다.

현재는 기본 OpenGL 초기화와 테스트 삼각형 렌더링만 지원한다.
프레임 전달 및 합성은 DATA-018, DATA-021에서 확장한다.

사용법:
    app = QApplication(sys.argv)
    widget = GLWidget()
    widget.showFullScreen()
    app.exec()
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any

try:
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QKeyEvent, QSurfaceFormat
    from PySide6.QtOpenGLWidgets import QOpenGLWidget

    _HAS_PYSIDE6 = True
except ImportError:
    _HAS_PYSIDE6 = False
    Qt = None  # type: ignore[assignment]
    QKeyEvent = object  # type: ignore[assignment]
    QOpenGLWidget = object  # type: ignore[assignment]
    QSurfaceFormat = object  # type: ignore[assignment]

try:
    from OpenGL import GL

    _HAS_PYOPENGL = True
except ImportError:
    _HAS_PYOPENGL = False
    GL = None  # type: ignore[assignment]

HAS_GL_WIDGET = _HAS_PYSIDE6 and _HAS_PYOPENGL

if TYPE_CHECKING:
    pass

_QT_API: Any = Qt
_GL_API: Any = GL
_SURFACE_FORMAT: Any = QSurfaceFormat
_OPENGL_WIDGET_BASE: Any = QOpenGLWidget

logger = logging.getLogger(__name__)

# 윈도우 기본 설정
_WINDOW_TITLE = "AutoFit Mirror"
_BG_COLOR = (0.05, 0.05, 0.08, 1.0)  # 어두운 배경


def create_surface_format() -> Any:
    """OpenGL 서피스 포맷을 생성한다.

    Returns:
        OpenGL 4.1 Core Profile 서피스 포맷
    """
    if not _HAS_PYSIDE6:
        raise RuntimeError("PySide6가 없어 OpenGL 서피스 포맷을 생성할 수 없습니다")

    fmt = _SURFACE_FORMAT()
    fmt.setVersion(4, 1)
    # 임시 immediate mode 렌더링(glBegin/glEnd)과 호환되도록 CompatibilityProfile 사용
    fmt.setProfile(_SURFACE_FORMAT.OpenGLContextProfile.CompatibilityProfile)
    fmt.setSwapBehavior(_SURFACE_FORMAT.SwapBehavior.DoubleBuffer)
    fmt.setSamples(4)  # MSAA 4x
    fmt.setDepthBufferSize(24)
    return fmt


if HAS_GL_WIDGET:

    class _RealGLWidget(_OPENGL_WIDGET_BASE):
        """OpenGL 기반 미러 디스플레이 위젯.

        QOpenGLWidget을 상속하여 전체화면 미러 디스플레이를 구현한다.
        ESC 키로 종료할 수 있다.

        Attributes:
            _gl_initialized: OpenGL 초기화 완료 여부
            _viewport_width: 현재 뷰포트 너비
            _viewport_height: 현재 뷰포트 높이
        """

        def __init__(self, parent: object = None) -> None:
            """GLWidget을 초기화한다.

            Args:
                parent: 부모 위젯 (None이면 독립 윈도우)
            """
            super().__init__(parent)
            self._gl_initialized: bool = False
            self._viewport_width: int = 0
            self._viewport_height: int = 0

            self.setWindowTitle(_WINDOW_TITLE)
            self.setFormat(create_surface_format())

            # 키보드 입력 수신을 위해 포커스 정책 설정
            self.setFocusPolicy(_QT_API.FocusPolicy.StrongFocus)

            logger.info("GLWidget 생성 완료")

        def initializeGL(self) -> None:
            """OpenGL 컨텍스트를 초기화한다.

            배경색 설정, 깊이 테스트 활성화 등 기본 GL 상태를 설정한다.
            """
            _GL_API.glClearColor(*_BG_COLOR)
            _GL_API.glEnable(_GL_API.GL_DEPTH_TEST)
            _GL_API.glEnable(_GL_API.GL_MULTISAMPLE)

            self._gl_initialized = True
            logger.info(
                "OpenGL 초기화 완료",
                extra={
                    "gl_vendor": _GL_API.glGetString(_GL_API.GL_VENDOR),
                    "gl_renderer": _GL_API.glGetString(_GL_API.GL_RENDERER),
                },
            )

        def resizeGL(self, width: int, height: int) -> None:
            """뷰포트 크기를 업데이트한다.

            Args:
                width: 새 뷰포트 너비
                height: 새 뷰포트 높이
            """
            self._viewport_width = width
            self._viewport_height = height
            _GL_API.glViewport(0, 0, width, height)
            logger.debug("뷰포트 리사이즈: %dx%d", width, height)

        def paintGL(self) -> None:
            """프레임을 렌더링한다.

            현재는 배경 클리어와 테스트 삼각형만 렌더링한다.
            DATA-018에서 카메라 프레임 렌더링, DATA-021에서 합성으로 확장한다.
            """
            _GL_API.glClear(_GL_API.GL_COLOR_BUFFER_BIT | _GL_API.GL_DEPTH_BUFFER_BIT)
            self._draw_test_triangle()

        def _draw_test_triangle(self) -> None:
            """테스트 삼각형을 렌더링한다.

            OpenGL 즉시 모드(immediate mode)로 컬러 삼각형을 그린다.
            DATA-020에서 moderngl 기반 렌더러로 교체한다.
            """
            _GL_API.glBegin(_GL_API.GL_TRIANGLES)
            _GL_API.glColor3f(1.0, 0.0, 0.0)  # 빨강
            _GL_API.glVertex2f(0.0, 0.5)
            _GL_API.glColor3f(0.0, 1.0, 0.0)  # 초록
            _GL_API.glVertex2f(-0.5, -0.5)
            _GL_API.glColor3f(0.0, 0.0, 1.0)  # 파랑
            _GL_API.glVertex2f(0.5, -0.5)
            _GL_API.glEnd()

        def keyPressEvent(self, event: Any) -> None:
            """키 입력을 처리한다.

            ESC 키 입력 시 윈도우를 닫는다.

            Args:
                event: 키 이벤트
            """
            if event.key() == _QT_API.Key.Key_Escape:
                logger.info("ESC 키 입력 — 윈도우 종료")
                self.close()
            else:
                super().keyPressEvent(event)

        @property
        def gl_initialized(self) -> bool:
            """OpenGL 초기화 완료 여부를 반환한다."""
            return self._gl_initialized

        @property
        def viewport_size(self) -> tuple[int, int]:
            """현재 뷰포트 크기를 반환한다."""
            return (self._viewport_width, self._viewport_height)

    GLWidget = _RealGLWidget

else:
    # GUI 의존성(PySide6/PyOpenGL) 미설치 환경에서의 스텁
    class _StubGLWidget:
        """GUI 의존성 미설치 환경용 GLWidget 스텁.

        PySide6 또는 PyOpenGL이 설치되지 않은 환경에서 import 에러를 방지한다.
        실제 렌더링은 불가능하며, 초기화 시 경고를 출력한다.
        """

        def __init__(self, parent: object = None) -> None:
            logger.warning("GUI 의존성 미설치 — GLWidget 스텁 사용")
            self._gl_initialized = False
            self._viewport_width = 0
            self._viewport_height = 0

        def showFullScreen(self) -> None:
            logger.warning("GUI 의존성 미설치 — 화면 표시를 건너뜁니다")

        def close(self) -> None:
            return

        def __getattr__(self, name: str) -> Any:
            raise AttributeError(name)

        @property
        def gl_initialized(self) -> bool:
            return False

        @property
        def viewport_size(self) -> tuple[int, int]:
            return (0, 0)

    GLWidget = _StubGLWidget
