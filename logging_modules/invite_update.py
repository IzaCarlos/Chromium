import discord
from discord.ext import commands
from .base import BaseLogger
from utils.embed_builder import EmbedBuilder

class InviteUpdate(BaseLogger):
    @commands.Cog.listener()
    async def on_invite_create(self, invite: discord.Invite):
        if not isinstance(invite.guild, discord.Guild):
            return
        ch = invite.channel if isinstance(invite.channel, discord.abc.GuildChannel) else None
        if not await self.should_log(invite.guild, user=invite.inviter, channel=ch):
            return

        ch_display = getattr(invite.channel, "mention", None) or (f"<#{invite.channel.id}>" if invite.channel else "Unknown Channel")
        expires = discord.utils.format_dt(invite.expires_at, style="R") if invite.expires_at else "Never"
        fields = [
            ("Max Uses", invite.max_uses or "Unlimited", True),
            ("Expires", expires, True),
        ]
        if invite.inviter:
            fields.append(("Created By", invite.inviter.mention, True))

        embed = EmbedBuilder.success(
            title="Invite Created",
            description=f"Invite `{invite.code}` created for {ch_display}",
            fields=fields
        )
        await self.log_event(invite.guild, embed)

    @commands.Cog.listener()
    async def on_invite_delete(self, invite: discord.Invite):
        if not isinstance(invite.guild, discord.Guild):
            return
        ch = invite.channel if isinstance(invite.channel, discord.abc.GuildChannel) else None
        if not await self.should_log(invite.guild, channel=ch):
            return

        embed = EmbedBuilder.error(
            title="Invite Deleted",
            description=f"Invite `{invite.code}` was deleted."
        )
        await self.log_event(invite.guild, embed)

async def setup(bot):
    await bot.add_cog(InviteUpdate(bot))
