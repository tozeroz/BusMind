from __future__ import annotations

from sqlalchemy.exc import OperationalError

from app.db import schema_check
from app.models import Base


class _FakeInspector:
    """Minimal inspector stub so the permission path is testable without MySQL."""

    def __init__(
        self,
        *,
        view_columns_error: Exception | None = None,
        view_names_error: Exception | None = None,
        missing_view: bool = False,
        missing_view_columns: set[str] | None = None,
    ) -> None:
        self._view_columns_error = view_columns_error
        self._view_names_error = view_names_error
        self._missing_view = missing_view
        self._missing_view_columns = missing_view_columns or set()

    def get_table_names(self) -> list[str]:
        return [table.name for table in Base.metadata.sorted_tables]

    def get_view_names(self) -> list[str]:
        if self._view_names_error is not None:
            raise self._view_names_error
        return [] if self._missing_view else ["v_map_station"]

    def get_columns(self, name: str) -> list[dict[str, str]]:
        if name == "v_map_station":
            if self._view_columns_error is not None:
                raise self._view_columns_error
            return [
                {"name": column}
                for column in schema_check.EXPECTED_VIEW_COLUMNS
                if column not in self._missing_view_columns
            ]
        table = Base.metadata.tables[name]
        return [{"name": column.name} for column in table.columns]


def _install(monkeypatch, inspector: _FakeInspector) -> None:
    monkeypatch.setattr(schema_check, "inspect", lambda _bind: inspector)


def _show_view_denied() -> OperationalError:
    return OperationalError(
        "SHOW CREATE VIEW v_map_station",
        {},
        Exception("(1142, 'SHOW VIEW command denied to user...')"),
    )


def test_schema_check_degrades_when_view_reflection_is_denied(monkeypatch) -> None:
    _install(monkeypatch, _FakeInspector(view_columns_error=_show_view_denied()))

    assert schema_check.validate_database_schema(object()) == []


def test_schema_check_degrades_when_view_listing_is_denied(monkeypatch) -> None:
    _install(monkeypatch, _FakeInspector(view_names_error=_show_view_denied()))

    assert schema_check.validate_database_schema(object()) == []


def test_schema_check_still_reports_missing_view_columns(monkeypatch) -> None:
    _install(
        monkeypatch,
        _FakeInspector(missing_view_columns={"line_ids"}),
    )

    issues = schema_check.validate_database_schema(object())

    assert [issue.object_name for issue in issues] == ["v_map_station"]
    assert "line_ids" in issues[0].issue


def test_schema_check_still_reports_missing_view(monkeypatch) -> None:
    _install(monkeypatch, _FakeInspector(missing_view=True))

    issues = schema_check.validate_database_schema(object())

    assert [issue.object_name for issue in issues] == ["v_map_station"]
    assert issues[0].issue == "missing view"
