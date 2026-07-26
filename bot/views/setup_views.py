"""
Setup wizard views — interactive UI for the /tsetup command.
Guides administrators through role, channel, and category configuration.
"""

from __future__ import annotations

import asyncio
from typing import Optional

import discord

from bot.config import StaffRole, get_config
from bot.utils import embeds as E
from bot.utils.logger import get_logger

log = get_logger(__name__)
cfg = get_config()


class SetupWizardView(discord.ui.View):
    """
    Top-level setup wizard. Walks the admin through each configuration step.
    """

    ROLE_STEPS: list[str] = [
        StaffRole.SUPPORT,
        StaffRole.MODERATOR,
        StaffRole.ADMINISTRATOR,
        StaffRole.SENIOR_ADMIN,
        StaffRole.OWNER,
    ]

    def __init__(self, guild: discord.Guild, bot: discord.Bot) -> None:
        super().__init__(timeout=600)
        self._guild = guild
        self._bot = bot
        self._config: dict = {
            "guild_id": guild.id,
            "roles": {},
            "channels": {},
            "ticket_category_id": None,
            "setup_complete": False,
        }
        self._step_index = 0
        self._role_step_index = 0
        self._phase = "roles"  # roles → panel_channel → ticket_category → audit_log → done

    # ── Entry point ────────────────────────────────────────────────────────────

    async def start(self, interaction: discord.Interaction) -> None:
        """Send the welcome message and begin the first step."""
        embed = E.setup_welcome()
        await interaction.response.send_message(embed=embed, view=self, ephemeral=True)
        await self._advance(interaction)

    # ── Step router ───────────────────────────────────────────────────────────

    async def _advance(self, interaction: discord.Interaction) -> None:
        if self._phase == "roles":
            await self._show_role_step(interaction)
        elif self._phase == "panel_channel":
            await self._show_channel_step(interaction)
        elif self._phase == "ticket_category":
            await self._show_category_step(interaction)
        elif self._phase == "audit_log":
            await self._show_audit_step(interaction)
        elif self._phase == "done":
            await self._finalise(interaction)

    # ── Role steps ────────────────────────────────────────────────────────────

    async def _show_role_step(self, interaction: discord.Interaction) -> None:
        total_roles = len(self.ROLE_STEPS)
        role_key = self.ROLE_STEPS[self._role_step_index]
        step_num = self._role_step_index + 1
        embed = E.setup_role_step(role_key, step_num, total_roles)

        self.clear_items()
        self.add_item(RoleSelectForStep(role_key=role_key, wizard=self))
        self.add_item(AutoCreateRoleButton(role_key=role_key, wizard=self))

        try:
            await interaction.edit_original_response(embed=embed, view=self)
        except Exception:
            pass

    async def _on_role_selected(
        self,
        interaction: discord.Interaction,
        role_key: str,
        role_id: Optional[int],
    ) -> None:
        self._config["roles"][role_key] = role_id
        log.info("Role configured", role_key=role_key, role_id=role_id)

        # Move to next role or next phase
        self._role_step_index += 1
        if self._role_step_index >= len(self.ROLE_STEPS):
            self._phase = "panel_channel"
        await self._advance(interaction)

    async def _auto_create_role(
        self, interaction: discord.Interaction, role_key: str
    ) -> None:
        await interaction.response.defer()
        label = StaffRole.LABELS.get(role_key, role_key)
        emoji = StaffRole.EMOJIS.get(role_key, "")
        role_name = f"{emoji} {label}" if emoji else label

        try:
            permissions = discord.Permissions(send_messages=True, read_messages=True)
            if role_key in (StaffRole.ADMINISTRATOR, StaffRole.OWNER):
                permissions = discord.Permissions(administrator=True)

            role = await self._guild.create_role(
                name=role_name,
                reason=f"Auto-created by ticket bot setup for {role_key}",
                colour=discord.Colour.blurple(),
                permissions=permissions,
                hoist=True,
            )
            await self._on_role_selected(interaction, role_key, role.id)
        except discord.HTTPException as exc:
            log.error("Failed to auto-create role", role_key=role_key, error=str(exc))
            # Skip silently
            await self._on_role_selected(interaction, role_key, None)

    # ── Channel steps ─────────────────────────────────────────────────────────

    async def _show_channel_step(self, interaction: discord.Interaction) -> None:
        embed = E.setup_channel_step(
            step_name="🎫 Ticket Panel Channel",
            step=1,
            total=3,
            description="Choose the channel where the ticket panel (with the category select menu) will be posted.",
        )
        self.clear_items()
        self.add_item(ChannelSelectForStep(step_key="ticket_panel", wizard=self))
        self.add_item(AutoCreateChannelButton(step_key="ticket_panel", wizard=self))
        try:
            await interaction.edit_original_response(embed=embed, view=self)
        except Exception:
            pass

    async def _show_category_step(self, interaction: discord.Interaction) -> None:
        embed = E.setup_channel_step(
            step_name="📂 Ticket Category",
            step=2,
            total=3,
            description="Choose (or auto-create) the Discord **category** where ticket channels will be created.",
        )
        self.clear_items()
        self.add_item(CategorySelectForStep(wizard=self))
        self.add_item(AutoCreateCategoryButton(wizard=self))
        try:
            await interaction.edit_original_response(embed=embed, view=self)
        except Exception:
            pass

    async def _show_audit_step(self, interaction: discord.Interaction) -> None:
        embed = E.setup_channel_step(
            step_name="📜 Audit Log Channel",
            step=3,
            total=3,
            description="Choose the channel for ticket audit logs, staff actions, and bot events.",
        )
        self.clear_items()
        self.add_item(ChannelSelectForStep(step_key="audit_log", wizard=self))
        self.add_item(AutoCreateChannelButton(step_key="audit_log", wizard=self))
        try:
            await interaction.edit_original_response(embed=embed, view=self)
        except Exception:
            pass

    # ── Finalise ──────────────────────────────────────────────────────────────

    async def _finalise(self, interaction: discord.Interaction) -> None:
        self.clear_items()

        from bot.database.connection import init_mongo
        from bot.database.repositories.guild_repo import GuildRepository
        from bot.database.models import GuildConfig
        from bot.config import DEFAULT_STAFF_RULES

        db = await init_mongo()
        guild_repo = GuildRepository(db)

        config = GuildConfig(
            guild_id=self._guild.id,
            roles=self._config.get("roles", {}),
            channels=self._config.get("channels", {}),
            ticket_category_id=self._config.get("ticket_category_id"),
            setup_complete=True,
            staff_rules=DEFAULT_STAFF_RULES,
        )
        await guild_repo.upsert(config)

        # Validate permissions on all configured channels
        await self._validate_permissions()

        # Show summary
        summary_embed = E.setup_summary(self._config, self._guild)
        try:
            await interaction.edit_original_response(embed=summary_embed, view=None)
        except Exception:
            pass

        # Post the ticket panel
        panel_channel_id = self._config.get("channels", {}).get("ticket_panel")
        if panel_channel_id:
            panel_channel = self._guild.get_channel(panel_channel_id)
            if isinstance(panel_channel, discord.TextChannel):
                from bot.views.staff_views import TicketPanelView
                panel_embed = E.ticket_panel(self._guild)
                view = TicketPanelView(
                    guild_config=self._config,
                    bot=self._bot,
                )
                await panel_channel.send(embed=panel_embed, view=view)

        # Audit log
        from bot.services.audit_service import AuditService
        from bot.config import AuditEvent
        audit_svc = AuditService(db, self._bot)
        await audit_svc.log(
            guild_id=self._guild.id,
            event_type=AuditEvent.SETUP_COMPLETED,
            description=f"Bot setup completed for **{self._guild.name}**",
        )

        log.info("Setup completed", guild_id=self._guild.id)
        self.stop()

    async def _validate_permissions(self) -> None:
        """Check bot has required permissions in all configured channels."""
        me = self._guild.me
        channels = self._config.get("channels", {})
        for key, ch_id in channels.items():
            if not ch_id:
                continue
            ch = self._guild.get_channel(ch_id)
            if not ch:
                continue
            perms = ch.permissions_for(me)
            if not perms.send_messages or not perms.embed_links:
                log.warning("Missing permissions in channel", channel=ch.name, channel_id=ch_id)


