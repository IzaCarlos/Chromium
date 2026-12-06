import discord
from discord.ext import commands
from .base import BaseLogger
from utils.embed_builder import EmbedBuilder

class ThreadsUpdate(BaseLogger):
    @commands.Cog.listener()
    async def on_thread_create(self, thread):
        if not await self.should_log(thread.guild, channel=thread.parent):
            return
        parent = thread.parent.mention if thread.parent else "Unknown"
        embed = EmbedBuilder.info(
            title="Thread Created",
            description=f"Thread `{thread.name}` created in {parent}",
            fields=[
                ("Auto Archive", f"{thread.auto_archive_duration} minutes", True)
            ]
        )
        await self.log_event(thread.guild, embed)

    @commands.Cog.listener()
    async def on_thread_delete(self, thread):
        if not await self.should_log(thread.guild, channel=thread.parent):
            return
        parent = thread.parent.mention if thread.parent else "Unknown"
        embed = EmbedBuilder.info(
            title="Thread Deleted",
            description=f"Thread `{thread.name}` deleted in {parent}",
            fields=[
                ("Auto Archive", f"{thread.auto_archive_duration} minutes", True)
            ]
        )
        await self.log_event(thread.guild, embed)

    @commands.Cog.listener()
    async def on_thread_remove(self, thread):
        if not await self.should_log(thread.guild, channel=thread.parent):
            return
        parent = thread.parent.mention if thread.parent else "Unknown"
        embed = EmbedBuilder.info(
            title="Thread Removed",
            description=f"Thread `{thread.name}` removed in {parent}",
            fields=[
                ("Auto Archive", f"{thread.auto_archive_duration} minutes", True)
            ]
        )
        await self.log_event(thread.guild, embed)

    @commands.Cog.listener()
    async def on_thread_update(self, before, after):
        if not await self.should_log(after.guild, channel=after.parent):
            return

        changes = []
        if before.name != after.name:
            changes.append(f"Name: `{before.name}` → `{after.name}`")
        if before.archived != after.archived:
            changes.append(f"Archived: `{before.archived}` → `{after.archived}`")
        if before.locked != after.locked:
            changes.append(f"Locked: `{before.locked}` → `{after.locked}`")
        if before.slowmode_delay != after.slowmode_delay:
            changes.append(f"Slowmode: `{before.slowmode_delay}s` → `{after.slowmode_delay}s`")

        if not changes:
            return

        parent = after.parent.mention if after.parent else "Unknown"
        embed = EmbedBuilder.info(
            title="Thread Updated",
            description=f"Thread {after.mention} updated in {parent}\n\n" + "\n".join(changes),
            fields=[
                ("Auto Archive", f"{after.auto_archive_duration} minutes", True)
            ]
        )
        await self.log_event(after.guild, embed)

async def setup(bot: commands.Bot):
    await bot.add_cog(ThreadsUpdate(bot))