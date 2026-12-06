import discord
from discord.ext import commands
from .base import BaseLogger
from utils.embed_builder import EmbedBuilder
from utils.suspicious import suspicious_detector

class MessageEdit(BaseLogger):
    @commands.Cog.listener()
    async def on_message_edit(self, before: discord.Message, after: discord.Message):
        if before.author.bot:
            return

        if not before.guild:
            return

        if not await self.should_log(before.guild, before.author, before.channel):
            return    

        before_files = {a.filename for a in before.attachments}
        after_files = {a.filename for a in after.attachments}

        removed = before_files - after_files
        if removed:
            removed_str = "\n".join(removed)
            if len(removed_str) > 1024:
                removed_str = removed_str[:1021] + "..."
            embed = EmbedBuilder.warning(
                title="Message Attachment Removed",
                description=f"Attachment removed from a message in {after.channel.mention}",
                fields=[
                    ("Removed Files", removed_str, False)
                ],
                author=after.author,
                footer=f"User ID: {after.author.id} | Message ID: {after.id}"
            )

            await self.log_event(after.guild, embed, suspicious=True)

            # if only attachments changed, stop here
            if before.content == after.content:
                return

        # content didnt change, nothing else to log
        if before.content == after.content:
            return

        is_suspicious = suspicious_detector.check_message_edit(
            before.guild.id,
            before.author.id
        )

        description = (
            f"**Message edited in {before.channel.mention}** "
            f"[Jump to Message]({after.jump_url})"
        )

        before_text = before.content or "*Empty*"
        if len(before_text) > 1024:
            before_text = before_text[:1021] + "..."
        after_text = after.content or "*Empty*"
        if len(after_text) > 1024:
            after_text = after_text[:1021] + "..."

        embed = EmbedBuilder.warning(
            title="Message Edited",
            description=description,
            author=before.author,
            footer=f"User ID: {before.author.id} | Message ID: {before.id}",
            fields=[
                ("Before", before_text, False),
                ("After", after_text, False)
            ]
        )

        await self.log_event(before.guild, embed, suspicious=is_suspicious)

    @commands.Cog.listener()
    async def on_raw_message_edit(self, payload: discord.RawMessageUpdateEvent):
        if payload.cached_message is not None or not payload.guild_id:
            return
        data = payload.data
        if "content" not in data:
            return
        author_data = data.get("author") or {}
        if author_data.get("bot"):
            return

        guild = self.bot.get_guild(payload.guild_id)
        if not guild:
            return
        channel = guild.get_channel_or_thread(payload.channel_id)
        author_id = int(author_data["id"]) if "id" in author_data else None
        author = guild.get_member(author_id) if author_id else None
        if not await self.should_log(guild, user=author, channel=channel):
            return

        ch_mention = channel.mention if channel else f"<#{payload.channel_id}>"
        jump = f"https://discord.com/channels/{payload.guild_id}/{payload.channel_id}/{payload.message_id}"
        new_content = (data.get("content") or "*Empty*")[:1024]
        author_mention = author.mention if author else (f"<@{author_id}>" if author_id else "Unknown")

        embed = EmbedBuilder.warning(
            title="Message Edited",
            description=f"**Uncached message edited in {ch_mention}** by {author_mention} [Jump to Message]({jump})",
            author=author,
            footer=f"User ID: {author_id or 'Unknown'} | Message ID: {payload.message_id}",
            fields=[("After", new_content, False)]
        )
        await self.log_event(guild, embed)

async def setup(bot):
    await bot.add_cog(MessageEdit(bot))