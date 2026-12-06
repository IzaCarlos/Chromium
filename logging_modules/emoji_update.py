import discord
from discord.ext import commands
from .base import BaseLogger
from utils.embed_builder import EmbedBuilder

class EmojiUpdate(BaseLogger):
    @commands.Cog.listener()
    async def on_guild_emojis_update(self, guild: discord.Guild, before: list[discord.Emoji], after: list[discord.Emoji]):
        if not await self.should_log(guild):
            return

        before_map = {e.id: e for e in before}
        after_map = {e.id: e for e in after}

        added = [e for eid, e in after_map.items() if eid not in before_map]
        removed = [e for eid, e in before_map.items() if eid not in after_map]
        renamed = [
            (before_map[eid], after_map[eid])
            for eid in (before_map.keys() & after_map.keys())
            if before_map[eid].name != after_map[eid].name
        ]

        if not added and not removed and not renamed:
            return

        for emoji in added:
            embed = EmbedBuilder.success(
                title="Emoji Added",
                description=f"Emoji {emoji} (`{emoji.name}`) was added.",
                fields=[("ID", emoji.id, True), ("Animated", str(emoji.animated), True)]
            )
            embed.set_thumbnail(url=emoji.url)
            await self.log_event(guild, embed)

        for emoji in removed:
            embed = EmbedBuilder.error(
                title="Emoji Deleted",
                description=f"Emoji `{emoji.name}` was deleted.",
                fields=[("ID", emoji.id, True)]
            )
            embed.set_thumbnail(url=emoji.url)
            await self.log_event(guild, embed)

        for b_emoji, a_emoji in renamed:
            embed = EmbedBuilder.warning(
                title="Emoji Renamed",
                description=f"Emoji {a_emoji} was renamed: `{b_emoji.name}` → `{a_emoji.name}`.",
                fields=[("ID", a_emoji.id, True)]
            )
            embed.set_thumbnail(url=a_emoji.url)
            await self.log_event(guild, embed)

    @commands.Cog.listener()
    async def on_guild_stickers_update(self, guild: discord.Guild, before: list[discord.GuildSticker], after: list[discord.GuildSticker]):
        if not await self.should_log(guild):
            return

        before_map = {s.id: s for s in before}
        after_map = {s.id: s for s in after}

        for sticker in (s for sid, s in after_map.items() if sid not in before_map):
            embed = EmbedBuilder.success(
                title="Sticker Added",
                description=f"Sticker `{sticker.name}` was added.",
                fields=[("ID", sticker.id, True)]
            )
            embed.set_thumbnail(url=sticker.url)
            await self.log_event(guild, embed)

        for sticker in (s for sid, s in before_map.items() if sid not in after_map):
            embed = EmbedBuilder.error(
                title="Sticker Deleted",
                description=f"Sticker `{sticker.name}` was deleted.",
                fields=[("ID", sticker.id, True)]
            )
            embed.set_thumbnail(url=sticker.url)
            await self.log_event(guild, embed)

        for sid in (before_map.keys() & after_map.keys()):
            b_s, a_s = before_map[sid], after_map[sid]
            if b_s.name != a_s.name:
                embed = EmbedBuilder.warning(
                    title="Sticker Renamed",
                    description=f"Sticker renamed: `{b_s.name}` → `{a_s.name}`.",
                    fields=[("ID", a_s.id, True)]
                )
                embed.set_thumbnail(url=a_s.url)
                await self.log_event(guild, embed)

    @commands.Cog.listener()
    async def on_soundboard_sound_create(self, sound: discord.SoundboardSound):
        if not sound.guild or not await self.should_log(sound.guild):
            return
        embed = EmbedBuilder.success(
            title="Soundboard Sound Added",
            description=f"Sound `{sound.name}` was added.",
            fields=[("ID", sound.id, True), ("Volume", f"{round(sound.volume * 100)}%", True)]
        )
        await self.log_event(sound.guild, embed)

    @commands.Cog.listener()
    async def on_soundboard_sound_delete(self, sound: discord.SoundboardSound):
        if not sound.guild or not await self.should_log(sound.guild):
            return
        embed = EmbedBuilder.error(
            title="Soundboard Sound Deleted",
            description=f"Sound `{sound.name}` was deleted.",
            fields=[("ID", sound.id, True)]
        )
        await self.log_event(sound.guild, embed)

    @commands.Cog.listener()
    async def on_soundboard_sound_update(self, before: discord.SoundboardSound, after: discord.SoundboardSound):
        if not after.guild or not await self.should_log(after.guild):
            return
        changes = []
        if before.name != after.name:
            changes.append(f"Name: `{before.name}` → `{after.name}`")
        if before.volume != after.volume:
            changes.append(f"Volume: `{round(before.volume * 100)}%` → `{round(after.volume * 100)}%`")
        if before.emoji != after.emoji:
            changes.append(f"Emoji: {before.emoji or 'None'} → {after.emoji or 'None'}")
        if not changes:
            return
        embed = EmbedBuilder.warning(
            title="Soundboard Sound Updated",
            description=f"Sound `{after.name}` updated.\n" + "\n".join(changes),
            fields=[("ID", after.id, True)]
        )
        await self.log_event(after.guild, embed)

async def setup(bot: commands.Bot):
    await bot.add_cog(EmojiUpdate(bot))
