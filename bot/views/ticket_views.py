"""
Ticket control views — the main UI components inside each ticket channel.
Includes the Claim button, Close button, and the Actions select menu.
"""

from __future__ import annotations

from typing import Optional

import discord

from bot.config import Priority, TicketStatus, AuditEvent, get_config
from bot.utils.logger import get_logger

log = get_logger(__name__)
cfg = get_config()

# ── Action option keys ─────────────────────────────────────────────────────────
ACT_RENAME = "rename"
ACT_ADD_USER = "add_user"
ACT_REMOVE_USER = "remove_user"
ACT_CHANGE_PRIORITY = "change_priority"
ACT_TRANSFER = "transfer"
ACT_TRANSCRIPT = "transcript"
ACT_DELETE = "delete"
ACT_VIEW_NOTES = "view_notes"
ACT_MANAGE_NOTES = "manage_notes"


class TicketControlView(discord.ui.View):
    """
    Main ticket control view — rendered at the top of every ticket channel.
    Contains: [🎯 Claim] [✅ Close] [⚙️ Actions ▾]
    """

    def __init__(self, ticket: dict) -> None:
        super().__init__(timeout=None)  # Persistent view
        self._ticket = ticket

        # Claim button
        self.claim_btn = ClaimButton(ticket=ticket)
        self.add_item(self.claim_btn)

        # Close button
        self.add_item(CloseButton(ticket=ticket))

        # Actions select menu
        self.add_item(ActionsSelect(ticket=ticket))

    @classmethod
    def custom_id_prefix(cls) -> str:
        return "ticket_ctrl"


class ClaimButton(discord.ui.Button):
    def __init__(self, ticket: dict) -> None:
        already_claimed = bool(ticket.get("claimer_id"))
        super().__init__(
            label="Claim" if not already_claimed else "Claimed",
            emoji="🎯",
            style=discord.ButtonStyle.primary if not already_claimed else discord.ButtonStyle.secondary,
            disabled=already_claimed,
            custom_id=f"claim_{ticket['ticket_id']}",
        )
        self._ticket = ticket

    async def callback(self, interaction: discord.Interaction) -> None:
        from bot.database.connection import init_mongo
        from bot.services.ticket_service import TicketService
        from bot.services.staff_service import StaffService
        from bot.services.audit_service import AuditService
        from bot.database.repositories.ticket_repo import TicketRepository
        from bot.database.repositories.guild_repo import GuildRepository
        from bot.utils import embeds as E
        import bot.utils.permissions as P

        db = await init_mongo()
        guild_repo = GuildRepository(db)
        ticket_repo = TicketRepository(db)
        guild_config = await guild_repo.get_dict(interaction.guild.id)
        if not guild_config:
            await interaction.response.send_message(embed=E.error("Not configured", "Bot not set up."), ephemeral=True)
            return

        member = interaction.user

        if not P.can_claim_ticket(member, guild_config):
            await interaction.response.send_message(
                embed=E.error("No Permission", "Only support staff can claim tickets."), ephemeral=True
            )
            return

        # Refresh ticket from DB
        ticket = await ticket_repo.get_by_channel(interaction.channel.id)
        if not ticket:
            await interaction.response.send_message(embed=E.error("Error", "Ticket not found."), ephemeral=True)
            return

        if ticket.get("claimer_id") and ticket["claimer_id"] != member.id:
            existing = interaction.guild.get_member(ticket["claimer_id"])
            name = existing.display_name if existing else f"<@{ticket['claimer_id']}>"
            await interaction.response.send_message(
                embed=E.warning("Already Claimed", f"This ticket has already been claimed by **{name}**."),
                ephemeral=True,
            )
            return

        # Claim!
        svc = TicketService(db, interaction.client)
        success = await svc.claim_ticket(interaction.channel, ticket, member)
        if not success:
            await interaction.response.send_message(embed=E.error("Error", "Could not claim ticket."), ephemeral=True)
            return

        # Update staff stats
        staff_svc = StaffService(db)
        await staff_svc.on_ticket_claimed(
            guild_id=interaction.guild.id,
            claimer=member,
            ticket_created_at=ticket["created_at"],
        )

        # Audit log
        audit_svc = AuditService(db, interaction.client)
        await audit_svc.log(
            guild_id=interaction.guild.id,
            event_type=AuditEvent.TICKET_CLAIM,
            description=f"{member.mention} claimed ticket #{ticket['ticket_id']:04d}",
            actor=member,
            ticket_id=ticket["ticket_id"],
        )

        # Disable claim button and show countdown ephemerally (staff only)
        self.disabled = True
        self.label = "Claimed"
        self.style = discord.ButtonStyle.secondary
        await interaction.response.edit_message(view=self.view)

        # Show countdown to the claimer (ephemeral, staff-only)
        from bot.config import get_config
        cfg = get_config()
        hours_remaining = cfg.UNCLAIMED_TICKET_HOURS  # Reset since now claimed
        countdown_embed = E.staff_claim_countdown(ticket, hours_remaining)
        await interaction.followup.send(embed=countdown_embed, ephemeral=True)


