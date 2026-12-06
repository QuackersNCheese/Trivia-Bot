"""Slash commands for coding trivia, topic profile customization, and Mage ranks."""

import asyncio
from typing import Any

import discord
from discord import app_commands
from discord.ext import commands

import config
from utils import get_mage_rank, render_progress_bar, select_next_question

CHOICE_LABELS = ["A", "B", "C", "D"]


class TopicSelect(discord.ui.Select):
    def __init__(self, current_topics: list[str]):
        options = []
        for key, meta in config.TOPICS.items():
            options.append(
                discord.SelectOption(
                    label=meta["label"],
                    value=key,
                    description=meta["description"][:100],
                    emoji=meta["emoji"],
                    default=(key in current_topics),
                )
            )
        super().__init__(
            placeholder="Select the coding topics you want to be quizzed on...",
            min_values=1,
            max_values=len(options),
            options=options,
        )

    async def callback(self, interaction: discord.Interaction) -> None:
        cog: TriviaCog = self.view.cog  # type: ignore[attr-defined]
        profile = await asyncio.to_thread(
            cog.db.set_selected_topics, interaction.user.id, list(self.values)
        )
        chosen = [
            f"{config.TOPICS[t]['emoji']} **{config.TOPICS[t]['label']}**"
            for t in profile["selected_topics"]
        ]
        await interaction.response.edit_message(
            content=(
                "✅ **Profile updated!** Your `/trivia` pool now draws from:\n"
                + ", ".join(chosen)
            ),
            view=None,
        )


class TopicSelectView(discord.ui.View):
    def __init__(self, cog: "TriviaCog", user_id: int, current_topics: list[str]):
        super().__init__(timeout=60.0)
        self.cog = cog
        self.user_id = user_id
        self.add_item(TopicSelect(current_topics))

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.user_id:
            await interaction.response.send_message(
                "Run `/topics` yourself to customize your own quiz profile!",
                ephemeral=True,
            )
            return False
        return True


class TriviaButton(discord.ui.Button):
    def __init__(self, choice_index: int, label_text: str):
        super().__init__(
            style=discord.ButtonStyle.secondary,
            label=f"{CHOICE_LABELS[choice_index]}. {label_text[:75]}",
            custom_id=f"trivia_choice_{choice_index}",
        )
        self.choice_index = choice_index

    async def callback(self, interaction: discord.Interaction) -> None:
        view: TriviaView = self.view  # type: ignore[assignment]
        await view.handle_answer(interaction, self.choice_index)


class TriviaView(discord.ui.View):
    def __init__(
        self,
        cog: "TriviaCog",
        player: discord.User | discord.Member,
        question: dict[str, Any],
    ):
        super().__init__(timeout=config.TRIVIA_TIMEOUT)
        self.cog = cog
        self.player = player
        self.question = question
        self.answered = False
        self.message: discord.Message | None = None

        for idx, choice_text in enumerate(question["choices"]):
            self.add_item(TriviaButton(idx, choice_text))

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.player.id:
            await interaction.response.send_message(
                f"This trial belongs to {self.player.mention}! Run `/trivia` to start your own.",
                ephemeral=True,
            )
            return False
        return True

    def _disable_all_buttons(self, chosen_idx: int | None = None) -> None:
        correct_idx = self.question["answer"]
        for item in self.children:
            if isinstance(item, TriviaButton):
                item.disabled = True
                if item.choice_index == correct_idx:
                    item.style = discord.ButtonStyle.success
                elif chosen_idx is not None and item.choice_index == chosen_idx:
                    item.style = discord.ButtonStyle.danger

    async def handle_answer(self, interaction: discord.Interaction, chosen_idx: int) -> None:
        if self.answered:
            return
        self.answered = True
        self.stop()

        correct_idx = self.question["answer"]
        is_correct = chosen_idx == correct_idx
        self._disable_all_buttons(chosen_idx)

        old_profile = await asyncio.to_thread(self.cog.db.get_profile, self.player.id)
        old_rank = get_mage_rank(old_profile["points"])

        outcome = await asyncio.to_thread(
            self.cog.db.record_question_attempt,
            self.player.id,
            self.question["id"],
            self.question["topic"],
            is_correct,
            self.player.display_name,
        )
        new_profile = outcome["profile"]
        q_rec = outcome["question_record"]
        new_rank = get_mage_rank(new_profile["points"])

        topic_meta = config.TOPICS[self.question["topic"]]
        correct_text = f"**{CHOICE_LABELS[correct_idx]}.** {self.question['choices'][correct_idx]}"

        if is_correct:
            embed = discord.Embed(
                title=f"{topic_meta['emoji']} Correct! +1 Arcane Point",
                description=self.question["question"],
                color=discord.Color.green(),
            )
            status_lines = [
                f"**Answer:** {correct_text}",
                f"**Total Arcane Points:** `{new_profile['points']}` ({new_rank['emoji']} {new_rank['title']})",
                f"**Question Mastery:** Answered correctly `{q_rec['times_correct']}/{q_rec['times_asked']}` times",
            ]
            if new_rank["index"] > old_rank["index"]:
                status_lines.append(
                    f"🎉 **RANK UP!** You ascended from **{old_rank['title']}** to **{new_rank['emoji']} {new_rank['title']}**!"
                )
        else:
            embed = discord.Embed(
                title=f"{topic_meta['emoji']} Incorrect!",
                description=self.question["question"],
                color=discord.Color.red(),
            )
            status_lines = [
                f"**Your Pick:** {CHOICE_LABELS[chosen_idx]}. {self.question['choices'][chosen_idx]}",
                f"**Correct Answer:** {correct_text}",
                f"**Total Arcane Points:** `{new_profile['points']}` ({new_rank['emoji']} {new_rank['title']})",
            ]

        if self.question.get("explanation"):
            status_lines.append(f"\n💡 **Grimoire Note:** {self.question['explanation']}")

        embed.add_field(name="Outcome", value="\n".join(status_lines), inline=False)
        await interaction.response.edit_message(embed=embed, view=self)

    async def on_timeout(self) -> None:
        if self.answered:
            return
        self.answered = True
        self._disable_all_buttons(chosen_idx=None)

        await asyncio.to_thread(
            self.cog.db.record_question_attempt,
            self.player.id,
            self.question["id"],
            self.question["topic"],
            False,
        )

        correct_idx = self.question["answer"]
        topic_meta = config.TOPICS[self.question["topic"]]
        embed = discord.Embed(
            title=f"⏳ Time's Up! ({topic_meta['label']})",
            description=self.question["question"],
            color=discord.Color.orange(),
        )
        detail = f"**Correct Answer:** **{CHOICE_LABELS[correct_idx]}.** {self.question['choices'][correct_idx]}"
        if self.question.get("explanation"):
            detail += f"\n💡 **Grimoire Note:** {self.question['explanation']}"
        embed.add_field(name="Result", value=detail, inline=False)

        if self.message:
            try:
                await self.message.edit(embed=embed, view=self)
            except discord.HTTPException:
                pass


class TriviaCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.db = bot.db  # type: ignore[attr-defined]

    @app_commands.command(name="trivia", description="Answer a coding trivia question from your chosen topics.")
    async def trivia(self, interaction: discord.Interaction) -> None:
        remaining = self.db.try_start_cooldown(
            interaction.user.id, "trivia", config.TRIVIA_COOLDOWN
        )
        if remaining > 0:
            await interaction.response.send_message(
                f"⏳ Your mana is recharging! Try `/trivia` again in **{remaining:.1f}s**.",
                ephemeral=True,
            )
            return

        profile = await asyncio.to_thread(
            self.db.get_profile, interaction.user.id, interaction.user.display_name
        )
        selected_topics = profile.get("selected_topics", config.DEFAULT_TOPICS)
        pool = self.db.get_questions_for_topics(selected_topics)

        if not pool:
            await interaction.response.send_message(
                "❌ No questions found for your selected topics. Use `/topics` to pick active subjects.",
                ephemeral=True,
            )
            return

        history = await asyncio.to_thread(
            self.db.get_user_question_history, interaction.user.id
        )
        question = select_next_question(pool, history)
        assert question is not None

        topic_meta = config.TOPICS[question["topic"]]
        q_hist = history.get(question["id"], {"times_asked": 0, "times_correct": 0})
        seen_badge = (
            "🆕 New Question"
            if q_hist["times_asked"] == 0
            else f"🔁 Seen {q_hist['times_asked']}x (Solved {q_hist['times_correct']}x)"
        )

        choices_text = "\n".join(
            f"**{CHOICE_LABELS[i]}.** {choice}"
            for i, choice in enumerate(question["choices"])
        )

        embed = discord.Embed(
            title=f"{topic_meta['emoji']} {topic_meta['label']} Trial",
            description=f"**{question['question']}**\n\n{choices_text}",
            color=discord.Color.blurple(),
        )
        embed.set_footer(
            text=f"ID: {question['id']} • {seen_badge} • {int(config.TRIVIA_TIMEOUT)}s to answer"
        )

        view = TriviaView(self, interaction.user, question)
        await interaction.response.send_message(embed=embed, view=view)
        view.message = await interaction.original_response()

    @app_commands.command(name="topics", description="Choose which coding topics appear in your trivia profile.")
    async def topics(self, interaction: discord.Interaction) -> None:
        profile = await asyncio.to_thread(self.db.get_profile, interaction.user.id)
        current = profile.get("selected_topics", config.DEFAULT_TOPICS)
        current_labels = [
            f"{config.TOPICS[t]['emoji']} {config.TOPICS[t]['label']}"
            for t in current
            if t in config.TOPICS
        ]
        view = TopicSelectView(self, interaction.user.id, current)
        await interaction.response.send_message(
            content=(
                "**Customize Your Mage Curriculum**\n"
                f"Currently active: {', '.join(current_labels)}\n"
                "Select one or more subjects below:"
            ),
            view=view,
            ephemeral=True,
        )

    @app_commands.command(name="rank", description="Check your Mage rank, Arcane Points, and subject stats.")
    @app_commands.describe(member="Member to inspect (defaults to you)")
    async def rank(
        self,
        interaction: discord.Interaction,
        member: discord.Member | None = None,
    ) -> None:
        target = member or interaction.user
        profile = await asyncio.to_thread(self.db.get_profile, target.id)
        points = profile.get("points", 0)
        answered = profile.get("questions_answered", 0)
        rank_info = get_mage_rank(points)

        bar = render_progress_bar(rank_info["progress_pct"])
        if rank_info["next_points"] is not None:
            pts_needed = rank_info["next_points"] - points
            progress_line = (
                f"`{bar}` **{points} / {rank_info['next_points']} pts**\n"
                f"*{pts_needed} more point(s) to reach {rank_info['next_emoji']} {rank_info['next_title']}*"
            )
        else:
            progress_line = f"`{bar}` **{points} pts (MAX RANK)**"

        accuracy = (points / answered * 100) if answered > 0 else 0.0
        topic_lines = []
        active_set = set(profile.get("selected_topics", []))
        for key, meta in config.TOPICS.items():
            stats = profile.get("topic_stats", {}).get(key, {"asked": 0, "correct": 0})
            marker = "✅" if key in active_set else "⬜"
            topic_lines.append(
                f"{marker} {meta['emoji']} **{meta['label']}**: {stats['correct']}/{stats['asked']}"
            )

        embed = discord.Embed(
            title=f"{rank_info['emoji']} {target.display_name} — {rank_info['title']}",
            color=rank_info["color"],
        )
        embed.add_field(name="Mage Progression", value=progress_line, inline=False)
        embed.add_field(
            name="Overall Record",
            value=f"**Arcane Points:** `{points}` | **Attempts:** `{answered}` | **Accuracy:** `{accuracy:.1f}%`",
            inline=False,
        )
        embed.add_field(
            name="Subject Breakdown (✅ = Enabled in /topics)",
            value="\n".join(topic_lines),
            inline=False,
        )
        await interaction.response.send_message(embed=embed)

    @app_commands.command(name="ranks", description="View all Mage ranks and Arcane Point requirements.")
    async def ranks(self, interaction: discord.Interaction) -> None:
        lines = [
            f"{emoji} **{title}** — `{min_pts}` Arcane Point{'s' if min_pts != 1 else ''}"
            for min_pts, title, emoji, _ in config.MAGE_RANKS
        ]
        embed = discord.Embed(
            title="🧙 Mage Rank Ladder",
            description="Earn **1 Arcane Point** for every coding trivia question answered correctly.\n\n"
            + "\n".join(lines),
            color=discord.Color.purple(),
        )
        await interaction.response.send_message(embed=embed)

    @app_commands.command(name="leaderboard", description="View the top 10 Mages by Arcane Points.")
    async def leaderboard(self, interaction: discord.Interaction) -> None:
        top_players = await asyncio.to_thread(self.db.get_leaderboard, 10)
        if not top_players:
            await interaction.response.send_message(
                "No mages have completed any trials yet! Be the first with `/trivia`."
            )
            return

        await interaction.response.defer()

        embed = discord.Embed(
            title="🏆 Top Mages Leaderboard",
            color=discord.Color.gold(),
        )
        for idx, entry in enumerate(top_players, start=1):
            pts = entry.get("points", 0)
            rank_info = get_mage_rank(pts)
            name = await self._resolve_player_name(interaction.guild, entry)
            embed.add_field(
                name=f"{idx}. {rank_info['emoji']} {name} ({rank_info['title']})",
                value=f"Arcane Points: **{pts}** | Questions Solved: **{pts}/{entry.get('questions_answered', 0)}**",
                inline=False,
            )
        await interaction.followup.send(embed=embed)

    async def _resolve_player_name(
        self,
        guild: discord.Guild | None,
        entry: dict[str, Any],
    ) -> str:
        uid = entry["user_id"]

        # 1. Check server member cache, then fetch from server if needed
        if guild is not None:
            member = guild.get_member(uid)
            if member is None:
                try:
                    member = await guild.fetch_member(uid)
                except discord.HTTPException:
                    member = None
            if member is not None:
                return member.display_name

        # 2. Check global user cache, then fetch from Discord API
        user = self.bot.get_user(uid)
        if user is None:
            try:
                user = await self.bot.fetch_user(uid)
            except discord.HTTPException:
                user = None
        if user is not None:
            return user.display_name

        # 3. Fall back to the name saved in data/profiles/<user_id>.json
        return entry.get("display_name") or f"Mage #{uid}"


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(TriviaCog(bot))
