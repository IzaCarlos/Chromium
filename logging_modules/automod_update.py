import discord
from discord.ext import commands
from .base import BaseLogger
from utils.embed_builder import EmbedBuilder


class AutomodUpdate(BaseLogger):
    @commands.Cog.listener()
    async def on_automod_rule_create(self, rule: discord.AutoModRule):
        if not await self.should_log(rule.guild):
            return
        fields = [
            ("Trigger", rule.trigger.type.name, True),
            ("Enabled", str(rule.enabled), True),
        ]
        if rule.creator:
            fields.append(("Created By", rule.creator.mention, True))
        embed = EmbedBuilder.success(
            title="AutoMod Rule Created",
            description=f"AutoMod rule **{rule.name}** was created.",
            fields=fields,
            footer=f"Rule ID: {rule.id}"
        )
        await self.log_event(rule.guild, embed)

    @commands.Cog.listener()
    async def on_automod_rule_delete(self, rule: discord.AutoModRule):
        if not await self.should_log(rule.guild):
            return
        embed = EmbedBuilder.error(
            title="AutoMod Rule Deleted",
            description=f"AutoMod rule **{rule.name}** was deleted.",
            footer=f"Rule ID: {rule.id}"
        )
        await self.log_event(rule.guild, embed)

    @commands.Cog.listener()
    async def on_automod_rule_update(self, rule: discord.AutoModRule):
        if not await self.should_log(rule.guild):
            return
        embed = EmbedBuilder.warning(
            title="AutoMod Rule Updated",
            description=f"AutoMod rule **{rule.name}** was updated.",
            fields=[
                ("Trigger", rule.trigger.type.name, True),
                ("Enabled", str(rule.enabled), True),
            ],
            footer=f"Rule ID: {rule.id}"
        )
        await self.log_event(rule.guild, embed)

    @commands.Cog.listener()
    async def on_automod_action(self, execution: discord.AutoModAction):
        guild = execution.guild
        if not guild:
            return
        member = guild.get_member(execution.user_id)
        channel = guild.get_channel_or_thread(execution.channel_id) if execution.channel_id else None
        if not await self.should_log(guild, user=member, channel=channel):
            return

        user_display = member.mention if member else f"<@{execution.user_id}>"
        ch_display = channel.mention if channel else (f"<#{execution.channel_id}>" if execution.channel_id else "Unknown")
        fields = [
            ("User", user_display, True),
            ("Channel", ch_display, True),
            ("Action", execution.action.type.name, True),
        ]
        if execution.matched_keyword:
            fields.append(("Matched Keyword", f"`{execution.matched_keyword}`", True))
        if execution.content:
            fields.append(("Content", execution.content[:1024], False))

        embed = EmbedBuilder.warning(
            title="AutoMod Triggered",
            description=f"AutoMod rule triggered by {user_display}.",
            fields=fields,
            footer=f"Rule ID: {execution.rule_id} | User ID: {execution.user_id}"
        )
        await self.log_event(guild, embed)


async def setup(bot: commands.Bot):
    await bot.add_cog(AutomodUpdate(bot))
