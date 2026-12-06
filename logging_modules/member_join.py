import discord
from discord.ext import commands
from .base import BaseLogger
from utils.embed_builder import EmbedBuilder
from utils.suspicious import suspicious_detector
import datetime

class MemberJoin(BaseLogger):
    @commands.Cog.listener()
    async def on_member_join(self, member: discord.Member):
        if not await self.should_log(member.guild, user=member):
            return    
        
        guild = member.guild
        
        # Suspicious check (raid detection)
        is_suspicious = suspicious_detector.check_member_join(guild.id)
        
        # Account age calculation
        created_at = member.created_at
        now = datetime.datetime.now(datetime.timezone.utc)
        age = now - created_at
        
        is_new_account = age.days < 7
        
        description = f"{member.mention} {member.name} has joined the server."
        
        color = discord.Color.green()
        if is_suspicious or is_new_account:
            color = discord.Color.orange()
            description += "\n⚠️ **Potential Risk:** "
            if is_suspicious: description += "High join rate detected. "
            if is_new_account: description += "Account is less than 7 days old."

        fields = [
            ("Account Created", f"<t:{int(created_at.timestamp())}:R>", True),
            ("Member Count", str(guild.member_count) if guild.member_count is not None else "Unknown", True)
        ]

        if member.bot:
            description = f"🤖 Bot {member.mention} (`{member.name}`) was added to the server."
            try:
                async for entry in guild.audit_logs(limit=3, action=discord.AuditLogAction.bot_add):
                    if entry.target and entry.target.id == member.id:
                        if abs((discord.utils.utcnow() - entry.created_at).total_seconds()) < 15 and entry.user:
                            fields.append(("Added By", entry.user.mention, True))
                        break
            except discord.Forbidden:
                pass

        embed = EmbedBuilder.build(
            title="Bot Added" if member.bot else "Member Joined",
            description=description,
            color=color,
            author=member,
            footer=f"ID: {member.id}",
            fields=fields
        )
        
        await self.log_event(guild, embed, suspicious=is_suspicious)

    @commands.Cog.listener()
    async def on_member_update(self, before: discord.Member, after: discord.Member):
        if before.pending == after.pending and before.premium_since == after.premium_since:
            return
        if not await self.should_log(after.guild, user=after):
            return

        if before.pending and not after.pending:
            embed = EmbedBuilder.success(
                title="Member Verified",
                description=f"{after.mention} passed membership screening.",
                author=after,
                footer=f"ID: {after.id}"
            )
            await self.log_event(after.guild, embed)

        if before.premium_since != after.premium_since:
            if after.premium_since is not None and before.premium_since is None:
                embed = EmbedBuilder.build(
                    title="Server Boosted",
                    description=f"💎 {after.mention} just boosted the server!",
                    color=discord.Color.magenta(),
                    author=after,
                    footer=f"ID: {after.id}"
                )
            elif after.premium_since is None and before.premium_since is not None:
                embed = EmbedBuilder.warning(
                    title="Server Boost Ended",
                    description=f"{after.mention} is no longer boosting the server.",
                    author=after,
                    footer=f"ID: {after.id}"
                )
            else:
                return
            await self.log_event(after.guild, embed)

async def setup(bot: commands.Bot):
    await bot.add_cog(MemberJoin(bot))
