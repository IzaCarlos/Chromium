import discord
from discord.ext import commands
from .base import BaseLogger
from utils.embed_builder import EmbedBuilder

class GuildUpdate(BaseLogger):
    @commands.Cog.listener()
    async def on_guild_update(self, before: discord.Guild, after: discord.Guild):
        if not await self.should_log(after):
            return

        changes = []
        fields = []
        
        if before.name != after.name:
            changes.append("Name changed")
            fields.append(("Before", before.name, True))
            fields.append(("After", after.name, True))
            
        if before.icon != after.icon:
            changes.append("Server Icon changed")

        if before.banner != after.banner:
            changes.append("Server Banner changed")

        if before.owner_id != after.owner_id:
            b_owner = before.owner.mention if before.owner else f"<@{before.owner_id}>"
            a_owner = after.owner.mention if after.owner else f"<@{after.owner_id}>"
            changes.append(f"Owner transferred: {b_owner} -> {a_owner}")

        if before.verification_level != after.verification_level:
            changes.append(f"Verification level: `{before.verification_level.name}` -> `{after.verification_level.name}`")

        if before.afk_channel != after.afk_channel:
            b_afk = before.afk_channel.mention if before.afk_channel else "None"
            a_afk = after.afk_channel.mention if after.afk_channel else "None"
            changes.append(f"AFK Channel: {b_afk} -> {a_afk}")

        if before.afk_timeout != after.afk_timeout:
            changes.append(f"AFK Timeout: `{before.afk_timeout}s` -> `{after.afk_timeout}s`")

        if before.system_channel != after.system_channel:
            b_sys = before.system_channel.mention if before.system_channel else "None"
            a_sys = after.system_channel.mention if after.system_channel else "None"
            changes.append(f"System Channel: {b_sys} -> {a_sys}")

        if before.vanity_url_code != after.vanity_url_code:
            changes.append(f"Vanity URL: `{before.vanity_url_code or 'None'}` -> `{after.vanity_url_code or 'None'}`")
            
        if not changes:
            return

        embed = EmbedBuilder.warning(
            title="Server Updated",
            description="\n".join(changes)[:4096],
            footer=f"Guild ID: {after.id}",
            fields=fields
        )
        
        await self.log_event(after, embed)

    @commands.Cog.listener()
    async def on_scheduled_event_create(self, event: discord.ScheduledEvent):
        if not await self.should_log(event.guild):
            return
        fields = []
        if event.start_time:
            fields.append(("Starts", discord.utils.format_dt(event.start_time, style="F"), True))
        if event.creator:
            fields.append(("Created By", event.creator.mention, True))
        embed = EmbedBuilder.success(
            title="Scheduled Event Created",
            description=f"Event **{event.name}** was created.",
            fields=fields
        )
        await self.log_event(event.guild, embed)

    @commands.Cog.listener()
    async def on_scheduled_event_delete(self, event: discord.ScheduledEvent):
        if not await self.should_log(event.guild):
            return
        embed = EmbedBuilder.error(
            title="Scheduled Event Deleted",
            description=f"Event **{event.name}** was deleted."
        )
        await self.log_event(event.guild, embed)

    @commands.Cog.listener()
    async def on_scheduled_event_update(self, before: discord.ScheduledEvent, after: discord.ScheduledEvent):
        if not await self.should_log(after.guild):
            return
        changes = []
        if before.name != after.name:
            changes.append(f"Name: `{before.name}` → `{after.name}`")
        if before.status != after.status:
            changes.append(f"Status: `{before.status.name}` → `{after.status.name}`")
        if before.start_time != after.start_time and after.start_time:
            changes.append(f"Start Time: {discord.utils.format_dt(after.start_time, style='F')}")
        if before.location != after.location:
            changes.append(f"Location: `{before.location or 'None'}` → `{after.location or 'None'}`")
        if not changes:
            return
        embed = EmbedBuilder.warning(
            title="Scheduled Event Updated",
            description=f"Event **{after.name}** updated.\n" + "\n".join(changes)
        )
        await self.log_event(after.guild, embed)

    @commands.Cog.listener()
    async def on_integration_create(self, integration: discord.Integration):
        if not await self.should_log(integration.guild):
            return
        embed = EmbedBuilder.success(
            title="Integration Added",
            description=f"Integration **{integration.name}** (`{integration.type}`) was added."
        )
        await self.log_event(integration.guild, embed)

    @commands.Cog.listener()
    async def on_integration_delete(self, integration: discord.Integration):
        if not await self.should_log(integration.guild):
            return
        embed = EmbedBuilder.error(
            title="Integration Removed",
            description=f"Integration **{integration.name}** (`{integration.type}`) was removed."
        )
        await self.log_event(integration.guild, embed)

async def setup(bot: commands.Bot):
    await bot.add_cog(GuildUpdate(bot))
