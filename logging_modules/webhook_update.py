from collections import OrderedDict
import discord
from discord.ext import commands
from .base import BaseLogger
from utils.embed_builder import EmbedBuilder

class WebhookUpdate(BaseLogger):
    def __init__(self, bot: commands.Bot):
        super().__init__(bot)
        self._webhook_cache: OrderedDict[tuple[int, int], dict] = OrderedDict()
        self._max_cache_entries = 500

    def _snapshot(self, webhooks: list[discord.Webhook]):
        """Turn webhook objects into a lightweight comparable dict (without storing tokens)."""
        return {
            wh.id: {
                "name": wh.name,
                "type": str(wh.type),
                "avatar": wh.avatar.key if wh.avatar else None,
                "channel_id": wh.channel_id,
                "guild_id": wh.guild_id,
                "application_id": wh.application_id,
                "user_id": wh.user.id if wh.user else None,
            }
            for wh in webhooks
        }

    def _diff_webhooks(self, before: dict, after: dict):
        before_ids = set(before.keys())
        after_ids = set(after.keys())

        created = after_ids - before_ids
        deleted = before_ids - after_ids
        possible_updates = before_ids & after_ids

        updated = {}

        for wid in possible_updates:
            if before[wid] != after[wid]:
                updated[wid] = {
                    "before": before[wid],
                    "after": after[wid],
                }

        return {
            "created": {wid: after[wid] for wid in created},
            "deleted": {wid: before[wid] for wid in deleted},
            "updated": updated,
        }

    @commands.Cog.listener()
    async def on_webhooks_update(self, channel: discord.TextChannel):
        guild = getattr(channel, "guild", None)
        if not guild or not hasattr(channel, "webhooks"):
            return

        if not await self.should_log(guild, channel=channel):
            return

        cache_key = (guild.id, channel.id)

        before = self._webhook_cache.get(cache_key, {})
        try:
            webhooks = await channel.webhooks()
        except (discord.Forbidden, discord.HTTPException):
            return

        after = self._snapshot(webhooks)
        diff = self._diff_webhooks(before, after)

        # Bounded LRU-style cache update (works with plain dict or OrderedDict)
        self._webhook_cache.pop(cache_key, None)
        self._webhook_cache[cache_key] = after
        while len(self._webhook_cache) > self._max_cache_entries:
            oldest_key = next(iter(self._webhook_cache))
            self._webhook_cache.pop(oldest_key, None)

        if not any(diff.values()):
            return

        parts = []

        if diff["created"]:
            parts.append("Created:\n" + "\n".join(
                f"- `{d['name']}` (id={wid})"
                for wid, d in diff["created"].items()
            ))

        if diff["deleted"]:
            parts.append("Deleted:\n" + "\n".join(
                f"- `{d['name']}` (id={wid})"
                for wid, d in diff["deleted"].items()
            ))

        if diff["updated"]:
            parts.append("Updated:\n" + "\n".join(
                f"- `{b['before']['name']}` (id={wid})"
                for wid, b in diff["updated"].items()
            ))

        description = "\n\n".join(parts)
        if len(description) > 4096:
            description = description[:4093] + "..."

        embed = EmbedBuilder.warning(
            title=f"Webhooks changed in {channel.mention}",
            description=description
        )

        await self.log_event(guild, embed)

async def setup(bot):
    await bot.add_cog(WebhookUpdate(bot))
