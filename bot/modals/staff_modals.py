"""
Staff action modals — for notes, rename, custom messages, etc.
"""

from __future__ import annotations

import discord


class AddNoteModal(discord.ui.Modal):
    """Modal for adding an internal staff note to a ticket."""

    note_content = discord.ui.InputText(
        label="Internal Note",
        placeholder="Add a private note visible only to staff…",
        style=discord.InputTextStyle.long,
        required=True,
        max_length=1000,
    )

    def __init__(self) -> None:
        super().__init__(title="Add Internal Note")
        self._result: str | None = None

    async def callback(self, interaction: discord.Interaction) -> None:
        self._result = self.note_content.value.strip()
        await interaction.response.defer()

    @property
    def result(self) -> str | None:
        return self._result


class RenameTicketModal(discord.ui.Modal):
    """Modal to rename a ticket channel."""

    new_name = discord.ui.InputText(
        label="New Channel Name",
        placeholder="e.g. billing-invoice-dispute",
        required=True,
        max_length=90,
    )

    def __init__(self) -> None:
        super().__init__(title="Rename Ticket")
        self._result: str | None = None

    async def callback(self, interaction: discord.Interaction) -> None:
        self._result = self.new_name.value.strip()
        await interaction.response.defer()

    @property
    def result(self) -> str | None:
        return self._result


class ReminderMessageModal(discord.ui.Modal):
    """Optional custom message to include with a DM reminder."""

    custom_message = discord.ui.InputText(
        label="Custom Reminder Message (optional)",
        placeholder="Add a personalised note to the reminder DM…",
        style=discord.InputTextStyle.long,
        required=False,
        max_length=500,
    )

    def __init__(self) -> None:
        super().__init__(title="Send Reminder")
        self._result: str = ""

    async def callback(self, interaction: discord.Interaction) -> None:
        self._result = (self.custom_message.value or "").strip()
        await interaction.response.defer()

    @property
    def result(self) -> str:
        return self._result


class SatisfactionFeedbackModal(discord.ui.Modal):
    """Modal for customer written feedback after rating."""

    feedback = discord.ui.InputText(
        label="Leave a comment (optional)",
        placeholder="Tell us about your experience…",
        style=discord.InputTextStyle.long,
        required=False,
        max_length=500,
    )

    def __init__(self, rating: int, ticket: dict, guild_id: int, bot: discord.Bot) -> None:
        super().__init__(title="Support Feedback")
        self._rating = rating
        self._ticket = ticket
        self._guild_id = guild_id
        self._bot = bot

    async def callback(self, interaction: discord.Interaction) -> None:
        await interaction.response.defer(ephemeral=True)
        feedback_text = (self.feedback.value or "").strip()
        await self._save_satisfaction(interaction, feedback_text)

    async def _save_satisfaction(self, interaction: discord.Interaction, feedback: str) -> None:
        from bot.database.connection import init_mongo
        from bot.database.models import Satisfaction
        from bot.services.staff_service import StaffService
        from bot.services.audit_service import AuditService
        from bot.config import AuditEvent
        from bot.utils import embeds as E

        db = await init_mongo()
        satisfaction = Satisfaction(
            guild_id=self._guild_id,
            ticket_id=self._ticket["ticket_id"],
            creator_id=interaction.user.id,
            staff_id=self._ticket.get("claimer_id"),
            rating=self._rating,
            feedback=feedback,
        )
        await db["satisfaction"].insert_one(satisfaction.to_dict())

        # Update staff stats
        if claimer_id := self._ticket.get("claimer_id"):
            staff_svc = StaffService(db)
            await staff_svc.on_satisfaction_received(self._guild_id, claimer_id, self._rating)

        audit_svc = AuditService(db, self._bot)
        await audit_svc.log(
            guild_id=self._guild_id,
            event_type=AuditEvent.SATISFACTION_SUBMITTED,
            description=f"Satisfaction survey: {self._rating}⭐ for ticket #{self._ticket['ticket_id']:04d}",
            actor=interaction.user,
            ticket_id=self._ticket["ticket_id"],
        )

        embed = E.satisfaction_received(self._rating, feedback)
        await interaction.followup.send(embed=embed, ephemeral=True)
