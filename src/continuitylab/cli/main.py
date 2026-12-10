"""ContinuityLab command-line interface (placeholder until Milestone 2)."""
import click

@click.group()
@click.version_option(package_name="continuitylab")
def cli() -> None:
    """ContinuityLab — detect behavioural regressions across game versions."""

@cli.command()
def hello() -> None:
    """Verify the CLI is installed and operational."""
    click.echo("continuitylab CLI operational")

if __name__ == "__main__":
    cli()
