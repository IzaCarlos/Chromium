import discord
from discord.ext import commands
from .base import BaseLogger
from utils.embed_builder import EmbedBuilder
from utils.suspicious import suspicious_detector

class MemberBan(BaseLogger):
    @commands.Cog.listener()
    async def on_member_ban(self, guild: discord.Guild, user: discord.User):
        # We may not know the user if they're not in the guild object, but user is passed.
        # It's a User, not Member, so roles are unknown. But we can still check User blacklists.
        if not await self.should_log(guild, user=user):
            return

        # Initial Embed
        description = f"{user.mention} (`{user.name}`) has been banned."
        
        embed = EmbedBuilder.error(
            title="Member Banned",
            description=description,
            author=user,
            footer=f"ID: {user.id}"
        )
        
        executor = None
        # Enriched Audit Log Lookup
        try:
            async for entry in guild.audit_logs(limit=5, action=discord.AuditLogAction.ban):
                if entry.target and entry.target.id == user.id:
                    if abs((discord.utils.utcnow() - entry.created_at).total_seconds()) < 15:
                        embed.add_field(name="Reason", value=(entry.reason or "No reason provided")[:1024], inline=False)
                        if entry.user:
                            embed.add_field(name="Banned By", value=entry.user.mention, inline=True)
                            executor = entry.user
                        break
        except discord.Forbidden:
            pass # Missing permission to view audit logs
            
        suspicious = False
        if executor:
            suspicious = suspicious_detector.check_member_ban(guild.id, executor.id)
            
        await self.log_event(guild, embed, suspicious=suspicious)
    
    @commands.Cog.listener()
    async def on_member_unban(self, guild: discord.Guild, user: discord.User):
        if not await self.should_log(guild, user=user):
            return    
        
        description = f"{user.mention} (`{user.name}`) has been unbanned."
        
        embed = EmbedBuilder.success(
            title="Member Unbanned",
            description=description,
            author=user,
            footer=f"ID: {user.id}"
        )

        try:
            async for entry in guild.audit_logs(limit=5, action=discord.AuditLogAction.unban):
                if entry.target and entry.target.id == user.id:
                    if abs((discord.utils.utcnow() - entry.created_at).total_seconds()) < 15:
                        if entry.user:
                            embed.add_field(name="Unbanned By", value=entry.user.mention, inline=True)
                        if entry.reason:
                            embed.add_field(name="Reason", value=entry.reason[:1024], inline=False)
                        break
        except discord.Forbidden:
            pass
            
        await self.log_event(guild, embed)

async def setup(bot: commands.Bot):
    await bot.add_cog(MemberBan(bot))
