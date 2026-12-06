import discord
from discord import app_commands
from discord.ext import commands
from .base import BaseLogger
from utils.embed_builder import EmbedBuilder
from utils.logger import get_logger

log = get_logger()

class ErrorLogger(BaseLogger):
    def __init__(self, bot):
        super().__init__(bot)
        # Register global error handler for app commands
        bot.tree.on_error = self.on_app_command_error

    async def _send_error(self, interaction: discord.Interaction, *, content: str = None, embed: discord.Embed = None):
        try:
            kwargs = {"ephemeral": True}
            if embed is not None:
                kwargs["embed"] = embed
            if content is not None:
                kwargs["content"] = content
            if not interaction.response.is_done():
                await interaction.response.send_message(**kwargs)
            else:
                await interaction.followup.send(**kwargs)
        except discord.HTTPException:
            pass

    async def on_app_command_error(self, interaction: discord.Interaction, error: app_commands.AppCommandError):
        if isinstance(error, app_commands.MissingPermissions):
            await self._send_error(
                interaction,
                embed=EmbedBuilder.error("Permission Denied", "You do not have the required permissions to run this command.")
            )
            return
            
        if isinstance(error, app_commands.NoPrivateMessage):
            await self._send_error(
                interaction,
                embed=EmbedBuilder.error("Guild Only", "This command cannot be used in Direct Messages.")
            )
            return

        if isinstance(error, app_commands.BotMissingPermissions):
            missing = ", ".join(error.missing_permissions)
            await self._send_error(
                interaction,
                embed=EmbedBuilder.error("Bot Missing Permissions", f"I do not have the required permissions to execute this command.\nMissing: `{missing}`")
            )
            return

        if isinstance(error, app_commands.CommandOnCooldown):
            await self._send_error(
                interaction,
                embed=EmbedBuilder.error("Cooldown", f"Please wait {error.retry_after:.1f}s before using this command again.")
            )
            return

        log.error(f"App Command Error in {interaction.command.name if interaction.command else 'Unknown'}", exc_info=error)
        
        if interaction.guild:
            embed = EmbedBuilder.error(
                title="Command Error",
                description=f"An error occurred while executing `/{interaction.command.name if interaction.command else 'command'}`.",
                fields=[("Error", str(error)[:1024], False)]
            )
            try:
                await self.log_event(interaction.guild, embed)
            except Exception:
                pass
            
        await self._send_error(interaction, content="An unexpected error occurred.")

async def setup(bot: commands.Bot):
    await bot.add_cog(ErrorLogger(bot))
