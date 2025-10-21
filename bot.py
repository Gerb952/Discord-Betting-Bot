import os
import ssl
import certifi

os.environ['SSL_CERT_FILE'] = certifi.where()

import discord
from discord.ext import commands
import json
import os

intents = discord.Intents.default()
intents.message_content = True  # This is required for reading messages

bot = commands.Bot(command_prefix="!", intents=intents)

# --- Data ---
if os.path.exists("balances.json"):
    with open("balances.json", "r") as f:
        balances = json.load(f)
else:
    balances = {}

active_bet = {
    "open": False,
    "options": [],
    "bets": {}  # {user_id: {"option": "A", "amount": 50}}
}

def save_balances():
    with open("balances.json", "w") as f:
        json.dump(balances, f)

# --- Bot Events ---
@bot.event
async def on_ready():
    print(f"Logged in as {bot.user}")

# --- Commands ---
@bot.command()
@commands.has_permissions(administrator=True)
async def open_bet(ctx, option1: str, option2: str):
    if active_bet["open"]:
        await ctx.send("A bet is already open!")
        return
    active_bet["open"] = True
    active_bet["options"] = [option1.lower(), option2.lower()]
    active_bet["bets"] = {}
    await ctx.send(f"New betting round opened! Options: **{option1}** or **{option2}**\nUse `!bet <option> <amount>` to participate.")

@bot.command()
async def bet(ctx, option: str, amount: int):
    user_id = str(ctx.author.id)
    if not active_bet["open"]:
        await ctx.send("No betting round is open right now.")
        return
    option = option.lower()
    if option not in active_bet["options"]:
        await ctx.send(f"Invalid option. Valid options: {', '.join(active_bet['options'])}")
        return
    if amount <= 0:
        await ctx.send("You must bet a positive number of points.")
        return
    balance = balances.get(user_id, 100)
    if amount > balance:
        await ctx.send("You don’t have enough points.")
        return
    balances[user_id] = balance - amount
    active_bet["bets"][user_id] = {"option": option, "amount": amount}
    save_balances()
    await ctx.send(f"{ctx.author.mention} bet {amount} points on **{option}**!")

@bot.command()
@commands.has_permissions(administrator=True)
async def close_bet(ctx):
    if not active_bet["open"]:
        await ctx.send("No active bet to close.")
        return
    active_bet["open"] = False
    await ctx.send("Betting round is now closed! Waiting for the winner to be declared.")

@bot.command()
@commands.has_permissions(administrator=True)
async def declare_winner(ctx, winner: str):
    winner = winner.lower()
    if active_bet["open"]:
        await ctx.send("You must close the bet first using `!close_bet`.")
        return
    if winner not in active_bet["options"]:
        await ctx.send(f"Invalid winner. Valid options: {', '.join(active_bet['options'])}")
        return
    total_pot = sum(b["amount"] for b in active_bet["bets"].values())
    total_winning_bets = sum(b["amount"] for b in active_bet["bets"].values() if b["option"] == winner)
    if total_winning_bets == 0:
        await ctx.send("No one bet on the winning side!")
        active_bet["options"] = []
        active_bet["bets"] = {}
        return
    payout_messages = []
    for user_id, bet in active_bet["bets"].items():
        if bet["option"] == winner:
            win_ratio = bet["amount"] / total_winning_bets
            winnings = int(total_pot * win_ratio)
            balances[user_id] = balances.get(user_id, 100) + winnings
            payout_messages.append(f"<@{user_id}> won {winnings} points!")
    save_balances()
    await ctx.send(f"The winner is **{winner.upper()}**! 🎉\n" + "\n".join(payout_messages))
    active_bet["options"] = []
    active_bet["bets"] = {}

@bot.command()
async def balance(ctx):
    user_id = str(ctx.author.id)
    balance = balances.get(user_id, 100)
    balances[user_id] = balance
    save_balances()
    await ctx.send(f"{ctx.author.mention}, you have {balance} points.")

# --- Run Bot ---
bot.run(DISCORD_TOKEN)
