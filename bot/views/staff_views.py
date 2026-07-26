"""
Staff-related views — transfer approval, ticket panel, and leaderboard.
"""

from __future__ import annotations

import discord

from bot.config import AuditEvent, TicketCategory
from bot.utils.logger import get_logger

log = get_logger(__name__)


class TransferAcceptView(discord.ui.View):
    """
    View posted in a ticket channel when a transfer is requested.
    Eligible staff can click 'Accept' to take ownership.
    """

    def __init__(self, ticket: dict, requester: discord.Member) -> None:
        super().__init__(timeout=3600)  # 1 hour
        self._ticket = ticket
        self._requester = requester

    @discord.ui.button(label="Accept Transfer", emoji="✅", style=discord.ButtonStyle.success)
    async def accept_btn(self, button: discord.ui.Button, interaction: discord.Interaction) -> None:
        from bot.database.connection import init_mongo
        from bot.database.repositories.guild_repo import GuildRepository
        from bot.services.ticket_service import TicketService
        from bot.services.staff_service import StaffService
        from bot.services.audit_service import AuditService
        from bot.utils import embeds as E
        import bot.utils.permissions as P

        db = await init_mongo()
        guild_repo = GuildRepository(db)
        guild_config = await guild_repo.get_dict(interaction.guild.id) or {}

        if not P.can_accept_transfer(interaction.user, guild_config):
            await interaction.response.send_message(
                embed=E.error("No Permission", "Only support staff can accept transfers."), ephemeral=True
            )
            return

        if interaction.user.id == self._requester.id:
            await interaction.response.send_message(
                embed=E.error("Invalid", "You cannot accept your own transfer request."), ephemeral=True
            )
            return

        svc = TicketService(db, interaction.client)
        await svc.accept_transfer(interaction.channel, self._ticket, interaction.user)

        staff_svc = StaffService(db)
        await staff_svc.on_transfer_accepted(interaction.guild.id, interaction.user.id)

        audit = AuditService(db, interaction.client)
        await audit.log(
            guild_id=interaction.guild.id,
            event_type=AuditEvent.STAFF_TRANSFER_ACCEPT,
            description=(
                f"{interaction.user.mention} accepted transfer of "
                f"ticket #{self._ticket['ticket_id']:04d} from {self._requester.mention}"
            ),
            actor=interaction.user,
            ticket_id=self._ticket["ticket_id"],
        )

        button.disabled = True
        for child in self.children:
            child.disabled = True
        await interaction.response.edit_message(view=self)
        self.stop()

    @discord.ui.button(label="Decline", emoji="❌", style=discord.ButtonStyle.danger)
    async def decline_btn(self, button: discord.ui.Button, interaction: discord.Interaction) -> None:
        from bot.database.connection import init_mongo
        from bot.database.repositories.ticket_repo import TicketRepository
        from bot.services.audit_service import AuditService
        from bot.utils import embeds as E

        db = await init_mongo()
        ticket_repo = TicketRepository(db)
        await ticket_repo.set_transfer_pending(interaction.channel.id, False)

        audit = AuditService(db, interaction.client)
        await audit.log(
            guild_id=interaction.guild.id,
            event_type=AuditEvent.STAFF_TRANSFER_REJECT,
            description=f"{interaction.user.mention} declined the transfer for ticket #{self._ticket['ticket_id']:04d}",
            actor=interaction.user,
            ticket_id=self._ticket["ticket_id"],
        )

        for child in self.children:
            child.disabled = True
        await interaction.response.edit_message(view=self)
        await interaction.followup.send(
            embed=E.info("Transfer Declined", f"{interaction.user.mention} declined the transfer request."),
        )
        self.stop()


class TicketPanelView(discord.ui.View):
    """
    The main ticket panel view — contains the category select menu.
    This is persistent and lives in the ticket panel channel.
    """

    def __init__(self, guild_config: dict, bot: discord.Bot) -> None:
        super().__init__(timeout=None)
        self.add_item(CategorySelectMenu(guild_config=guild_config, bot=bot))


class CategorySelectMenu(discord.ui.Select):
    def __init__(self, guild_config: dict, bot: discord.Bot) -> None:
        self._guild_config = guild_config
        self._bot = bot
        options = [
            discord.SelectOption(
                label=meta["label"].split(" ", 1)[1],
                value=key,
                emoji=meta["emoji"],
                description=meta["description"][:100],
            )
            for key, meta in TicketCategory.META.items()
        ]
        super().__init__(
            placeholder="📂  Select a support category to open a ticket…",
            options=options,
            min_values=1,
            max_values=1,
            custom_id="ticket_category_select",
        )

    async def callback(self, interaction: discord.Interaction) -> None:
        from bot.modals.ticket_modals import get_modal

        category_key = self.values[0]
        modal = get_modal(category_key, self._guild_config, self._bot)
        await interaction.response.send_modal(modal)
        self.values.clear()
