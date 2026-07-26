"""
Satisfaction survey views — star rating buttons sent to customers after ticket closure.
"""

from __future__ import annotations

import discord

from bot.utils.logger import get_logger

log = get_logger(__name__)


class SatisfactionView(discord.ui.View):
    """
    Star rating view sent to the ticket creator after closure.
    Shows 5 star buttons; selecting one opens the feedback modal.
    """

    def __init__(self, ticket: dict, guild_id: int) -> None:
        super().__init__(timeout=86400)  # 24 hours
        self._ticket = ticket
        self._guild_id = guild_id
        self._responded = False

        # Dynamically add star buttons
        for stars in range(1, 6):
            self.add_item(StarButton(stars=stars, ticket=ticket, guild_id=guild_id))


class StarButton(discord.ui.Button):
    STAR_LABELS = {1: "⭐", 2: "⭐⭐", 3: "⭐⭐⭐", 4: "⭐⭐⭐⭐", 5: "⭐⭐⭐⭐⭐"}
    STAR_STYLES = {
        1: discord.ButtonStyle.danger,
        2: discord.ButtonStyle.danger,
        3: discord.ButtonStyle.secondary,
        4: discord.ButtonStyle.primary,
        5: discord.ButtonStyle.success,
    }

    def __init__(self, stars: int, ticket: dict, guild_id: int) -> None:
        super().__init__(
            label=str(stars),
            emoji="⭐",
            style=self.STAR_STYLES[stars],
            custom_id=f"sat_star_{ticket['ticket_id']}_{stars}",
        )
        self._stars = stars
        self._ticket = ticket
        self._guild_id = guild_id

    async def callback(self, interaction: discord.Interaction) -> None:
        if interaction.user.id != self._ticket.get("creator_id"):
            await interaction.response.send_message(
                "Only the ticket creator can rate this experience.", ephemeral=True
            )
            return

        from bot.modals.staff_modals import SatisfactionFeedbackModal
        modal = SatisfactionFeedbackModal(
            rating=self._stars,
            ticket=self._ticket,
            guild_id=self._guild_id,
            bot=interaction.client,
        )
        await interaction.response.send_modal(modal)

        # Disable all buttons after rating
        for child in self.view.children:
            child.disabled = True
        await interaction.message.edit(view=self.view)