class CloseButton(discord.ui.Button):
    def __init__(self, ticket: dict) -> None:
        super().__init__(
            label="Close",
            emoji="✅",
            style=discord.ButtonStyle.success,
            custom_id=f"close_{ticket['ticket_id']}",
        )
        self._ticket = ticket

    async def callback(self, interaction: discord.Interaction) -> None:
        from bot.database.connection import init_mongo
        from bot.database.repositories.ticket_repo import TicketRepository
        from bot.database.repositories.guild_repo import GuildRepository
        from bot.services.ticket_service import TicketService
        from bot.services.staff_service import StaffService
        from bot.services.audit_service import AuditService
        from bot.utils import embeds as E
        import bot.utils.permissions as P

        db = await init_mongo()
        guild_repo = GuildRepository(db)
        ticket_repo = TicketRepository(db)
        guild_config = await guild_repo.get_dict(interaction.guild.id)

        ticket = await ticket_repo.get_by_channel(interaction.channel.id)
        if not ticket:
            await interaction.response.send_message(embed=E.error("Error", "Ticket not found."), ephemeral=True)
            return

        member = interaction.user
        if not P.can_close_ticket(member, guild_config or {}, ticket):
            await interaction.response.send_message(
                embed=E.error("No Permission", "You don't have permission to close this ticket."), ephemeral=True
            )
            return

        await interaction.response.defer()

        svc = TicketService(db, interaction.client)
        await svc.close_ticket(interaction.channel, ticket, member, guild_config or {})

        # Staff stats update
        if claimer_id := ticket.get("claimer_id"):
            staff_svc = StaffService(db)
            await staff_svc.on_ticket_resolved(
                guild_id=interaction.guild.id,
                claimer_id=claimer_id,
                ticket_created_at=ticket["created_at"],
            )

        audit_svc = AuditService(db, interaction.client)
        await audit_svc.log(
            guild_id=interaction.guild.id,
            event_type=AuditEvent.TICKET_CLOSE,
            description=f"{member.mention} closed ticket #{ticket['ticket_id']:04d}",
            actor=member,
            ticket_id=ticket["ticket_id"],
        )


