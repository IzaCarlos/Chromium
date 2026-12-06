import discord
from discord.ext import commands
from .base import BaseLogger
from utils.embed_builder import EmbedBuilder

class ChannelPermissionUpdate(BaseLogger):
    @commands.Cog.listener()
    async def on_guild_channel_update(self, before, after):
        if before.overwrites == after.overwrites:
            return

        if not await self.should_log(after.guild, channel=after):
            return

        all_targets = set(before.overwrites) | set(after.overwrites)
        diffs = []

        for target in all_targets:
            b_ow = before.overwrites.get(target, discord.PermissionOverwrite())
            a_ow = after.overwrites.get(target, discord.PermissionOverwrite())
            b_allow, b_deny = b_ow.pair()
            a_allow, a_deny = a_ow.pair()
            if b_allow == a_allow and b_deny == a_deny:
                continue

            name = getattr(target, "mention", None) or getattr(target, "name", str(target))
            changes = []
            for perm, val in discord.Permissions(a_allow.value & ~b_allow.value):
                if val: changes.append(f"+{perm}")
            for perm, val in discord.Permissions(b_allow.value & ~a_allow.value):
                if val: changes.append(f"~{perm} (allow removed)")
            for perm, val in discord.Permissions(a_deny.value & ~b_deny.value):
                if val: changes.append(f"-{perm}")
            for perm, val in discord.Permissions(b_deny.value & ~a_deny.value):
                if val: changes.append(f"~{perm} (deny removed)")
            if changes:
                diffs.append(f"{name}: {', '.join(changes)}")

        if not diffs:
            return

        value = "\n".join(diffs[:10])
        if len(value) > 1024:
            value = value[:1021] + "..."

        embed = EmbedBuilder.warning(
            title="Channel Permissions Updated",
            description=f"Permissions changed in {after.mention}",
            fields=[
                ("Overwrites", value, False)
            ]
        )

        await self.log_event(after.guild, embed)

async def setup(bot):
    await bot.add_cog(ChannelPermissionUpdate(bot))
