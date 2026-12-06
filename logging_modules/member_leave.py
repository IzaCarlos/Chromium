import discord
from discord.ext import commands
from .base import BaseLogger
from utils.embed_builder import EmbedBuilder

class MemberLeave(BaseLogger):
    @commands.Cog.listener()
    async def on_member_remove(self, member: discord.Member):
        if not await self.should_log(member.guild, user=member):
            return    
        
        guild = member.guild
        
        description = f"{member.mention} {member.name} has left the server."
        
        roles = [r.mention for r in member.roles if r.name != "@everyone"]
        roles_str = ", ".join(roles) or "None"
        if len(roles_str) > 1024:
            roles_str = roles_str[:1021] + "..."
        
        embed = EmbedBuilder.error(
            title="Member Left",
            description=description,
            author=member,
            footer=f"ID: {member.id}",
            fields=[
                ("Roles", roles_str, False),
                ("Member Count", str(guild.member_count) if guild.member_count is not None else "Unknown", True)
            ]
        )
        
        await self.log_event(guild, embed)

async def setup(bot: commands.Bot):
    await bot.add_cog(MemberLeave(bot))
