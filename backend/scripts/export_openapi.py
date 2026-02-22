"""OpenAPI 스키마를 JSON 파일로 내보내는 스크립트.

사용법:
    cd backend && uv run python -m scripts.export_openapi
"""

import json
from pathlib import Path

from app.main import app


def export_openapi() -> None:
    """OpenAPI 스키마를 backend/openapi/openapi.json으로 내보낸다."""
    schema = app.openapi()
    output_dir = Path(__file__).resolve().parent.parent / "openapi"
    output_dir.mkdir(exist_ok=True)
    output_path = output_dir / "openapi.json"
    output_path.write_text(
        json.dumps(schema, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"OpenAPI 스키마를 내보냈습니다: {output_path}")


if __name__ == "__main__":
    export_openapi()
