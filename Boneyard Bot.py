from flask import Flask
from threading import Thread
import os
import json
import discord
from discord.ext import commands
import certifi

# --- Flask web server ---
app = Flask('')

@app.route('/')
def home():
    return "Bot is running!"

def run():
    app.run(host='0.0.0.0', port=8080)

Thread(target=run).start()

# --- Discord bot setup ---
os.environ['SSL_CERT_FILE'] = certifi.where()
intents = discord.Intents.default()
intents.message_content = True
bot = commands.Bot(command_prefix="!", intents=intents, case_insensitive=True)

# --- Files / Data ---
BALANCE_FILE = "balances.json"

# --- Save balances function ---
def save_balances():
    with open(BALANCE_FILE, "w") as f:
        json.dump(balances, f, indent=4)

# --- Load balances and convert old format ---
if os.path.exists(BALANCE_FILE):
    with open(BALANCE_FILE, "r") as f:
        balances = json.load(f)
else:
    balances = {}

# Convert old integer balances to dict format
for user, value in balances.items():
    if isinstance(value, int):
        balances[user] = {"bones": value, "streak": 0, "max_streak": 0}
save_balances()

# --- Knockout Mode State ---
knockout_mode = False
knockout_bets = {}  # {user_id: {"range": {}, "half": {}}}
multiplier_table = {
    24: 3,
    20: 2,
    16: 1,
    12: 1,
    8: 2,
    4: 3
}

# --- Helper Functions ---
def get_multiplier(finish_position):
    for key in sorted(multiplier_table.keys(), reverse=True):
        if finish_position >= key - 3 and finish_position <= key:
            return multiplier_table[key]
    return 0

def get_half(finish_position):
    return "upper" if finish_position <= 12 else "lower"

# --- Bot Commands ---
@bot.command()
async def balance(ctx):
    user = str(ctx.author.id)
    if user not in balances:
        balances[user] = {"bones": 206, "streak": 0, "max_streak": 0}
        save_balances()
    await ctx.send(f"{ctx.author.mention}, you have {balances[user]['bones']} bones.")

@bot.command()
async def leaderboard(ctx):
    if not balances:
        await ctx.send("No bones have been earned yet!")
        return

    leaderboard_data = sorted(balances.items(), key=lambda x: x[1]["bones"], reverse=True)
    message = "**💀 Bone Leaderboard 💀**\n\n"

    for rank, (user_id, data) in enumerate(leaderboard_data, start=1):
        try:
            member = ctx.guild.get_member(int(user_id)) or await bot.fetch_user(int(user_id))
            name = member.display_name if hasattr(member, "display_name") else member.name
        except:
            name = "Unknown User"

        bones = data.get("bones", 0)
        streak = data.get("streak", 0)
        max_streak = data.get("max_streak", 0)
        streak_text = f" 🔥 Hot Streak: {streak}" if streak > 1 else ""

        # Assign Titles
        titles = []
        if rank == 1:
            titles.append("🏆 Bone King")
        elif rank in [2, 3]:
            titles.append("👑 Bone Lord")
        if streak >= 3:
            titles.append("🔥 Risk Taker")
        if max_streak >= 5:
            titles.append("⚡ Legend of Bones")
        if not titles:
            titles.append("💀 Bone Collector")
        title_text = " | ".join(titles)

        message += f"**{name}** — {bones} 🦴{streak_text} | {title_text}\n"

    await ctx.send(message)

@bot.command()
@commands.has_permissions(administrator=True)
async def reset_bones(ctx, member: discord.Member = None):
    global balances
    if member:
        user_id = str(member.id)
        balances[user_id] = {"bones": 206, "streak": 0, "max_streak": 0}
        save_balances()
        await ctx.send(f"{member.mention}'s bones have been reset to 206.")
    else:
        for user_id in balances.keys():
            balances[user_id] = {"bones": 206, "streak": 0, "max_streak": 0}
        save_balances()
        await ctx.send("All bone balances have been reset to 206.")

