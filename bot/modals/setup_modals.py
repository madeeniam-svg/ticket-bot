"""
Setup wizard modals — used during /tsetup for naming and configuration.
"""

from __future__ import annotations

import discord


class ChannelNameModal(discord.ui.Modal):
    """Ask the admin to provide a custom channel name during setup."""

    channel_name = discord.ui.InputText(
        label="Channel Name",
        placeholder="e.g. ticket-panel",
        required=True,
        max_length=90,
    )

    def __init__(self, step_title: str, default: str = "") -> None:
        super().__init__(title=step_title)
        self.channel_name.value = default
        self._result: str | None = None

    async def callback(self, interaction: discord.Interaction) -> None:
        self._result = self.channel_name.value.strip()
        await interaction.response.defer()

    @property
    def result(self) -> str | None:
        return self._result


class CategoryNameModal(discord.ui.Modal):
    """Ask the admin to provide a Discord category name during setup."""

    category_name = discord.ui.InputText(
        label="Category Name",
        placeholder="e.g. Support Tickets",
        required=True,
        max_length=90,
    )

    def __init__(self) -> None:
        super().__init__(title="Ticket Category Name")
        self._result: str | None = None

    async def callback(self, interaction: discord.Interaction) -> None:
        self._result = self.category_name.value.strip()
        await interaction.response.defer()

    @property
    def result(self) -> str | None:
        return self._result
