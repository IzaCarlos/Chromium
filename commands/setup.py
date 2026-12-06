import discord
import re
from discord import app_commands
from discord.ext import commands
from database.queries import upsert_guild_settings
from utils.embed_builder import EmbedBuilder
from utils.views import ConfirmationView
from utils.permissions import check_bot_permissions, format_missing_permissions, get_modules_to_disable
import discord.utils

class Setup(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    setup_group = app_commands.Group(name="setup", description="Configure the bot for your server")
    
    @app_commands.command(name="commands", description="Show available commands")
    async def cmd_help(self, interaction: discord.Interaction):
        embed = EmbedBuilder.build(
            title="Chromium Help",
            description="Here are the available commands:",
            fields=[
                ("/setup simple", "Configure logs to the current channel.", False),
                ("/setup complex", "Create dedicated logging channels/categories.", False),
                ("/log list", "List status of all logging modules.", False),
                ("/log enable <module>", "Enable a specific logging module.", False),
                ("/log disable <module>", "Disable a specific logging module.", False),
                ("/export", "Export the last 50 logs to a JSON file.", False),
                ("/blacklist add|remove|show", "Blacklist a user, role or channel from logging.", False),
                ("/whitelist add|remove|show", "Whitelist a user or role from logging.", False)
            ]
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)
    


    @setup_group.command(name="simple", description="Use the current channel for all logs")
    @app_commands.guild_only()
    @app_commands.checks.has_permissions(administrator=True)
    @app_commands.checks.cooldown(1, 40, key=lambda i: (i.guild_id, i.user.id))
    async def simple_setup(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=False) 
        
        # Check bot permissions BEFORE showing confirmation
        missing_perms = check_bot_permissions(interaction.guild)
        modules_to_disable = get_modules_to_disable(missing_perms)
        
        # Build confirmation message with permission warnings
        description = f"This will configure **{interaction.channel.mention}** as the log channel for ALL modules.\nExisting settings will be overwritten."
        
        if missing_perms:
            description += "\n\n⚠️ **Permission Issues Detected:**\n"
            description += f"The following modules will be **disabled** due to missing permissions:\n"
            description += format_missing_permissions(missing_perms)
            description += "\n\n*Grant the missing permissions and run `/setup` again to enable these modules.*"
        
        # Confirmation Stage
        view = ConfirmationView(timeout=180.0, author_id=interaction.user.id)
        embed = EmbedBuilder.warning(
            title="Confirm Simple Setup",
            description=description,
            footer="You have 3 minutes to confirm."
        )
        msg = await interaction.followup.send(embed=embed, view=view)
        
        await view.wait()
        
        if view.value is None:
            await msg.edit(content="Setup timed out.", view=None, embed=None)
            return
        elif view.value is False:
            await msg.edit(content="Setup cancelled.", view=None, embed=None)
            return
            
        # Proceed with Setup
        await msg.edit(content="Configuring...", view=None, embed=None)

        default_modules = {
            "MessageDelete": True, "MessageEdit": True, "MemberJoin": True, 
            "MemberLeave": True, "VoiceState": True, "RoleUpdate": True, 
            "ChannelUpdate": True, "ErrorLogger": True, "MemberBan": True,
            "GuildUpdate": True, "EmojiUpdate": True, "MemberKick": True,
            "NicknameUpdate": True, "TimeoutUpdate": True, "WebhookUpdate": True,
            "InviteUpdate": True, "RolePermissionUpdate": True, "AutomodUpdate": True
        }
        
        # Disable modules with missing permissions
        default_modules.update(modules_to_disable)
        
        # Prepare Avatar for Webhooks
        avatar_bytes = None
        try:
            if self.bot.user.display_avatar:
                avatar_bytes = await self.bot.user.display_avatar.read()
        except Exception:
            pass # Fallback to no avatar
            
        # Create Webhook
        try:
            webhook = await interaction.channel.create_webhook(name=self.bot.user.name, avatar=avatar_bytes)
        except Exception as e:
            return await msg.edit(content=f"Setup Failed: Could not create webhook. {str(e)}")

        # In simple setup, everything goes to log_channel_id (legacy field used for fallback/server)
        await upsert_guild_settings(
            guild_id=interaction.guild_id, 
            log_channel_id=interaction.channel_id,
            message_log_id=interaction.channel_id,
            member_log_id=interaction.channel_id,
            log_webhook_url=webhook.url,
            message_webhook_url=webhook.url,
            member_webhook_url=webhook.url,
            enabled_modules=default_modules
        )

        # Push to dashboard
        if hasattr(self.bot, "config_sync"):
            normalized_modules = {
                # Setup gives CamelCase, dashboard wants snake_case
                (re.sub(r'(?<!^)(?=[A-Z])', '_', k).lower()): v 
                for k, v in default_modules.items()
            }
            await self.bot.config_sync.push_config(interaction.guild_id, {
                "log_channel_id": str(interaction.channel_id),
                "enabled_modules": normalized_modules,
                "log_mode": "simple"
            })
        
        embed = EmbedBuilder.success(
            title="Setup Complete",
            description=f"Logging configured for {interaction.channel.mention}. All modules enabled."
        )
        await interaction.followup.send(embed=embed)

    @setup_group.command(name="complex", description="Create dedicated channels and categories")
    @app_commands.guild_only()
    @app_commands.checks.has_permissions(administrator=True)
    @app_commands.checks.cooldown(1, 40, key=lambda i: (i.guild_id, i.user.id))
    async def complex_setup(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=False)
        guild = interaction.guild
        
        # Check bot permissions BEFORE showing confirmation
        missing_perms = check_bot_permissions(guild)
        modules_to_disable = get_modules_to_disable(missing_perms)
        
        # Build confirmation message with permission warnings
        description = "This will create a 'ChromiumLogs' category and 3 channels (server-logs, message-logs, member-logs).\nExisting settings will be overwritten."
        
        if missing_perms:
            description += "\n\n⚠️ **Permission Issues Detected:**\n"
            description += f"The following modules will be **disabled** due to missing permissions:\n"
            description += format_missing_permissions(missing_perms)
            description += "\n\n*Grant the missing permissions and run `/setup` again to enable these modules.*"
        
        # Confirmation Stage
        view = ConfirmationView(timeout=180.0, author_id=interaction.user.id)
        embed = EmbedBuilder.warning(
            title="Confirm Complex Setup",
            description=description,
            footer="You have 3 minutes to confirm."
        )
        msg = await interaction.followup.send(embed=embed, view=view)
        
        await view.wait()
        
        if view.value is None:
            await msg.edit(content="Setup timed out.", view=None, embed=None)
            return
        elif view.value is False:
            await msg.edit(content="Setup cancelled.", view=None, embed=None)
            return

        # Proceed with Setup
        await msg.edit(content="Configuring...", view=None, embed=None)
        
        try:
            # Check for existing Category
            # this would be better if discord allowed categories to have IDs to check for but oh well
            category = discord.utils.get(guild.categories, name="ChromiumLogs")
            if not category:
                category = await guild.create_category("ChromiumLogs")
            
            # Permissions: Deny view for everyone, Allow for bot
            overwrites = {
                guild.default_role: discord.PermissionOverwrite(view_channel=False),
                guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True, embed_links=True)
            }
            
            # Create Channels if they don't exist
            # server-logs
            server_logs = discord.utils.get(category.text_channels, name="server-logs")
            if not server_logs:
                server_logs = await guild.create_text_channel("server-logs", category=category, overwrites=overwrites)
                
            # message-logs
            message_logs = discord.utils.get(category.text_channels, name="message-logs")
            if not message_logs:
                message_logs = await guild.create_text_channel("message-logs", category=category, overwrites=overwrites)
                
            # member-logs (user-logs)
            member_logs = discord.utils.get(category.text_channels, name="member-logs")
            if not member_logs:
                member_logs = await guild.create_text_channel("member-logs", category=category, overwrites=overwrites)
            
            default_modules = {
                "MessageDelete": True, "MessageEdit": True, "MemberJoin": True, 
                "MemberLeave": True, "VoiceState": True, "RoleUpdate": True, 
                "ChannelUpdate": True, "ErrorLogger": True, "MemberBan": True,
                "GuildUpdate": True, "EmojiUpdate": True, "MemberKick": True,
                "NicknameUpdate": True, "TimeoutUpdate": True, "WebhookUpdate": True,
                "InviteUpdate": True, "RolePermissionUpdate": True, "AutomodUpdate": True
            }
            
            # Disable modules with missing permissions
            default_modules.update(modules_to_disable)
            
            # Prepare Avatar
            avatar_bytes = None
            try:
                if self.bot.user.display_avatar:
                    avatar_bytes = await self.bot.user.display_avatar.read()
            except Exception:
                pass
            
            # Helper to create or get webhook
            async def get_or_create_webhook(channel):
                bot_id = self.bot.user.id
                try:
                    for wh in await channel.webhooks():
                        if wh.user and wh.user.id == bot_id:
                            return wh

                except Exception as e:
                    raise e
                
                try:
                    return await channel.create_webhook(name=self.bot.user.name, avatar=avatar_bytes)
                except Exception as e:
                    return None

            # Create Webhooks
            server_wh = await get_or_create_webhook(server_logs)
            message_wh = await get_or_create_webhook(message_logs)
            member_wh = await get_or_create_webhook(member_logs)
            
            await upsert_guild_settings(
                guild_id=guild.id, 
                log_channel_id=server_logs.id,
                message_log_id=message_logs.id,
                member_log_id=member_logs.id,
                log_webhook_url=server_wh.url if server_wh else None,
                message_webhook_url=message_wh.url if message_wh else None,
                member_webhook_url=member_wh.url if member_wh else None,
                enabled_modules=default_modules
            )

            # Push to dashboard
            if hasattr(self.bot, "config_sync"):
                normalized_modules = {
                    (re.sub(r'(?<!^)(?=[A-Z])', '_', k).lower()): v 
                    for k, v in default_modules.items()
                }
                await self.bot.config_sync.push_config(guild.id, {
                    "log_channel_id": str(server_logs.id),
                    "complex_logs": {
                        "system": str(server_logs.id),
                        "message": str(message_logs.id),
                        "member": str(member_logs.id)
                    },
                    "enabled_modules": normalized_modules,
                    "log_mode": "complex"
                })
            
            embed = EmbedBuilder.success(
                title="Complex Setup Complete",
                description="Server logging channels created.",
                fields=[
                    ("Category", category.name, True),
                    ("Server Logs", server_logs.mention, True),
                    ("Message Logs", message_logs.mention, True),
                    ("Member Logs", member_logs.mention, True)
                ]
            )
            await interaction.followup.send(embed=embed)
            
        except discord.Forbidden:
            await interaction.followup.send(
                embed=EmbedBuilder.error("Permission Error", "I need 'Manage Channels' permission to perform complex setup.")
            )
        except Exception as e:
            await interaction.followup.send(
                embed=EmbedBuilder.error("Setup Failed", f"An error occurred: {str(e)}")
            )

async def setup(bot: commands.Bot):
    await bot.add_cog(Setup(bot))