class ActionsSelect(discord.ui.Select):
    def __init__(self, ticket: dict) -> None:
        options = [
            discord.SelectOption(label="Rename Ticket", value=ACT_RENAME, emoji="✏️"),
            discord.SelectOption(label="Add User", value=ACT_ADD_USER, emoji="➕"),
            discord.SelectOption(label="Remove User", value=ACT_REMOVE_USER, emoji="➖"),
            discord.SelectOption(label="Change Priority", value=ACT_CHANGE_PRIORITY, emoji="🔼"),
            discord.SelectOption(label="Transfer Ticket", value=ACT_TRANSFER, emoji="🔀"),
            discord.SelectOption(label="Generate Transcript", value=ACT_TRANSCRIPT, emoji="📄"),
            discord.SelectOption(label="Delete Ticket", value=ACT_DELETE, emoji="🗑️"),
            discord.SelectOption(label="View Internal Notes", value=ACT_VIEW_NOTES, emoji="📝"),
            discord.SelectOption(label="Manage Notes", value=ACT_MANAGE_NOTES, emoji="🗒️"),
        ]
        super().__init__(
            placeholder="⚙️  Actions",
            options=options,
            custom_id=f"actions_{ticket['ticket_id']}",
            min_values=1,
            max_values=1,
        )
        self._ticket = ticket

    async def callback(self, interaction: discord.Interaction) -> None:
        action = self.values[0]
        from bot.database.connection import init_mongo
        from bot.database.repositories.guild_repo import GuildRepository
        from bot.database.repositories.ticket_repo import TicketRepository
        from bot.utils import embeds as E
        import bot.utils.permissions as P

        db = await init_mongo()
        guild_repo = GuildRepository(db)
        ticket_repo = TicketRepository(db)
        guild_config = await guild_repo.get_dict(interaction.guild.id) or {}
        ticket = await ticket_repo.get_by_channel(interaction.channel.id)
        if not ticket:
            await interaction.response.send_message(embed=E.error("Error", "Ticket not found."), ephemeral=True)
            return

        member = interaction.user

        # ── Rename ────────────────────────────────────────────────────────────
        if action == ACT_RENAME:
            if not P.can_rename_ticket(member, guild_config):
                await interaction.response.send_message(embed=E.error("No Permission", "Staff only."), ephemeral=True)
                return
            from bot.modals.staff_modals import RenameTicketModal
            modal = RenameTicketModal()
            await interaction.response.send_modal(modal)
            await modal.wait()
            if modal.result:
                from bot.services.ticket_service import TicketService
                from bot.services.audit_service import AuditService
                svc = TicketService(db, interaction.client)
                await svc.rename_ticket(interaction.channel, modal.result)
                audit = AuditService(db, interaction.client)
                await audit.log(
                    guild_id=interaction.guild.id,
                    event_type=AuditEvent.TICKET_RENAME,
                    description=f"{member.mention} renamed ticket to `{modal.result}`",
                    actor=member,
                    ticket_id=ticket["ticket_id"],
                )

        # ── Add User ──────────────────────────────────────────────────────────
        elif action == ACT_ADD_USER:
            if not P.can_add_user(member, guild_config):
                await interaction.response.send_message(embed=E.error("No Permission", "Staff only."), ephemeral=True)
                return
            await interaction.response.send_message(
                embed=E.info("Add User", "Mention a user in this channel to add them."), ephemeral=True
            )

        # ── Remove User ───────────────────────────────────────────────────────
        elif action == ACT_REMOVE_USER:
            if not P.can_remove_user(member, guild_config):
                await interaction.response.send_message(embed=E.error("No Permission", "Staff only."), ephemeral=True)
                return
            view = RemoveUserView(ticket=ticket)
            await interaction.response.send_message(
                embed=E.info("Remove User", "Select a user to remove from this ticket."),
                view=view,
                ephemeral=True,
            )

        # ── Change Priority ────────────────────────────────────────────────────
        elif action == ACT_CHANGE_PRIORITY:
            if not P.can_change_priority(member, guild_config):
                await interaction.response.send_message(embed=E.error("No Permission", "Moderator+ only."), ephemeral=True)
                return
            view = PrioritySelectView(ticket=ticket)
            await interaction.response.send_message(
                embed=E.info("Change Priority", "Select a new priority for this ticket."),
                view=view,
                ephemeral=True,
            )

        # ── Transfer ───────────────────────────────────────────────────────────
        elif action == ACT_TRANSFER:
            if not P.can_transfer_ticket(member, guild_config, ticket):
                await interaction.response.send_message(
                    embed=E.error("No Permission", "Only the current claimer or an admin can transfer."), ephemeral=True
                )
                return
            from bot.services.ticket_service import TicketService
            from bot.services.staff_service import StaffService
            from bot.services.audit_service import AuditService
            svc = TicketService(db, interaction.client)
            await svc.request_transfer(interaction.channel, ticket, member)
            staff_svc = StaffService(db)
            await staff_svc.on_transfer_initiated(interaction.guild.id, member.id)
            audit = AuditService(db, interaction.client)
            await audit.log(
                guild_id=interaction.guild.id,
                event_type=AuditEvent.STAFF_TRANSFER_REQUEST,
                description=f"{member.mention} requested a transfer for ticket #{ticket['ticket_id']:04d}",
                actor=member,
                ticket_id=ticket["ticket_id"],
            )
            await interaction.response.send_message(
                embed=E.success("Transfer Requested", "Other staff can now accept this ticket."), ephemeral=True
            )

        # ── Transcript ────────────────────────────────────────────────────────
        elif action == ACT_TRANSCRIPT:
            if not P.can_generate_transcript(member, guild_config, ticket):
                await interaction.response.send_message(embed=E.error("No Permission", "Staff only."), ephemeral=True)
                return
            from bot.services.transcript_service import TranscriptService
            from bot.services.audit_service import AuditService
            await interaction.response.defer(ephemeral=True)
            ts_svc = TranscriptService(db)
            path = await ts_svc.generate(interaction.channel, ticket, interaction.guild)
            if path:
                audit = AuditService(db, interaction.client)
                await audit.log(
                    guild_id=interaction.guild.id,
                    event_type=AuditEvent.TRANSCRIPT_GENERATED,
                    description=f"Transcript generated for ticket #{ticket['ticket_id']:04d} by {member.mention}",
                    actor=member,
                    ticket_id=ticket["ticket_id"],
                )
                await interaction.followup.send(
                    embed=E.success("Transcript Generated", f"Transcript saved to `{path}`."), ephemeral=True
                )
            else:
                await interaction.followup.send(embed=E.error("Failed", "Could not generate transcript."), ephemeral=True)

        # ── Delete ─────────────────────────────────────────────────────────────
        elif action == ACT_DELETE:
            if not P.can_delete_ticket(member, guild_config):
                await interaction.response.send_message(embed=E.error("No Permission", "Moderator+ only."), ephemeral=True)
                return
            view = ConfirmDeleteView(ticket=ticket)
            await interaction.response.send_message(
                embed=E.warning("Confirm Delete", "Are you sure you want to **permanently delete** this ticket?"),
                view=view,
                ephemeral=True,
            )

        # ── View Notes ─────────────────────────────────────────────────────────
        elif action == ACT_VIEW_NOTES:
            if not P.can_view_internal_notes(member, guild_config):
                await interaction.response.send_message(embed=E.error("No Permission", "Staff only."), ephemeral=True)
                return
            notes = ticket.get("notes", [])
            embed = E.internal_notes(notes, ticket["ticket_id"])
            await interaction.response.send_message(embed=embed, ephemeral=True)

        # ── Manage Notes ───────────────────────────────────────────────────────
        elif action == ACT_MANAGE_NOTES:
            if not P.can_manage_notes(member, guild_config):
                await interaction.response.send_message(embed=E.error("No Permission", "Staff only."), ephemeral=True)
                return
            from bot.modals.staff_modals import AddNoteModal
            modal = AddNoteModal()
            await interaction.response.send_modal(modal)
            await modal.wait()
            if modal.result:
                from bot.services.ticket_service import TicketService
                from bot.services.audit_service import AuditService
                svc = TicketService(db, interaction.client)
                await svc.add_note(interaction.channel.id, member, modal.result)
                audit = AuditService(db, interaction.client)
                await audit.log(
                    guild_id=interaction.guild.id,
                    event_type=AuditEvent.NOTE_ADDED,
                    description=f"{member.mention} added a note to ticket #{ticket['ticket_id']:04d}",
                    actor=member,
                    ticket_id=ticket["ticket_id"],
                    post_to_channel=False,
                )
                await interaction.followup.send(
                    embed=E.success("Note Added", "Your internal note has been saved."), ephemeral=True
                )

        # Reset select
        self.values.clear()


