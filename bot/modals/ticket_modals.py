"""
Ticket creation modals — category-specific forms shown before ticket creation.
Each category has tailored questions to gather relevant information upfront.
"""

from __future__ import annotations

from typing import Optional

import discord

from bot.config import TicketCategory
from bot.utils.logger import get_logger

log = get_logger(__name__)

# ── Base modal ─────────────────────────────────────────────────────────────────

class BaseTicketModal(discord.ui.Modal):
    """
    Base class for all ticket creation modals.
    Subclasses define their own questions as class-level InputText items.
    """

    category_key: str = "general"

    def __init__(self, guild_config: dict, bot: discord.Bot) -> None:
        cat_meta = TicketCategory.get(self.category_key)
        super().__init__(title=f"Open Ticket — {cat_meta['label']}")
        self._guild_config = guild_config
        self._bot = bot

    def _collect_answers(self) -> dict[str, str]:
        """Collect answers from all children InputText components."""
        answers: dict[str, str] = {}
        for child in self.children:
            if isinstance(child, discord.ui.InputText):
                answers[child.label] = child.value or ""
        return answers

    async def callback(self, interaction: discord.Interaction) -> None:
        await interaction.response.defer(ephemeral=True)
        answers = self._collect_answers()
        guild = interaction.guild

        from bot.database.connection import init_mongo
        from bot.services.ticket_service import TicketService
        from bot.services.audit_service import AuditService
        from bot.config import AuditEvent

        db = await init_mongo()
        ticket_svc = TicketService(db, self._bot)
        audit_svc = AuditService(db, self._bot)

        channel = await ticket_svc.create_ticket(
            guild=guild,
            creator=interaction.user,
            category_key=self.category_key,
            modal_answers=answers,
            guild_config=self._guild_config,
        )

        if channel:
            await audit_svc.log(
                guild_id=guild.id,
                event_type=AuditEvent.TICKET_CREATE,
                description=f"Ticket opened in {channel.mention} by {interaction.user.mention}",
                actor=interaction.user,
            )
            from bot.utils import embeds as E
            embed = E.success("Ticket Created", f"Your ticket has been opened: {channel.mention}")
            await interaction.followup.send(embed=embed, ephemeral=True)
        else:
            from bot.utils import embeds as E
            embed = E.error("Failed", "Could not create your ticket. Please try again or contact an administrator.")
            await interaction.followup.send(embed=embed, ephemeral=True)


# ── Technical Support ──────────────────────────────────────────────────────────

class TechnicalModal(BaseTicketModal):
    category_key = TicketCategory.TECHNICAL

    service_type = discord.ui.InputText(
        label="Service / Server Type",
        placeholder="e.g. KVM VPS, Dedicated Server, Shared Hosting",
        required=True,
        max_length=100,
    )
    issue_description = discord.ui.InputText(
        label="Describe your issue",
        placeholder="Provide as much detail as possible about the problem.",
        style=discord.InputTextStyle.long,
        required=True,
        max_length=1000,
    )
    steps_taken = discord.ui.InputText(
        label="Steps already taken to resolve",
        placeholder="e.g. Rebooted server, checked error logs...",
        style=discord.InputTextStyle.long,
        required=False,
        max_length=500,
    )
    server_ip = discord.ui.InputText(
        label="Server IP / Hostname (if applicable)",
        placeholder="e.g. 192.168.1.1 or server.example.com",
        required=False,
        max_length=100,
    )


# ── Billing & Payments ─────────────────────────────────────────────────────────

class BillingModal(BaseTicketModal):
    category_key = TicketCategory.BILLING

    invoice_number = discord.ui.InputText(
        label="Invoice / Order Number",
        placeholder="e.g. INV-2024-001 or your order ID",
        required=False,
        max_length=100,
    )
    issue_description = discord.ui.InputText(
        label="Describe your billing issue",
        placeholder="e.g. I was charged incorrectly, my payment failed, I need a refund...",
        style=discord.InputTextStyle.long,
        required=True,
        max_length=1000,
    )
    account_email = discord.ui.InputText(
        label="Account email address",
        placeholder="The email associated with your account",
        required=True,
        max_length=200,
    )


# ── General Support ────────────────────────────────────────────────────────────

