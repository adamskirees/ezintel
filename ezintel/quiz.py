"""'Spot the Scam': a quick practice game with made-up messages. Nothing is saved."""

from __future__ import annotations

# (where it came from, the message, is it a scam?, why)
QUESTIONS = [
    ("Text message", "AusPost: Your parcel is on hold due to an unpaid $2.95 fee. Pay now to avoid return: "
     "auspost-redelivery.top/pay", True,
     "The link isn't auspost.com.au, and it asks for a small fee in a rush. Classic parcel scam."),
    ("Discord DM", "yo check this out!! free nitro for 3 months, just log in with discord here: "
     "dlscord-gift.com/nitro", True,
     "Look closely: it's d-L-scord, not Discord. Free Nitro links that ask you to log in steal accounts."),
    ("Text message", "Hi Mum, I dropped my phone in the toilet, this is my new number. Can you help me pay a bill "
     "today? I'll pay you back", True,
     "The 'Hi Mum, new number' scam. Always call your family on their old number to check."),
    ("Email", "Hi Sam, your Year 5 class photos are ready. Log in to the school's usual parent portal to see "
     "them. From Ms Patel", False,
     "It uses a real name, doesn't rush you, asks for no money, and tells you to use the site you already know."),
    ("In a game chat", "Trade me your rare skin first and I'll send you 2 better ones after, I promise bro", True,
     "'You go first' trades are a trick. They take your item and block you."),
    ("Text message", "Your Linkt account has an unpaid toll of $3.40. Pay within 24 hrs or a $55 late fee applies: "
     "linkt-payments-au.com", True,
     "Toll scams copy Linkt. The real site is linkt.com.au, and they don't threaten you by text."),
    ("Email", "Your Roblox password was changed. If this wasn't you, open the Roblox app and go to Settings > "
     "Security.", False,
     "It doesn't give you a link to click. It tells you to open the real app yourself. That's what real "
     "companies do."),
    ("Pop-up on a website", "WARNING! Your computer has 5 viruses! Call Microsoft Support now on 1800 000 000 "
     "or your files will be deleted", True,
     "Websites can't scan your computer. Scary pop-ups with phone numbers are tech-support scams."),
    ("Instagram message", "Congrats!! You've been picked as our giveaway winner! Just pay $9.99 shipping to get "
     "your free iPhone", True,
     "If you have to pay to get a 'free' prize, it isn't free, and there's probably no iPhone."),
    ("Text message", "Your Coles order #48213 is ready for pick-up at Chermside from 3pm. Reply STOP to opt out.",
     False,
     "No link, no payment, no rush, and it matches an order you'd know about. Probably real (but check the "
     "app if unsure)."),
    ("Email", "Dear Customer, we noticed unusual activity. Please confirm your bank details and card PIN here "
     "to keep your account open", True,
     "No real bank ever asks for your PIN. 'Dear Customer' and a threat to close your account are big red flags."),
    ("Text message", "Mum here, I'm running late. Can you put the oven on at 5:30? Love you", False,
     "No link, no money, no secret codes. Just a normal message from someone you know."),
    ("YouTube comment", "I got 10,000 free V-Bucks from vbucks-generator.xyz, it actually works no cap", True,
     "V-Bucks generators don't exist. They steal your Epic account or make you do endless 'surveys'."),
    ("Email", "Your myGov inbox has a new message. Sign in to myGov to read it. We won't send you links to "
     "sign in.", False,
     "Real myGov emails say exactly this: go and sign in yourself, with no link to click."),
]

BADGES = [
    (1.0, "Scam Smasher Legend", "Perfect score! Nobody's tricking you."),
    (0.85, "Gold Scam Spotter", "Brilliant! You spotted almost everything."),
    (0.7, "Silver Scam Spotter", "Great job! Just a couple got past you."),
    (0.5, "Bronze Scam Spotter", "Good start! Play again to beat your score."),
    (0.0, "Scam Spotter in Training", "Scammers are sneaky. Read the 'why' bits and try again!"),
]


def badge(score: int, total: int) -> tuple[str, str]:
    frac = score / total if total else 0
    for need, name, msg in BADGES:
        if frac >= need:
            return name, msg
    return BADGES[-1][1], BADGES[-1][2]