# ── Helper sub-views ──────────────────────────────────────────────────────────

class PrioritySelectView(discord.ui.View):
    def __init__(self, ticket: dict) -> None:
        super().__init__(timeout=60)
        self.add_item(PriorityDropdown(ticket=ticket))


class PriorityDropdown(discord.ui.Select):
    def __init__(self, ticket: dict) -> None:
        options = [
            discord.SelectOption(label="⚪ Low", value=Priority.LOW),
            discord.SelectOption(label="🔵 Normal", value=Priority.NORMAL),
            discord.SelectOption(label="🟡 High", value=Priority.HIGH),
            discord.SelectOption(label="🟠 Urgent", value=Priority.URGENT),
            discord.SelectOption(label="🔴 Critical", value=Priority.CRITICAL),
        ]
        super().__init__(placeholder="Select priority", options=options)
        self._ticket = ticket

    async def callback(self, interaction: discord.Interaction) -> None:
        new_priority = self.values[0]
        from bot.database.connection import init_mongo
        from bot.services.ticket_service import TicketService
        from bot.services.audit_service import AuditService

        db = await init_mongo()
        svc = TicketService(db, interaction.client)
        await svc.set_priority(interaction.channel, self._ticket, new_priority, interaction.user)

        audit = AuditService(db, interaction.client)
        await audit.log(
            guild_id=interaction.guild.id,
            event_type=AuditEvent.PRIORITY_CHANGE,
            description=f"{interaction.user.mention} changed priority to {Priority.LABELS.get(new_priority)}",
            actor=interaction.user,
            ticket_id=self._ticket["ticket_id"],
        )

        from bot.utils import embeds as E
        await interaction.response.send_message(
            embed=E.success("Priority Updated", f"Priority set to **{Priority.LABELS.get(new_priority)}**."),
            ephemeral=True,
        )
        self.view.stop()


