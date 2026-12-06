import discord
from discord import app_commands
from discord.ext import commands
from typing import Literal
from database.queries import get_guild_settings, upsert_guild_settings, delete_guild_settings
from utils.embed_builder import EmbedBuilder
from utils.permissions import MODULE_PERMISSIONS, PERMISSION_DISPLAY_NAMES
from utils.views import ConfirmationView

# List of all available modules for autocomplete/validation
MODULES = [
    "MessageDelete", "MessageEdit", "MemberJoin", "MemberLeave", 
    "VoiceState", "RoleUpdate", "ChannelUpdate", "ErrorLogger",
    "MemberBan", "GuildUpdate", "EmojiUpdate", "MemberKick", "NicknameUpdate",
    "TimeoutUpdate", "WebhookUpdate", "InviteUpdate", "AutoLog", "AutomodUpdate"
]

# Module information for /log info command
MODULE_INFO = {
    "MessageDelete": {
        "description": "Logs when messages are deleted, including content, author, and attachments.",
        "events": ["on_message_delete", "on_bulk_message_delete"],
        "channel": "message-logs"
    },
    "MessageEdit": {
        "description": "Logs when messages are edited, showing before/after content.",
        "events": ["on_message_edit"],
        "channel": "message-logs"
    },
    "MemberJoin": {
        "description": "Logs when new members join the server, including account age.",
        "events": ["on_member_join"],
        "channel": "member-logs"
    },
    "MemberLeave": {
        "description": "Logs when members leave the server, showing their roles.",
        "events": ["on_member_remove"],
        "channel": "member-logs"
    },
    "VoiceState": {
        "description": "Logs voice channel activity: joins, leaves, moves, mutes, and deafens.",
        "events": ["on_voice_state_update"],
        "channel": "member-logs"
    },
    "RoleUpdate": {
        "description": "Logs role changes: creation, deletion, and modifications (name, color, permissions).",
        "events": ["on_guild_role_create", "on_guild_role_delete", "on_guild_role_update", "on_member_update"],
        "channel": "server-logs"
    },
    "ChannelUpdate": {
        "description": "Logs channel changes: creation, deletion, and modifications.",
        "events": ["on_guild_channel_create", "on_guild_channel_delete", "on_guild_channel_update"],
        "channel": "server-logs"
    },
    "ErrorLogger": {
        "description": "Logs command errors and sends user-friendly error messages.",
        "events": ["on_command_error", "on_app_command_error"],
        "channel": "N/A (typically server-logs)"
    },
    "MemberBan": {
        "description": "Logs when members are banned or unbanned, with executor from audit log.",
        "events": ["on_member_ban", "on_member_unban"],
        "channel": "member-logs"
    },
    "GuildUpdate": {
        "description": "Logs server setting changes (name, icon, verification level, etc.).",
        "events": ["on_guild_update"],
        "channel": "server-logs"
    },
    "EmojiUpdate": {
        "description": "Logs emoji additions, removals, and changes.",
        "events": ["on_guild_emojis_update"],
        "channel": "server-logs"
    },
    "MemberKick": {
        "description": "Logs kick events using audit log to identify the executor.",
        "events": ["on_member_remove"],
        "channel": "member-logs"
    },
    "NicknameUpdate": {
        "description": "Logs when members change their nicknames.",
        "events": ["on_member_update"],
        "channel": "member-logs"
    },
    "TimeoutUpdate": {
        "description": "Logs when members are timed out or timeout is removed.",
        "events": ["on_member_update"],
        "channel": "member-logs"
    },
    "WebhookUpdate": {
        "description": "Logs webhook creation, deletion, and modifications.",
        "events": ["on_webhooks_update"],
        "channel": "server-logs"
    },
    "InviteUpdate": {
        "description": "Logs invite creation and deletion.",
        "events": ["on_invite_create", "on_invite_delete"],
        "channel": "server-logs"
    },
    "AutoLog": {
        "description": "Automatically restores and protects log entries from being deleted in log channels.",
        "events": ["on_message_delete"],
        "channel": "(Same as deleted message)"
    },
    "AutomodUpdate": {
        "description": "Logs AutoMod rule changes and AutoMod rule triggers.",
        "events": ["on_automod_rule_create", "on_automod_rule_update", "on_automod_rule_delete", "on_automod_action"],
        "channel": "server-logs"
    }
}

