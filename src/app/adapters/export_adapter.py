"""Adapter Pattern — Grade Export Adapters (NFR-04, Bonus 1D).

Wraps Python's stdlib `csv` and `json` serialization libraries behind a single
`GradeExportAdapter` interface so controllers stay decoupled from wire formats
and new export formats (e.g., Excel/JSON) can be added without modifying routes.
"""
from __future__ import annotations

import csv
import io
import json
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, Sequence


@dataclass(frozen=True)
class ExportPayload:
    """Uniform output returned by every GradeExportAdapter."""
    content: str
    mimetype: str
    filename: str


class GradeExportAdapter(ABC):
    """Target interface expected by InstructorReviewController."""

    @abstractmethod
    def export(
        self,
        headers: Sequence[str],
        rows: Sequence[Sequence[Any]],
        base_filename: str,
    ) -> ExportPayload:
        """Serialize tabular grade rows into an ExportPayload."""


class CsvGradeExportAdapter(GradeExportAdapter):
    """Adapts Python's `csv.writer` + `io.StringIO` to GradeExportAdapter."""

    def export(
        self,
        headers: Sequence[str],
        rows: Sequence[Sequence[Any]],
        base_filename: str,
    ) -> ExportPayload:
        buffer = io.StringIO()
        writer = csv.writer(buffer)
        writer.writerow(list(headers))
        for row in rows:
            writer.writerow(list(row))
        return ExportPayload(
            content=buffer.getvalue(),
            mimetype="text/csv",
            filename=f"{base_filename}.csv",
        )


class JsonGradeExportAdapter(GradeExportAdapter):
    """Adapts Python's `json.dumps` to GradeExportAdapter."""

    def export(
        self,
        headers: Sequence[str],
        rows: Sequence[Sequence[Any]],
        base_filename: str,
    ) -> ExportPayload:
        records = [dict(zip(headers, row)) for row in rows]
        return ExportPayload(
            content=json.dumps(records, indent=2),
            mimetype="application/json",
            filename=f"{base_filename}.json",
        )


def get_export_adapter(fmt: str = "csv") -> GradeExportAdapter:
    """Return the concrete GradeExportAdapter for the requested format."""
    adapters: dict[str, GradeExportAdapter] = {
        "csv": CsvGradeExportAdapter(),
        "json": JsonGradeExportAdapter(),
    }
    key = (fmt or "csv").strip().lower()
    if key not in adapters:
        raise ValueError(f"Unsupported export format: {fmt!r}")
    return adapters[key]