# --- Knockout Commands ---
@bot.command()
@commands.has_permissions(administrator=True)
async def begin_knockout(ctx):
    global knockout_mode, knockout_bets
    if knockout_mode:
        await ctx.send("Knockout mode is already active!")
        return
    knockout_mode = True
    knockout_bets = {}
    await ctx.send(
        "**🏁 Knockout Betting Mode Started! 🏁**\n"
        "Place bets on finish positions using `!bet <position> <amount>` (4,8,12,16,20,24).\n"
        "Or bet on halves using `!halfbet <upper/lower> <amount>`.\n\n"
        "Finish Multipliers:\n"
        "1–4 → 3× | 5–8 → 2× | 9–12 → 1× | 13–16 → 1× | 17–20 → 2× | 21–24 → 3×\n"
        "Half Bets: Upper (1–12) → 1× | Lower (13–24) → 1×\n"
        "🔥 Hot Streak Bonus: +0.1× per consecutive win"
    )

@bot.command()
async def bet(ctx, position: int, amount: int):
    global knockout_mode, knockout_bets
    user = str(ctx.author.id)
    if not knockout_mode:
        await ctx.send("No knockout mode is active right now!")
        return
    if position not in [4, 8, 12, 16, 20, 24]:
        await ctx.send("Invalid position. Valid positions: 4, 8, 12, 16, 20, 24")
        return
    if amount <= 0:
        await ctx.send("Bet amount must be greater than zero!")
        return
    if user not in balances or balances[user]["bones"] < amount:
        await ctx.send("You don't have enough bones!")
        return

    balances[user]["bones"] -= amount
    knockout_bets.setdefault(user, {"range": {}, "half": {}})
    knockout_bets[user]["range"][position] = knockout_bets[user]["range"].get(position, 0) + amount
    save_balances()
    await ctx.send(f"{ctx.author.mention} placed {amount} bones on Top-{position} finish!")

@bot.command()
async def halfbet(ctx, half: str, amount: int):
    global knockout_mode, knockout_bets
    user = str(ctx.author.id)
    if not knockout_mode:
        await ctx.send("No knockout mode is active right now!")
        return
    half = half.lower()
    if half not in ["upper", "lower"]:
        await ctx.send("Invalid half. Choose `upper` (1–12) or `lower` (13–24).")
        return
    if amount <= 0:
        await ctx.send("Bet amount must be greater than zero!")
        return
    if user not in balances or balances[user]["bones"] < amount:
        await ctx.send("You don't have enough bones!")
        return

    balances[user]["bones"] -= amount
    knockout_bets.setdefault(user, {"range": {}, "half": {}})
    knockout_bets[user]["half"][half] = knockout_bets[user]["half"].get(half, 0) + amount
    save_balances()
    await ctx.send(f"{ctx.author.mention} placed {amount} bones on {half} half!")

@bot.command()
@commands.has_permissions(administrator=True)
async def declare_finish(ctx, finish_position: int):
    global knockout_mode, knockout_bets
    if not knockout_mode:
        await ctx.send("No knockout mode is active!")
        return
    if finish_position < 1 or finish_position > 24:
        await ctx.send("Finish position must be between 1 and 24!")
        return

    messages = []

    for user, bets in knockout_bets.items():
        total_win = 0
        # Range bets
        for pos, amt in bets["range"].items():
            if finish_position >= pos - 3 and finish_position <= pos:
                multiplier = multiplier_table[pos]
                streak_bonus = 0.1 * balances[user]["streak"]
                total_win += int(amt * multiplier * (1 + streak_bonus))

        # Half bets
        half = get_half(finish_position)
        if half in bets["half"]:
            streak_bonus = 0.1 * balances[user]["streak"]
            total_win += int(bets["half"][half] * (1 + streak_bonus))

        # Update balances and streaks
        if total_win > 0:
            balances[user]["bones"] += total_win
            balances[user]["streak"] += 1
            balances[user]["max_streak"] = max(balances[user]["max_streak"], balances[user]["streak"])
            messages.append(
                f"<@{user}> won {total_win} bones! 🔥 Hot Streak: {balances[user]['streak']}"
            )
        else:
            balances[user]["streak"] = 0

    save_balances()

    if messages:
        await ctx.send(f"🏁 Finish position: {finish_position}\n" + "\n".join(messages))
    else:
        await ctx.send(f"🏁 Finish position: {finish_position}\nNo one won this round.")