class RemoveUserView(discord.ui.View):
    def __init__(self, ticket: dict) -> None:
        super().__init__(timeout=60)
        self._ticket = ticket

    @discord.ui.button(label="Remove User by Mention", emoji="➖", style=discord.ButtonStyle.danger)
    async def remove_btn(self, button: discord.ui.Button, interaction: discord.Interaction) -> None:
        from bot.utils import embeds as E
        await interaction.response.send_message(
            embed=E.info("Remove User", "Reply with the user's mention or ID in this channel."),
            ephemeral=True,
        )
        self.stop()


class ConfirmDeleteView(discord.ui.View):
    def __init__(self, ticket: dict) -> None:
        super().__init__(timeout=30)
        self._ticket = ticket

    @discord.ui.button(label="Yes, Delete", emoji="🗑️", style=discord.ButtonStyle.danger)
    async def confirm(self, button: discord.ui.Button, interaction: discord.Interaction) -> None:
        from bot.database.connection import init_mongo
        from bot.database.repositories.ticket_repo import TicketRepository
        from bot.services.audit_service import AuditService
        from bot.utils import embeds as E

        db = await init_mongo()
        ticket_repo = TicketRepository(db)
        await ticket_repo.delete(interaction.channel.id)

        audit = AuditService(db, interaction.client)
        await audit.log(
            guild_id=interaction.guild.id,
            event_type=AuditEvent.TICKET_DELETE,
            description=f"{interaction.user.mention} deleted ticket #{self._ticket['ticket_id']:04d}",
            actor=interaction.user,
            ticket_id=self._ticket["ticket_id"],
        )

        await interaction.response.send_message(
            embed=E.warning("Deleting", "Channel will be deleted in 5 seconds…"), ephemeral=True
        )
        import asyncio
        await asyncio.sleep(5)
        await interaction.channel.delete(reason=f"Ticket deleted by {interaction.user}")
        self.stop()

    @discord.ui.button(label="Cancel", style=discord.ButtonStyle.secondary)
    async def cancel(self, button: discord.ui.Button, interaction: discord.Interaction) -> None:
        from bot.utils import embeds as E
        await interaction.response.send_message(embed=E.info("Cancelled", "Deletion cancelled."), ephemeral=True)
        self.stop()
