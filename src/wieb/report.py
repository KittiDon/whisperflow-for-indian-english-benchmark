"""Markdown reporting.

Reports are written to disk and committed, so a reader can see how results
moved between runs from the git history alone rather than trusting a number
pasted into a README.
"""

from __future__ import annotations

from pathlib import Path

from .runner import RunReport, UtteranceResult

__all__ = ["render_markdown", "write_report"]


def _percent(value: float) -> str:
    return f"{value * 100:.2f}%"


def _table(headers: list[str], rows: list[list[str]]) -> str:
    if not rows:
        return "_No data._\n"
    lines = ["| " + " | ".join(headers) + " |"]
    lines.append("| " + " | ".join("---" for _ in headers) + " |")
    for row in rows:
        lines.append("| " + " | ".join(row) + " |")
    return "\n".join(lines) + "\n"


def _headline(report: RunReport) -> str:
    rows = []
    # Best WER first: the ranking is the point of the table.
    for summary in sorted(report.summaries, key=lambda item: item.wer):
        interval = (
            f"{_percent(summary.wer_ci[0])} – {_percent(summary.wer_ci[1])}"
            if summary.wer_ci
            else "—"
        )
        rows.append(
            [
                f"`{summary.model_label}`",
                str(summary.utterances),
                _percent(summary.wer),
                interval,
                _percent(summary.cer),
                f"{summary.substitutions} / {summary.deletions} / {summary.insertions}",
                f"{summary.median_rtf:.2f}",
            ]
        )
    return _table(
        ["Model", "Utts", "WER", "95% CI", "CER", "S / D / I", "RTF"],
        rows,
    )


def _breakdown(report: RunReport, attribute: str, title: str) -> str:
    keys: list[str] = []
    for summary in report.summaries:
        source = summary.by_accent if attribute == "accent" else summary.by_region
        for key in source:
            if key not in keys:
                keys.append(key)
    keys.sort()
    if not keys:
        return ""

    headers = [title] + [f"`{summary.model_label}`" for summary in report.summaries]
    rows = []
    for key in keys:
        row = [key]
        for summary in report.summaries:
            source = summary.by_accent if attribute == "accent" else summary.by_region
            row.append(_percent(source[key]) if key in source else "—")
        rows.append(row)
    return _table(headers, rows)


def _worst(results: list[UtteranceResult], limit: int = 10) -> str:
    # Surfacing the failures is what turns a score into something actionable —
    # these rows are where accent-specific breakdowns actually get diagnosed.
    ranked = sorted(results, key=lambda item: item.wer, reverse=True)[:limit]
    rows = [
        [
            f"`{item.sample_id}`",
            f"`{item.model_label}`",
            item.accent,
            _percent(item.wer),
            item.reference_normalized[:60] or "—",
            item.hypothesis_normalized[:60] or "_(empty)_",
        ]
        for item in ranked
        if item.wer > 0
    ]
    return _table(["Sample", "Model", "Accent", "WER", "Reference", "Hypothesis"], rows)


def render_markdown(report: RunReport) -> str:
    """Render a full run as a Markdown document."""
    environment = report.environment
    sections = [
        "# Benchmark results",
        "",
        f"- **Run:** {report.started_at}",
        f"- **Manifest:** `{Path(report.manifest).name}`",
        f"- **Commit:** `{environment.get('commit', 'unknown')}`",
        f"- **Platform:** {environment.get('platform', 'unknown')}",
        f"- **Python:** {environment.get('python', 'unknown')}",
        "",
        "WER and CER are corpus-level: total errors divided by total reference "
        "tokens, not the mean of per-utterance rates. RTF is median processing "
        "time per second of audio, so values below 1.00 are faster than real time.",
        "",
        "## Overall",
        "",
        _headline(report),
    ]

    by_accent = _breakdown(report, "accent", "Accent")
    if by_accent:
        sections += ["## WER by accent", "", by_accent]

    by_region = _breakdown(report, "region", "Region")
    if by_region:
        sections += ["## WER by region", "", by_region]

    sections += ["## Hardest utterances", "", _worst(report.results)]
    sections += [
        "## Normalization applied",
        "",
        _table(
            ["Stage", "Enabled"],
            [
                [key, "yes" if value else "no"]
                for key, value in sorted(report.normalization.items())
            ],
        ),
    ]
    return "\n".join(sections)


def write_report(report: RunReport, output_dir: Path) -> Path:
    """Write ``report.md`` and return its path."""
    output_dir.mkdir(parents=True, exist_ok=True)
    destination = output_dir / "report.md"
    destination.write_text(render_markdown(report), encoding="utf-8")
    return destination
