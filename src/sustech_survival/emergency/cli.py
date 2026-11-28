"""Read-only emergency commands; all data is packaged and available offline."""

import json

import click

from .. import emergency


@click.group(name="emergency", help="Offline emergency guides and verified-source handoffs.")
def emergency_cmd():
    pass


@emergency_cmd.command(name="list", help="List emergency situations without signing in.")
@click.option("--language", "-l", type=click.Choice(emergency.LANGUAGES), default="en")
@click.option("--category", type=click.Choice(["aid", "fire", "police", "disaster", "campus"]))
@click.option("--query", default="")
@click.option("--json", "as_json", is_flag=True)
def list_guides(language, category, query, as_json):
    rows = emergency.guides(language=language, category=category, query=query)
    if as_json:
        click.echo(json.dumps(rows, ensure_ascii=False))
    else:
        for row in rows:
            click.echo(f"{row['id']}: {row['title']} ({row['category']})")


@emergency_cmd.command(name="show", help="Show three steps and contact numbers for one situation.")
@click.argument("identifier")
@click.option("--language", "-l", type=click.Choice(emergency.LANGUAGES), default="en")
@click.option("--json", "as_json", is_flag=True)
@click.option(
    "--reading",
    "as_reading",
    is_flag=True,
    help="Show one action per page with decision destinations.",
)
def show_guide(identifier, language, as_json, as_reading):
    try:
        row = (emergency.reading if as_reading else emergency.guide)(identifier, language=language)
    except ValueError as error:
        raise click.ClickException(str(error)) from error
    if as_json:
        click.echo(json.dumps(row, ensure_ascii=False))
        return
    click.echo(row["title"])
    if as_reading:
        for page in row["flow"]:
            click.echo(f"\n[{identifier}#{page['id']}] {page['title']}\n{page['body']}")
            if contact := page.get("call"):
                person = next(c for c in row["contacts"] if c["id"] == contact)
                click.echo(f"{person['name']}: {person['phone']}")
                click.echo(
                    emergency.speech(identifier, contact, page=page["id"], language=language)
                )
            for extra in page.get("calls", []):
                person = next(c for c in row["contacts"] if c["id"] == extra["contact"])
                click.echo(f"{extra['label']}: {person['name']} {person['phone']}")
            for choice in page.get("choices", []):
                click.echo(f"  {choice['label']} -> {choice['target']}")
            if target := page.get("next"):
                click.echo(f"  -> {target}")
        return
    for index, step in enumerate(row["steps"], 1):
        click.echo(f"{index}. {step}")
    for contact in row["contacts"]:
        click.echo(f"{contact['name']}: {contact['phone']}")
    for source in row["sources"]:
        click.echo(f"{source['title']}: {source['url']}")
