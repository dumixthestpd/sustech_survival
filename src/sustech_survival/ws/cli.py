"""
sustech_survival.ws.cli — WS Student Exchange CLI.

Standalone ``sustech-ws`` / ``python -m sustech_survival.ws`` entry point for
the SUSTech 外事工作服务系统 (Student Exchange / Abroad Portal).

Mirrors the inline ``sustech ws`` subcommands from ``cli/main.py`` so that both
the unified dispatcher and the standalone entry point behave identically. All
logic lives in ``sustech_survival.ws.programs``.
"""
from __future__ import annotations

import json

import click

from sustech_survival.ws.programs import (
    get_count,
    get_program_detail,
    list_programs,
    search_programs,
)


def _ws_print_program(p: dict) -> None:
    """One program as text rows."""
    click.echo(f"  [{p.get('ID', '?')}] {p.get('Name', '?')}  ({p.get('YearCode', '?')})")
    if p.get("RegionName"):
        click.echo(f"     地区: {p['RegionName']}")
    if p.get("ProjectTypeText"):
        click.echo(f"     类型: {p['ProjectTypeText']}")
    if p.get("StudentExchangeProjectGradeIDText"):
        click.echo(f"     级别: {p['StudentExchangeProjectGradeIDText']}")
    if p.get("ApplyBeginDate") and p.get("ApplyEndDate"):
        click.echo(f"     申请: {p['ApplyBeginDate']} ~ {p['ApplyEndDate']}")
    if p.get("ApplyStudentCount") or p.get("LuQuStudentCount"):
        click.echo(f"     报名/录取: {p.get('ApplyStudentCount', '-')} / "
                   f"{p.get('LuQuStudentCount', '-')}")
    status = p.get("IsValidText") or ("有效" if p.get("IsValid") else "无效")
    click.echo(f"     状态: {status}")


def _ws_print_detail(d: dict) -> None:
    """Project detail (sections + tables) as text."""
    for sec, pairs in d.get("sections", {}).items():
        click.secho(f"\n  [{sec}]", fg="cyan", bold=True)
        for k, v in pairs.items():
            v = str(v).strip()
            if v:
                click.echo(f"    {k}: {v}")
    for tbl in d.get("tables", []):
        for row in tbl:
            click.echo("    " + " | ".join(str(c) for c in row))
    if not d.get("sections") and not d.get("tables"):
        click.echo("  (no detail returned — program may be archived or outside the current list)")


@click.group(name="ws")
def cli() -> None:
    """SUSTech Student Exchange / Abroad programs (ws.sustech.edu.cn)."""


@cli.command(name="list", help="List exchange programs.")
@click.option("-p", "--page", default=1, show_default=True)
@click.option("-n", "--page-size", default=10, show_default=True)
@click.option("--year", "year_code", default=None, help="Year code, e.g. 2026")
@click.option("--type", "project_type", default=None, type=int,
              help="Project type ID (1=短期, 2=长期)")
@click.option("--grade", "grade_id", default=None, type=int)
@click.option("--json", "as_json", is_flag=True, help="Emit JSON.")
def list_cmd(page, page_size, year_code, project_type, grade_id, as_json) -> None:
    """List exchange programs with optional filters."""
    result = list_programs(
        page=page,
        page_size=page_size,
        year_code=year_code,
        project_type=project_type,
        grade_id=grade_id,
    )
    if as_json:
        click.echo(json.dumps(result, ensure_ascii=False, indent=2))
        return
    click.echo(f"\n📋 第 {result['page']} 页 / 共 {result['record_count']} 个项目")
    for p in result["programs"]:
        click.echo("")
        _ws_print_program(p)


@cli.command(name="filters")
def filters_cmd():
    """List official WS filter keys, IDs and labels."""
    from .programs import filter_options
    click.echo(json.dumps(filter_options(), ensure_ascii=False, indent=2))


@cli.command(name="search", help="Search programs by keyword.")
@click.argument("query")
@click.option("--year", default="", help="Catalog year")
@click.option("--region", default="", help="Exact region label from the catalog")
@click.option("--type-text", "project_type", default="", help="Exact project-type label")
@click.option("--appliable-only", is_flag=True, help="Only server-reported available applications")
@click.option("-p", "--page", default=1, show_default=True)
@click.option("-n", "--page-size", default=10, show_default=True)
@click.option("--json", "as_json", is_flag=True, help="Emit JSON.")
@click.option("--filter", "filters", multiple=True, nargs=2, metavar="KEY ID",
              help="Official filter from ws filters. Repeat to combine.")
def search_cmd(filters, query, page, page_size, as_json, year, region, project_type, appliable_only) -> None:
    """Search programs by keyword."""
    from .programs import FILTER_PATHS
    if set(dict(filters)) - FILTER_PATHS.keys():
        raise click.BadParameter("Unknown WS key. See ws filters.")
    result = search_programs(query, official_filters=dict(filters), page=page, page_size=page_size, year=year, region=region,
                             project_type=project_type, appliable_only=appliable_only)
    if as_json:
        click.echo(json.dumps(result, ensure_ascii=False, indent=2))
        return
    click.echo(f"\n🔍 '{query}' → {result['record_count']} 个结果")
    for p in result["programs"]:
        click.echo("")
        _ws_print_program(p)


@cli.command(name="show", help="Show full detail for a program ID.")
@click.argument("program_id", type=int)
@click.option("--json", "as_json", is_flag=True, help="Emit JSON.")
def show_cmd(program_id, as_json) -> None:
    """Show full detail for a program ID."""
    d = get_program_detail(program_id)
    if d is None:
        click.echo(f"❌ project {program_id} not found", err=True)
        raise SystemExit(1)
    if as_json:
        click.echo(json.dumps(d, ensure_ascii=False, indent=2))
        return
    _ws_print_detail(d)


@cli.command(name="count", help="Total program count (with optional filters).")
@click.option("--year", "year_code", default=None)
@click.option("--type", "project_type", default=None, type=int)
@click.option("--keywords", default=None)
def count_cmd(year_code, project_type, keywords) -> None:
    """Total program count (with optional filters)."""
    click.echo(f"{get_count(year_code=year_code, project_type=project_type, keywords=keywords)} 个项目")


if __name__ == "__main__":
    cli()