# ── Role selection component ──────────────────────────────────────────────────

class RoleSelectForStep(discord.ui.RoleSelect):
    def __init__(self, role_key: str, wizard: SetupWizardView) -> None:
        label = StaffRole.LABELS.get(role_key, role_key)
        super().__init__(placeholder=f"Select existing role for {label}…", min_values=0, max_values=1)
        self._role_key = role_key
        self._wizard = wizard

    async def callback(self, interaction: discord.Interaction) -> None:
        await interaction.response.defer()
        role_id = self.values[0].id if self.values else None
        await self._wizard._on_role_selected(interaction, self._role_key, role_id)


class AutoCreateRoleButton(discord.ui.Button):
    def __init__(self, role_key: str, wizard: SetupWizardView) -> None:
        label = StaffRole.LABELS.get(role_key, role_key)
        is_optional = role_key == StaffRole.SENIOR_ADMIN
        super().__init__(
            label=f"Auto-Create {label}" if not is_optional else f"Skip / Auto-Create (Optional)",
            style=discord.ButtonStyle.secondary,
            emoji="⚡",
        )
        self._role_key = role_key
        self._wizard = wizard

    async def callback(self, interaction: discord.Interaction) -> None:
        await self._wizard._auto_create_role(interaction, self._role_key)


# ── Channel selection components ──────────────────────────────────────────────

