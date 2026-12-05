"""Entry point for the Mage Trivia Discord Bot."""

import asyncio
import os
import discord
from discord.ext import commands
from dotenv import load_dotenv

from database import JsonDatabase


class MageTriviaBot(commands.Bot):
    def __init__(self):
        intents = discord.Intents.default()
        super().__init__(command_prefix="!", intents=intents)
        self.db = JsonDatabase("data")

    async def setup_hook(self) -> None:
        await self.load_extension("cogs.trivia")
        await self.tree.sync()
        print(f"Synced slash commands for {self.user}")


async def main() -> None:
    load_dotenv()
    token = os.getenv("DISCORD_TOKEN")
    if not token:
        raise RuntimeError("Missing DISCORD_TOKEN in environment or .env file.")

    bot = MageTriviaBot()
    async with bot:
        await bot.start(token)


if __name__ == "__main__":
    asyncio.run(main())