class GeneralModal(BaseTicketModal):
    category_key = TicketCategory.GENERAL

    subject = discord.ui.InputText(
        label="Subject",
        placeholder="Brief summary of your enquiry",
        required=True,
        max_length=150,
    )
    description = discord.ui.InputText(
        label="How can we help you?",
        placeholder="Please describe your question or issue in detail.",
        style=discord.InputTextStyle.long,
        required=True,
        max_length=1000,
    )


# ── Feature Request ────────────────────────────────────────────────────────────

class FeatureModal(BaseTicketModal):
    category_key = TicketCategory.FEATURE

    feature_title = discord.ui.InputText(
        label="Feature Name / Title",
        placeholder="A concise name for the feature you're requesting",
        required=True,
        max_length=150,
    )
    description = discord.ui.InputText(
        label="Describe the feature",
        placeholder="What would you like to see added? How would it benefit you?",
        style=discord.InputTextStyle.long,
        required=True,
        max_length=1000,
    )
    use_case = discord.ui.InputText(
        label="Your use case",
        placeholder="How would you use this feature in practice?",
        style=discord.InputTextStyle.long,
        required=False,
        max_length=500,
    )


# ── Bug Report ─────────────────────────────────────────────────────────────────

class BugModal(BaseTicketModal):
    category_key = TicketCategory.BUG

    bug_title = discord.ui.InputText(
        label="Bug Title",
        placeholder="A brief summary of the bug",
        required=True,
        max_length=150,
    )
    reproduction_steps = discord.ui.InputText(
        label="Steps to reproduce",
        placeholder="1. Go to...\n2. Click...\n3. See error...",
        style=discord.InputTextStyle.long,
        required=True,
        max_length=1000,
    )
    expected_vs_actual = discord.ui.InputText(
        label="Expected vs. Actual behaviour",
        placeholder="What should happen vs. what actually happens",
        style=discord.InputTextStyle.long,
        required=True,
        max_length=500,
    )
    environment = discord.ui.InputText(
        label="Environment (OS, browser, version)",
        placeholder="e.g. Ubuntu 22.04, Chrome 120, Panel v2.1",
        required=False,
        max_length=200,
    )


# ── Claim Reward ───────────────────────────────────────────────────────────────

class RewardModal(BaseTicketModal):
    category_key = TicketCategory.REWARD

    reward_type = discord.ui.InputText(
        label="Reward / Promotion Type",
        placeholder="e.g. Referral credit, promotional code, contest prize",
        required=True,
        max_length=150,
    )
    proof_or_code = discord.ui.InputText(
        label="Proof or Promo Code",
        placeholder="Paste your promo code, referral link, or describe your proof",
        required=True,
        max_length=300,
    )
    account_email = discord.ui.InputText(
        label="Account email address",
        placeholder="The email associated with your account",
        required=True,
        max_length=200,
    )


# ── Partnership / Business ─────────────────────────────────────────────────────

class PartnershipModal(BaseTicketModal):
    category_key = TicketCategory.PARTNERSHIP

    company_name = discord.ui.InputText(
        label="Your Company / Brand Name",
        placeholder="e.g. Acme Hosting LLC",
        required=True,
        max_length=150,
    )
    partnership_type = discord.ui.InputText(
        label="Type of Partnership",
        placeholder="e.g. Reseller, White-label, Affiliate, Sponsorship",
        required=True,
        max_length=150,
    )
    description = discord.ui.InputText(
        label="Partnership Details",
        placeholder="Describe the partnership opportunity you have in mind.",
        style=discord.InputTextStyle.long,
        required=True,
        max_length=1000,
    )
    contact_email = discord.ui.InputText(
        label="Business contact email",
        placeholder="best@yourcompany.com",
        required=True,
        max_length=200,
    )


# ── Modal registry ─────────────────────────────────────────────────────────────

CATEGORY_MODALS: dict[str, type[BaseTicketModal]] = {
    TicketCategory.TECHNICAL: TechnicalModal,
    TicketCategory.BILLING: BillingModal,
    TicketCategory.GENERAL: GeneralModal,
    TicketCategory.FEATURE: FeatureModal,
    TicketCategory.BUG: BugModal,
    TicketCategory.REWARD: RewardModal,
    TicketCategory.PARTNERSHIP: PartnershipModal,
}


def get_modal(category_key: str, guild_config: dict, bot: discord.Bot) -> BaseTicketModal:
    """Return the appropriate modal for the given category key."""
    modal_cls = CATEGORY_MODALS.get(category_key, GeneralModal)
    return modal_cls(guild_config=guild_config, bot=bot)