class ChannelSelectForStep(discord.ui.ChannelSelect):
    def __init__(self, step_key: str, wizard: SetupWizardView) -> None:
        names = {
            "ticket_panel": "Select ticket panel channel…",
            "audit_log": "Select audit log channel…",
        }
        super().__init__(
            placeholder=names.get(step_key, "Select a channel…"),
            channel_types=[discord.ChannelType.text],
            min_values=0,
            max_values=1,
        )
        self._step_key = step_key
        self._wizard = wizard

    async def callback(self, interaction: discord.Interaction) -> None:
        await interaction.response.defer()
        ch_id = self.values[0].id if self.values else None
        self._wizard._config["channels"][self._step_key] = ch_id
        self._advance_phase()
        await self._wizard._advance(interaction)

    def _advance_phase(self) -> None:
        wiz = self._wizard
        if self._step_key == "ticket_panel":
            wiz._phase = "ticket_category"
        elif self._step_key == "audit_log":
            wiz._phase = "done"


class AutoCreateChannelButton(discord.ui.Button):
    DEFAULTS: dict[str, dict] = {
        "ticket_panel": {"name": "🎫・tickets", "topic": "Open a support ticket using the menu below."},
        "audit_log": {"name": "📜・audit-logs", "topic": "Ticket system audit logs and staff events."},
    }

    def __init__(self, step_key: str, wizard: SetupWizardView) -> None:
        super().__init__(label="Auto-Create", style=discord.ButtonStyle.secondary, emoji="⚡")
        self._step_key = step_key
        self._wizard = wizard

    async def callback(self, interaction: discord.Interaction) -> None:
        await interaction.response.defer()
        defaults = self.DEFAULTS.get(self._step_key, {"name": "ticket-channel", "topic": ""})
        try:
            ch = await self._wizard._guild.create_text_channel(
                name=defaults["name"],
                topic=defaults["topic"],
                reason="Auto-created by ticket bot setup",
            )
            self._wizard._config["channels"][self._step_key] = ch.id
        except discord.HTTPException as exc:
            log.error("Failed to auto-create channel", step=self._step_key, error=str(exc))

        self._advance_phase()
        await self._wizard._advance(interaction)

    def _advance_phase(self) -> None:
        wiz = self._wizard
        if self._step_key == "ticket_panel":
            wiz._phase = "ticket_category"
        elif self._step_key == "audit_log":
            wiz._phase = "done"


# ── Category selection components ─────────────────────────────────────────────

class CategorySelectForStep(discord.ui.ChannelSelect):
    def __init__(self, wizard: SetupWizardView) -> None:
        super().__init__(
            placeholder="Select existing Discord category…",
            channel_types=[discord.ChannelType.category],
            min_values=0,
            max_values=1,
        )
        self._wizard = wizard

    async def callback(self, interaction: discord.Interaction) -> None:
        await interaction.response.defer()
        cat_id = self.values[0].id if self.values else None
        self._wizard._config["ticket_category_id"] = cat_id
        self._wizard._phase = "audit_log"
        await self._wizard._advance(interaction)


class AutoCreateCategoryButton(discord.ui.Button):
    def __init__(self, wizard: SetupWizardView) -> None:
        super().__init__(label="Auto-Create Category", style=discord.ButtonStyle.secondary, emoji="⚡")
        self._wizard = wizard

    async def callback(self, interaction: discord.Interaction) -> None:
        await interaction.response.defer()
        try:
            cat = await self._wizard._guild.create_category(
                name="📂 Ticket System",
                reason="Auto-created by ticket bot setup",
            )
            self._wizard._config["ticket_category_id"] = cat.id
        except discord.HTTPException as exc:
            log.error("Failed to auto-create category", error=str(exc))

        self._wizard._phase = "audit_log"
        await self._wizard._advance(interaction)
