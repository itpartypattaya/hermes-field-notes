"""Hermes plugin: the skill and the `hermes field-notes` command."""

from pathlib import Path

SKILL = "hermes-field-notes"


def register(ctx):
    from . import command

    ctx.register_skill(SKILL, Path(__file__).resolve().parent / "skills" / SKILL / "SKILL.md")
    ctx.register_cli_command(name="field-notes", help="Publish the field notes dashboard to Telegram",
                             setup_fn=command.setup, handler_fn=command.run)