class LogManagement(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    async def _send_config_log(self, guild: discord.Guild, embed: discord.Embed):
        from utils.rate_limiter import send_with_backoff
        try:
            res = await get_guild_settings(guild.id)
            if not res or not res[0]:
                return
            log_id = res[0]
            log_wh = res[3]
            
            if log_wh:
                success, _ = await send_with_backoff(
                    lambda: discord.Webhook.from_url(
                        log_wh, session=self.bot.http_session, client=self.bot
                    ).send(embed=embed)
                )
                if success:
                    return
            
            if log_id:
                channel = guild.get_channel(log_id)
                if channel:
                    await send_with_backoff(lambda: channel.send(embed=embed))
        except Exception:
            pass

    log_group = app_commands.Group(name="log", description="Manage logging modules")

    @log_group.command(name="list", description="List all modules and their status")
    @app_commands.guild_only()
    @app_commands.checks.has_permissions(manage_guild=True)
    @app_commands.checks.cooldown(1, 40, key=lambda i: (i.guild_id, i.user.id))
    async def list_modules(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=False)
        # Unpack local settings
        res = await get_guild_settings(interaction.guild_id)
        if not res or not res[0]: # Check if log_id is set
             await interaction.followup.send(
                embed=EmbedBuilder.error("Not Configured", "This server does not have Chromium configured! Run `/setup` first.")
            )
             return
             
        local_enabled = res[6] 
        
        # Check dashboard sync
        dashboard_cfg = {}
        if hasattr(self.bot, "config_sync"):
            dashboard_cfg = self.bot.config_sync.get(interaction.guild_id)
        dashboard_enabled = dashboard_cfg.get("enabled_modules", {})

        status_text = ""
        import re
        for module in MODULES:
            # Local state
            is_local_enabled = local_enabled.get(module, False)
            
            # Dashboard state (normalized)
            normalized_name = re.sub(r'(?<!^)(?=[A-Z])', '_', module).lower()
            is_dash_enabled = dashboard_enabled.get(normalized_name, True) # Default to true if not in dash
            
            if is_dash_enabled is False:
                icon = "🚫" # Globally Disabled
                note = " (Globally Disabled)"
            else:
                icon = "✅" if is_local_enabled else "❌"
                note = ""
                
            status_text += f"{icon} **{module}**{note}\n"
            
        embed = EmbedBuilder.build(
            title="Logging Modules",
            description=status_text
        )
        await interaction.followup.send(embed=embed)

    @log_group.command(name="info", description="Show detailed information about a logging module")
    @app_commands.guild_only()
    @app_commands.checks.has_permissions(manage_guild=True)
    async def module_info(self, interaction: discord.Interaction, module: str):
        await interaction.response.defer(ephemeral=True)
        if module not in MODULES:
            await interaction.edit_original_response(
                embed=EmbedBuilder.error(
                    "Module Not Found",
                    f"`{module}` is not a valid module.\n\n**Troubleshooting:**\n• Use the autocomplete suggestions\n• Run `/log list` to see all modules"
                )
            )
            return
        
        info = MODULE_INFO.get(module, {})
        perms = MODULE_PERMISSIONS.get(module, [])
        
        # Format permissions
        if perms:
            perm_names = [PERMISSION_DISPLAY_NAMES.get(p, p) for p in perms]
            perm_text = ", ".join(perm_names)
        else:
            perm_text = "None required"
        
        # Format events
        events = info.get("events", [])
        events_text = ", ".join(f"`{e}`" for e in events) if events else "N/A"
        
        embed = EmbedBuilder.build(
            title=f"📋 {module}",
            description=info.get("description", "No description available."),
            fields=[
                ("Required Permissions", perm_text, False),
                ("Discord Events", events_text, False),
                ("Default Channel", info.get("channel", "server-logs"), True)
            ]
        )
        await interaction.edit_original_response(embed=embed)
    
    @module_info.autocomplete('module')
    async def module_info_autocomplete(self, interaction: discord.Interaction, current: str):
        return [
            app_commands.Choice(name=m, value=m)
            for m in MODULES if current.lower() in m.lower()
        ][:25]

    @log_group.command(name="enable", description="Enable logging module(s) (comma separated or 'All')")
    @app_commands.guild_only()
    @app_commands.checks.has_permissions(manage_guild=True)
    @app_commands.checks.cooldown(1, 40, key=lambda i: (i.guild_id, i.user.id))
    async def enable_module(self, interaction: discord.Interaction, modules: str):
        await interaction.response.defer()
        
        if modules.strip().lower() == "all":
            target_modules = MODULES
        else:
            import re
            parts = [m.strip() for m in re.split(r'[,\s]+', modules) if m.strip()]
            target_modules = [m for m in parts if m in MODULES]
            
            if not target_modules:
                await interaction.followup.send("Invalid module(s) provided. Check spelling or use 'All'.", ephemeral=True)
                return
                
        update_dict = {m: True for m in target_modules}
        await upsert_guild_settings(interaction.guild_id, enabled_modules=update_dict)
        
        module_list_str = ", ".join(target_modules)
        if len(module_list_str) > 1000:
            module_list_str = f"{len(target_modules)} modules"
            
        await interaction.followup.send(
            embed=EmbedBuilder.success("Modules Enabled", f"Successfully enabled: **{module_list_str}**")
        )
        
        embed = EmbedBuilder.warning(
            "⚙️ Configuration Changed",
            f"**{interaction.user.mention}** enabled: `{module_list_str}`"
        )
        await self._send_config_log(interaction.guild, embed)
        
    @enable_module.autocomplete('modules')
    async def enable_module_autocomplete(self, interaction: discord.Interaction, current: str):
        parts = current.split(',')
        prefix = ",".join(parts[:-1])
        if prefix:
            prefix += ","
            
        search_term = parts[-1].strip().lower()
        choices = []
        
        if not prefix and 'all' in "all".lower():
            choices.append(app_commands.Choice(name="All Modules (Mass Enable)", value="All"))
            
        for m in MODULES:
            if search_term in m.lower():
                choice_name = f"{prefix} {m}".strip()
                choice_value = f"{prefix}{m}"
                if len(choice_name) <= 100:
                    choices.append(app_commands.Choice(name=choice_name, value=choice_value))
                
        return choices[:25]

    @log_group.command(name="disable", description="Disable logging module(s) (comma separated or 'All')")
    @app_commands.guild_only()
    @app_commands.checks.has_permissions(manage_guild=True)
    @app_commands.checks.cooldown(1, 40, key=lambda i: (i.guild_id, i.user.id))
    async def disable_module(self, interaction: discord.Interaction, modules: str):
        await interaction.response.defer()
        
        if modules.strip().lower() == "all":
            target_modules = MODULES
        else:
            import re
            parts = [m.strip() for m in re.split(r'[,\s]+', modules) if m.strip()]
            target_modules = [m for m in parts if m in MODULES]
            
            if not target_modules:
                await interaction.followup.send("Invalid module(s) provided. Check spelling or use 'All'.", ephemeral=True)
                return

        update_dict = {m: False for m in target_modules}
        await upsert_guild_settings(interaction.guild_id, enabled_modules=update_dict)
        
        module_list_str = ", ".join(target_modules)
        if len(module_list_str) > 1000:
            module_list_str = f"{len(target_modules)} modules"
            
        await interaction.followup.send(
            embed=EmbedBuilder.success("Modules Disabled", f"Successfully disabled: **{module_list_str}**")
        )
        
        embed = EmbedBuilder.warning(
            "⚠️ Security Alert: Configuration Changed",
            f"**{interaction.user.mention}** disabled: `{module_list_str}`"
        )
        embed.color = discord.Color.dark_red()
        await self._send_config_log(interaction.guild, embed)

    @disable_module.autocomplete('modules')
    async def disable_module_autocomplete(self, interaction: discord.Interaction, current: str):
        parts = current.split(',')
        prefix = ",".join(parts[:-1])
        if prefix:
            prefix += ","
            
        search_term = parts[-1].strip().lower()
        choices = []
        
        if not prefix and 'all' in "all".lower():
            choices.append(app_commands.Choice(name="All Modules (Mass Disable)", value="All"))
            
        for m in MODULES:
            if search_term in m.lower():
                choice_name = f"{prefix} {m}".strip()
                choice_value = f"{prefix}{m}"
                if len(choice_name) <= 100:
                    choices.append(app_commands.Choice(name=choice_name, value=choice_value))
                
        return choices[:25]

    @log_group.command(name="channel", description="Move all logging to a new channel (Simple Setup only)")
    @app_commands.guild_only()
    @app_commands.checks.has_permissions(manage_guild=True)
    @app_commands.checks.cooldown(1, 10, key=lambda i: (i.guild_id, i.user.id))
    async def change_log_channel(self, interaction: discord.Interaction, channel: discord.TextChannel):
        await interaction.response.defer(ephemeral=True)
        res = await get_guild_settings(interaction.guild_id)
        log_id = res[0]
        
        # Check if configured
        if not log_id:
            await interaction.response.edit_message(
                embed=EmbedBuilder.error("Not Configured", "This server does not have Chromium configured! Run `/setup` first."),
                ephemeral=True
            )
            return

        # Check if Simple or Complex
        # In simple setup, log_id, msg_id, and mem_id are usually the same (or at least log_id is the main driver).
        # We'll check if they are all identical OR if only log_id is set.
        # If they are different, it implies a complex setup (or manual tinkering).
        
        # Helper to get unique non-None IDs
        ids = {x for x in res[0:3] if x is not None} # log_id, msg_id, mem_id
        
        is_simple = len(ids) == 1
        
        if not is_simple:
            await interaction.response.edit_message(
                embed=EmbedBuilder.error(
                    "Complex Setup Detected", 
                    "This server uses a custom/complex channel configuration.\n"
                    "You cannot use `/channel` to move everything at once.\n"
                    "Please rename or move the individual channels manually in your server settings."
                ),
                ephemeral=True
            )
            return
            
        # Create Webhook for the new channel to maintain webhook functionality
        webhook_url = None
        try:
            # Prepare Avatar
            avatar_bytes = None
            if self.bot.user.display_avatar:
                avatar_bytes = await self.bot.user.display_avatar.read()
                
            webhook = await channel.create_webhook(name=self.bot.user.name, avatar=avatar_bytes)
            webhook_url = webhook.url
        except Exception:
            # If webhook creation fails, we just won't update the URL fields
            pass

        # Update All to New Channel
        await upsert_guild_settings(
            guild_id=interaction.guild_id,
            log_channel_id=channel.id,
            message_log_id=channel.id,
            member_log_id=channel.id,
            log_webhook_url=webhook_url,
            message_webhook_url=webhook_url,
            member_webhook_url=webhook_url
        )
        
        await interaction.response.edit_message(
            embed=EmbedBuilder.success(
                "Channel Updated",
                f"All logging has been moved to {channel.mention}."
            )
        )
        
        embed = EmbedBuilder.warning(
            "⚙️ Configuration Changed",
            f"**{interaction.user.mention}** redirected all logging channels to {channel.mention}."
        )
        await self._send_config_log(interaction.guild, embed)

    @log_group.command(name="delete", description="Soft delete the guild logging setup and pause all log activity")
    @app_commands.guild_only()
    @app_commands.checks.has_permissions(manage_guild=True)
    @app_commands.checks.cooldown(1, 40, key=lambda i: (i.guild_id, i.user.id))
    async def delete_logs(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)
        res = await get_guild_settings(interaction.guild_id)
        log_id = res[0]

        if not log_id:
            await interaction.followup.send(
                embed=EmbedBuilder.error("Not Configured", "This server does not have Chromium configured! Run `/setup` first."),
                ephemeral=True
            )
            return

        view = ConfirmationView(author_id=interaction.user.id, timeout=180.0)
        embed = EmbedBuilder.warning(
            "Confirm Deletion",
            "This will soft-delete the current logging configuration and pause all log activity for this guild. "
            "If you want the bot to log again, you will need to run `/setup` again."
        )
        await interaction.followup.send(embed=embed, view=view, ephemeral=True)
        await view.wait()

        if view.value is not True:
            await interaction.followup.send(
                embed=EmbedBuilder.info("Cancelled", "Soft delete cancelled. Logging remains active."),
                ephemeral=True
            )
            return

        before_embed = EmbedBuilder.warning(
            "⚙️ Configuration Soft-Deleted",
            f"**{interaction.user.mention}** has soft-deleted this server's logging configuration. Logging is now paused."
        )
        await self._send_config_log(interaction.guild, before_embed)
        await delete_guild_settings(interaction.guild_id)

        await interaction.followup.send(
            embed=EmbedBuilder.success(
                "Logging Paused",
                "The server's logging setup has been soft-deleted and log activity is now paused. "
                "Run `/setup` to restore logging."
            ),
            ephemeral=True
        )


async def setup(bot: commands.Bot):
    await bot.add_cog(LogManagement(bot))
