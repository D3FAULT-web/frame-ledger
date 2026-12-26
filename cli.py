import asyncio
import json
from pathlib import Path

import typer
from rich.console import Console
from rich.progress import Progress

from engine import Invalid, audit, load, simulate

cli = typer.Typer(help="Compare iframe sandbox contracts in local snapshots.")


@cli.command()
def fixture():
    """Print the four synthetic pairs as JSON Lines."""
    typer.echo(simulate().decode(), nl=False)


@cli.command()
def scan(
    file: Path | None = None,
    simulate_mode: bool = typer.Option(False, "--simulate"),
    workers: int = typer.Option(4, min=1, max=8),
    as_json: bool = typer.Option(False, "--json"),
    gate: bool = False,
):
    """Compare a file or the built-in dataset. Gate returns 1 on review."""
    if bool(file) == simulate_mode:
        raise typer.BadParameter("Choose exactly one of --file or --simulate")
    try:
        raw = simulate() if simulate_mode else load(file)
        with Progress(
            console=Console(stderr=True), disable=as_json, transient=True
        ) as progress:
            task = progress.add_task("Comparing snapshots", total=None)

            def tick(total):
                progress.update(task, total=total, advance=1)

            report = asyncio.run(audit(raw, workers, tick))
    except (Invalid, OSError, ValueError) as exc:
        typer.echo(
            str(exc) if isinstance(exc, Invalid) else "Cannot read input", err=True
        )
        raise typer.Exit(2) from exc
    if as_json:
        typer.echo(json.dumps(report, sort_keys=True))
    else:
        out = Console()
        out.print(
            f"{report['pages']} pages   {report['slots']} slots   {report['reviews']} reviews",
            style="bold cyan",
        )
        for page in report["results"]:
            for slot in page["slots"]:
                status = "REVIEW" if slot["review"] else "INFO"
                out.print(
                    f"{status:7} {page['page']} / {slot['slot']}   {slot['state']}",
                    style="yellow" if slot["review"] else "green",
                    markup=False,
                )
    if gate and report["reviews"]:
        raise typer.Exit(1)


if __name__ == "__main__":
    cli()
