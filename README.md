# Mage Trivia Bot

A Discord slash-command coding trivia bot modeled on `discord-economy-bot`'s architecture (`discord.py` app commands + thread-safe JSON persistence), featuring a Boot.dev-inspired Mage progression system, per-subject JSON question banks, individual player profile JSON files, and smart non-repeating question history tracking.

## Features
- **Mage Rank Progression:** Earn 1 Arcane Point per correct answer and level up from *Apprentice* through *Archmage* (with optional Discord role auto-assignment).
- **Subject-Specific JSON Banks (`data/trivia/*.json`):** Separate JSON files for Python, Git, Linux, SQL, HTTP, Data Structures, JavaScript, and C.
- **Per-Player Profile Files (`data/profiles/<user_id>.json`):** Interactive `/topics` selector allowing each player to customize which coding topics appear in their quizzes.
- **Question History & Anti-Repeat (`data/question_history.json`):** Tracks every question asked and times answered correctly per player, prioritizing unseen questions and cycling through the least-answered ones once a pool is exhausted.

## Setup
1. Clone this repository and create a virtual environment:
   ```bash
   uv venv && source .venv/bin/activate
   uv pip install -r requirements.txt
   ```
2. Copy `.env.example` to `.env` and add your bot token:
   ```bash
   cp .env.example .env
   ```
3. Validate the trivia JSON files:
   ```bash
   python validate_trivia.py
   ```
4. Run the bot:
   ```bash
   python bot.py
   ```

## Slash Commands
- `/trivia` — Start a timed coding trivia question from your selected topics.
- `/topics` — Open an interactive dropdown menu to choose which coding subjects you want to be quizzed on.
- `/rank [member]` — View your (or another member's) Mage rank, Arcane Points, progress bar, and topic accuracy.
- `/ranks` — View the full Mage rank ladder and point thresholds.
- `/leaderboard` — View the top 10 mages in the server by Arcane Points.
