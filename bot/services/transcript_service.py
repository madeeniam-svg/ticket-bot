"""
Transcript generation service — produces rich HTML transcripts for closed tickets.
"""

from __future__ import annotations

import os
import html
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

import discord
from motor.motor_asyncio import AsyncIOMotorDatabase

from bot.config import get_config, TicketCategory, Priority
from bot.database.repositories.ticket_repo import TicketRepository
from bot.utils.logger import get_logger

log = get_logger(__name__)
cfg = get_config()


class TranscriptService:
    def __init__(self, db: AsyncIOMotorDatabase) -> None:
        self._ticket_repo = TicketRepository(db)

    async def generate(
        self,
        channel: discord.TextChannel,
        ticket: dict,
        guild: discord.Guild,
    ) -> Optional[str]:
        """
        Generate an HTML transcript from the channel message history.

        Returns the file path of the saved transcript, or None on failure.
        """
        try:
            messages = []
            async for msg in channel.history(limit=None, oldest_first=True):
                messages.append(msg)

            html_content = self._render_html(ticket, messages, guild)

            output_dir = Path(cfg.TRANSCRIPT_DIR)
            output_dir.mkdir(parents=True, exist_ok=True)

            ticket_id = ticket["ticket_id"]
            filename = f"ticket-{ticket_id:04d}-{int(datetime.now(tz=timezone.utc).timestamp())}.html"
            filepath = output_dir / filename

            filepath.write_text(html_content, encoding="utf-8")
            log.info("Transcript generated", ticket_id=ticket_id, path=str(filepath))

            # Store reference in DB
            await self._ticket_repo.set_transcript(ticket["channel_id"], str(filepath))

            return str(filepath)

        except Exception as exc:
            log.error("Transcript generation failed", error=str(exc))
            return None

    def _render_html(
        self,
        ticket: dict,
        messages: list[discord.Message],
        guild: discord.Guild,
    ) -> str:
        cat_meta = TicketCategory.get(ticket.get("category", "general"))
        priority_label = Priority.LABELS.get(ticket.get("priority", "normal"), "Normal")
        created_at = ticket.get("created_at", datetime.now(tz=timezone.utc))

        messages_html = "\n".join(self._render_message(msg) for msg in messages)

        return f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Ticket #{ticket['ticket_id']:04d} Transcript — {html.escape(cfg.COMPANY_NAME)}</title>
    <style>
        :root {{
            --bg: #313338;
            --bg-secondary: #2b2d31;
            --bg-tertiary: #1e1f22;
            --text: #dbdee1;
            --text-muted: #949ba4;
            --brand: #5865f2;
            --success: #57f287;
            --warning: #fee75c;
            --danger: #ed4245;
            --border: #3f4147;
        }}
        * {{ box-sizing: border-box; margin: 0; padding: 0; }}
        body {{ background: var(--bg-tertiary); color: var(--text); font-family: 'gg sans', 'Noto Sans', sans-serif; font-size: 16px; line-height: 1.375; }}
        .header {{ background: var(--bg-secondary); border-bottom: 2px solid var(--brand); padding: 24px 32px; }}
        .header h1 {{ color: var(--brand); font-size: 1.5rem; font-weight: 700; margin-bottom: 8px; }}
        .meta-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 12px; margin-top: 16px; }}
        .meta-item {{ background: var(--bg-tertiary); border-radius: 8px; padding: 10px 14px; }}
        .meta-label {{ color: var(--text-muted); font-size: 0.75rem; text-transform: uppercase; font-weight: 600; margin-bottom: 2px; }}
        .meta-value {{ color: var(--text); font-weight: 500; }}
        .messages {{ max-width: 1100px; margin: 0 auto; padding: 24px 32px; }}
        .message {{ display: flex; gap: 16px; padding: 4px 0; margin-bottom: 4px; }}
        .message:hover {{ background: rgba(255,255,255,0.04); border-radius: 4px; }}
        .avatar {{ width: 40px; height: 40px; border-radius: 50%; flex-shrink: 0; margin-top: 2px; background: var(--bg-secondary); }}
        .msg-body {{ flex: 1; min-width: 0; }}
        .msg-header {{ display: flex; align-items: baseline; gap: 8px; margin-bottom: 2px; }}
        .username {{ font-weight: 600; color: #c9cdfb; }}
        .username.bot {{ color: var(--brand); }}
        .bot-badge {{ background: var(--brand); color: white; font-size: 0.65rem; font-weight: 700; padding: 1px 4px; border-radius: 3px; text-transform: uppercase; }}
        .timestamp {{ color: var(--text-muted); font-size: 0.75rem; }}
        .msg-content {{ white-space: pre-wrap; word-break: break-word; }}
        .msg-content code {{ background: var(--bg-tertiary); border-radius: 3px; padding: 0.2em 0.4em; font-family: 'Consolas', monospace; font-size: 0.875em; }}
        .attachment {{ margin-top: 8px; }}
        .attachment img {{ max-width: 400px; max-height: 300px; border-radius: 4px; display: block; }}
        .embed {{ background: var(--bg-secondary); border-left: 4px solid var(--brand); border-radius: 4px; padding: 12px 16px; margin-top: 8px; max-width: 520px; }}
        .embed-title {{ font-weight: 600; margin-bottom: 4px; }}
        .embed-description {{ color: var(--text-muted); font-size: 0.9375rem; }}
        .system-msg {{ color: var(--text-muted); font-style: italic; font-size: 0.875rem; text-align: center; padding: 8px; }}
        .footer-bar {{ background: var(--bg-secondary); border-top: 1px solid var(--border); padding: 16px 32px; text-align: center; color: var(--text-muted); font-size: 0.875rem; margin-top: 24px; }}
    </style>
</head>
<body>
    <div class="header">
        <h1>🎫 Ticket #{ticket['ticket_id']:04d} — {html.escape(cat_meta['label'])}</h1>
        <div class="meta-grid">
            <div class="meta-item"><div class="meta-label">Guild</div><div class="meta-value">{html.escape(guild.name)}</div></div>
            <div class="meta-item"><div class="meta-label">Category</div><div class="meta-value">{html.escape(cat_meta['label'])}</div></div>
            <div class="meta-item"><div class="meta-label">Priority</div><div class="meta-value">{html.escape(priority_label)}</div></div>
            <div class="meta-item"><div class="meta-label">Status</div><div class="meta-value">{html.escape(ticket.get('status', 'closed').title())}</div></div>
            <div class="meta-item"><div class="meta-label">Created</div><div class="meta-value">{created_at.strftime('%Y-%m-%d %H:%M UTC')}</div></div>
            <div class="meta-item"><div class="meta-label">Messages</div><div class="meta-value">{len(messages)}</div></div>
        </div>
    </div>
    <div class="messages">
        {messages_html}
    </div>
    <div class="footer-bar">
        Generated by {html.escape(cfg.COMPANY_NAME)} Support Bot &bull;
        {datetime.now(tz=timezone.utc).strftime('%Y-%m-%d %H:%M UTC')} &bull;
        Ticket #{ticket['ticket_id']:04d}
    </div>
</body>
</html>"""

    def _render_message(self, msg: discord.Message) -> str:
        is_bot = msg.author.bot
        username_class = "username bot" if is_bot else "username"
        bot_badge = '<span class="bot-badge">BOT</span>' if is_bot else ""
        avatar_url = msg.author.display_avatar.url if msg.author.display_avatar else ""
        ts = msg.created_at.strftime("%Y-%m-%d %H:%M:%S UTC")

        content = html.escape(msg.content) if msg.content else ""

        # Render attachments
        attachments_html = ""
        for att in msg.attachments:
            if att.content_type and att.content_type.startswith("image/"):
                attachments_html += f'<div class="attachment"><img src="{html.escape(att.url)}" alt="{html.escape(att.filename)}" loading="lazy"></div>'
            else:
                attachments_html += f'<div class="attachment">📎 <a href="{html.escape(att.url)}" style="color:var(--brand)">{html.escape(att.filename)}</a></div>'

        # Render embeds
        embeds_html = ""
        for em in msg.embeds:
            embed_title = html.escape(em.title or "")
            embed_desc = html.escape(em.description or "")
            colour_css = f"#{em.colour.value:06x}" if em.colour else "var(--brand)"
            embeds_html += f'''<div class="embed" style="border-left-color:{colour_css}">
                {'<div class="embed-title">' + embed_title + '</div>' if embed_title else ""}
                {'<div class="embed-description">' + embed_desc + '</div>' if embed_desc else ""}
            </div>'''

        return f"""<div class="message">
    <img class="avatar" src="{html.escape(avatar_url)}" alt="" loading="lazy">
    <div class="msg-body">
        <div class="msg-header">
            <span class="{username_class}">{html.escape(msg.author.display_name)}</span>
            {bot_badge}
            <span class="timestamp">{ts}</span>
        </div>
        <div class="msg-content">{content}</div>
        {attachments_html}
        {embeds_html}
    </div>
</div>"""