@bot.command()
@commands.has_permissions(administrator=True)
async def end_knockout(ctx):
    global knockout_mode, knockout_bets
    if not knockout_mode:
        await ctx.send("Knockout mode is not active.")
        return
    knockout_mode = False
    knockout_bets = {}
    await ctx.send("Knockout betting mode has ended. All bets cleared.")

import random
import asyncio

# --- Slot Machine with Flashy 7s Jackpot ---
@bot.command()
async def slot(ctx):
    user = str(ctx.author.id)
    if user not in balances:
        balances[user] = {"bones": 206, "streak": 0, "max_streak": 0}
        save_balances()

    if balances[user]["bones"] < 1:
        await ctx.send(f"{ctx.author.mention}, you need at least 1 bone to play the slot machine!")
        return

    # Deduct the cost
    balances[user]["bones"] -= 1

    # Slot symbols
    symbols = ["🍒", "🍋", "🍊", "⭐", "💎", "7️⃣"]
    spin = [random.choice(symbols) for _ in range(3)]

    # Base payout rules
    payout = 0
    jackpot = spin[0] == spin[1] == spin[2] == "7️⃣"

    # Hot streak bonus
    streak_bonus = 0.1 * balances[user]["streak"]

    # Rare extra big win (1% chance)
    rare_win = random.randint(1, 100) == 1

    # Pre-send message for "spinning"
    msg = await ctx.send(f"{ctx.author.mention} is spinning the slots... 🎰")

    # Mini animation: spin reveal
    for i in range(3):
        display = ["❔", "❔", "❔"]
        display[i] = spin[i]
        await asyncio.sleep(0.7)
        await msg.edit(content=f"{ctx.author.mention} spinning... 🎰 {' | '.join(display)}")

    # Determine outcome
    if jackpot:
        payout = 50
        message = "🎉 JACKPOT! All three 7️⃣ symbols!"
    elif spin[0] == spin[1] == spin[2]:
        payout = 10
        message = "🎉 Triple match!"
    elif spin[0] == spin[1] or spin[1] == spin[2] or spin[0] == spin[2]:
        payout = 3
        message = "😎 Nice! Two symbols match!"
    else:
        payout = 0
        message = "🙁 No match, better luck next time!"

    if rare_win:
        payout += 50
        message += " 💥 Rare Extra Big Win! +50 bones!"

    # Apply hot streak bonus
    payout = int(payout * (1 + streak_bonus))

    # Update balances and streaks
    if payout > 0:
        balances[user]["bones"] += payout
        balances[user]["streak"] += 1
        balances[user]["max_streak"] = max(balances[user]["max_streak"], balances[user]["streak"])
    else:
        balances[user]["streak"] = 0

    save_balances()

    # Final reveal
    await asyncio.sleep(0.7)
    await msg.edit(
        content=f"{ctx.author.mention} spun the slots: {' | '.join(spin)}\n"
                f"{message}\nBones won: {payout}\n🔥 Hot Streak: {balances[user]['streak']}"
    )


# --- Bot Events ---
@bot.event
async def on_ready():
    print(f'Logged in as {bot.user.name} ({bot.user.id})')
    print('------')

# --- Run Bot ---
bot.run(os.environ['DISCORD_TOKEN'])
