"""Plain-language "What do I do now?" guides, one per Company mode tab.

Written so a kid could follow them.
"""

TITLE = "What do I do now? (the simple version)"

BACKDOOR = """
**First, don't panic. 🙂**

Think of a website like a big school. The main website is the front door. A **subdomain** is
another door into the same school, like `admin.yourschool.com` or `test.yourschool.com`.

When a website gets its padlock (the little lock in your browser), the door's name is written in a
giant public notebook that anyone can read. EZIntel reads that notebook.

EZIntel then **walks past each door once**, like any visitor, to see if it's still there.
Doors that are gone or only show an error page are hidden, because they can't hurt anyone.

**What's the slider for?** A big company can have hundreds of doors, and walking past each one
takes time. The slider picks how many doors to visit for each company (20 to 100). It always
starts with the scariest-sounding names, like *admin* or *login*.
- **Slide left:** a quicker scan that visits fewer doors.
- **Slide right:** a slower scan that visits more doors and might find more.
- **Not sure?** Just leave it on 60.

**What the dots mean now:**
- :red[●] **Live login page / Live admin-style page:** the door is there and anyone on the internet can
  walk up to it. Scammers like these doors, because they can try lots of passwords, or copy the page
  to make a fake one.
- :red[●] **Could be taken over:** this is the sneaky one. The door's name still points to a service the
  company stopped using. A scammer could sign up to that service and put **their own** page on the
  company's address, and it would look totally real.
- :yellow[●] **Live test site** or **Locked:** still running. A test site is often forgotten. Locked means it
  asks for a login before showing anything, which is better, but it's still worth checking.
- :blue[●] **Live:** a normal page that's still running.

---

**If it's YOUR website (you own it or look after it):**

1. **Make a list.** Download the report and go through the :red[●] red doors one by one.
   **"Could be taken over" goes first:** ask whoever runs your website to delete that address from your
   DNS settings today, because it's pointing at nothing you own.
2. **Ask "do we still use this?"** Old test or backup sites are like a door nobody uses any more.
   If nobody needs it, ask whoever runs your website to close it for good.
3. **Lock the important doors properly.** Admin, login and VPN pages need a strong password
   **plus** a second check, like a code sent to your phone (this is called MFA).
4. **Hide staff-only doors.** If only your team uses a page, it shouldn't be open to the whole
   internet. Your IT person can put it behind a VPN or only let in your office's internet address.
5. **Run the scan again** after fixing things, and once a month after that.

**If it's SOMEONE ELSE'S website (like the example watchlist):**

1. **Look, don't touch.** Don't try to log in, guess passwords or poke at those pages. Reading the
   public notebook is fine. Trying the door handle is not, and can be against the law.
2. **If something looks really wrong, tell them nicely.** Look for a "security" or "contact" page on
   their website, or email their security team. If you can't find anyone, you can report it to the
   Australian Cyber Security Centre at [cyber.gov.au](https://www.cyber.gov.au/report-and-recover/report).

**Not sure? Ask a grown-up or an IT person** to look at the report with you. That's what
the Download button is for.
"""

SUPPLIER = """
**What is this grade?**

It's like a school report card for a website's safety. EZIntel looks at the outside of the
website, the way anyone walking past could, and gives it a grade from **A** (great) to **F**
(needs a lot of work). It never tries to break in.

**What the checks mean, in kid words:**

- **Padlock certificate:** the little lock in your browser. It keeps what you type secret, like
  passing a note in a sealed envelope instead of on a postcard. If it's missing or expired, that gets a :red[●] red dot.
- **Redirect to HTTPS:** if someone types the address without the lock, does the website send
  them to the locked version? It should.
- **Safety headers:** extra rules the website gives your browser, like "don't let other sites
  dress up as me". Missing ones are like forgetting to wear a seatbelt. Usually fine, but not safe.
- **Version showing:** the website tells everyone exactly which software it runs. That's like
  telling a burglar which brand of lock you have. Better to keep it quiet.
- **SPF and DMARC (email):** these stop scammers sending fake emails that pretend to come from
  this company. Without them, anyone can write "From: the boss" on a fake letter.

---

**If it's YOUR website:**

1. **Start with the :red[●] red items.** Those matter most. Then :yellow[●] yellow, then :blue[●] blue.
2. **Give the list to whoever runs your website** (your web developer or hosting company).
   Each finding has a "Recommended fix" they will understand. Download the report and send it.
3. **Most fixes are quick.** Padlocks can be free (Let's Encrypt), and headers and email
   records are usually a few lines of settings.
4. **Check again** after they've fixed it, to see your grade go up. 📈

**If it's a SUPPLIER or PARTNER (another company you work with):**

1. **A low grade doesn't mean they've been hacked.** It means they could be safer.
2. **Ask them politely.** Send them the report and ask if they're working on it. Good companies
   are happy to hear about this.
3. **Be extra careful with their emails** if SPF or DMARC is missing, because scammers could pretend
   to be them. If they ever email asking you to change bank details, **phone them** on a number
   you already know to check it's real.
"""

LOST_KEY = """
**What does "found in a breach" mean?**

Imagine a shop kept a list of customers' names and secret codes, and a thief stole the list and
shared it online. That's a **data breach**. This check looks at lists that have already been
shared publicly, to see if this email address is on one.

It does **not** mean someone is using the account right now. It means the password that went
with this email on **that** website could be known to bad people.

---

**If the email was found:**

1. **Change the password** for that email account, and for any website where the same password
   was used. 🔑
2. **Never reuse passwords.** If one website leaks it, thieves try it everywhere else. A password
   manager can remember a different one for every site, so you don't have to.
3. **Turn on MFA** (a second check, like a code on your phone). Then a stolen password on its own
   isn't enough to get in. It's like needing a key **and** a secret knock.
4. **Watch out for tricky emails.** Breached emails often get more scam messages. If an email says
   "your account is locked, click here", go to the website yourself instead of clicking the link.
5. **If it's a work email,** tell your IT team so they can check the account is safe.

**If nothing was found:** 🎉 Great! Keep using strong, different passwords and MFA anyway, because
new breaches happen all the time. Check again every few months.

**Only check emails you own or look after.** Checking other people's emails isn't nice, even if
the information is public.
"""

SCAM_SMASHER = """
**What's a lookalike domain?**

Scammers make website addresses that look *almost* like a real one, hoping you won't notice.
Like `ausp0st` with a zero instead of an "o", or `auspost-help.com`. It's like someone wearing a
costume of your favourite teacher to trick the class. 🎭

EZIntel makes a list of these sneaky spellings, checks which ones exist, and peeks at each one
(without running anything on it) to see what's there.

**What's the slider for?** There are loads of ways to misspell a website name. The slider picks how
many sneaky spellings to check for each company (20 to 150). It always starts with the sneakiest
ones, like swapping an "o" for a zero.
- **Slide left:** a quicker check of fewer spellings.
- **Slide right:** a slower check that tries more spellings and might catch more fakes.
- **Not sure?** Just leave it on 60.

**What the verdicts mean:**

- :green[●] **Owned by the brand:** the real company bought it to protect themselves. All good.
- :blue[●] **Parked / for sale:** someone owns the name but there's no real website. Keep an eye on it.
- :blue[●] **No website** or **empty page:** nothing there yet. Could be switched on later.
- :yellow[●] **Mentions the brand** or **has a login form:** might be fine, might be a trick. A grown-up
  should look at it.
- :red[●] **Likely phishing:** it pretends to be the brand and asks for a password. That's the costume
  trick in action!

---

**If it's YOUR brand:**

1. **Don't type anything into the fake site.** Not your name, not a password, nothing. Just look.
2. **Report :red[●] red sites.** Copy the takedown request EZIntel wrote and send it to the company that
   sold the web address (the "registrar") or the hosting company. You can also report it to
   [Scamwatch](https://www.scamwatch.gov.au/report-a-scam) and the
   [ACSC](https://www.cyber.gov.au/report-and-recover/report).
3. **Warn your customers.** Tell them the real address, and that you'll never ask for passwords by
   email or text.
4. **Think about buying the closest lookalikes yourself,** so scammers can't. That's what a lot of
   the :green[●] green ones are.
5. **Check again every week or two.** New fakes pop up all the time.

**If it's SOMEONE ELSE'S brand:** don't visit or poke at the fake site. Tell the real company
through their website's contact or security page, or report it to
[Scamwatch](https://www.scamwatch.gov.au/report-a-scam).
"""

OUTAGE = """
**What does this check do?**

It knocks on each company's website and times how long it takes to answer, like ringing a doorbell
and counting until someone opens the door. 🚪

- :green[●] **Online:** the website answered quickly.
- :yellow[●] **Slow:** it answered, but took more than 3 seconds. People might give up waiting.
- :red[●] **Down:** it didn't answer, or answered with a "server broken" error.

---

**If a company looks down or slow:**

1. **Check again in a minute.** Websites sometimes have a quick hiccup.
2. **Look at the picture.** If it says "down for maintenance", they probably know about it already.
3. **Check it's not just you.** If every website on the list looks down, it might be your internet
   (or ours!), not them.
4. **If it's YOUR company,** tell whoever looks after the website (your IT team or web host), and say
   what time you noticed. If customers can't reach you, post an update on your social media.
5. **If it's a supplier or partner,** check their social media or status page before calling them,
   and expect deliveries or online orders to be a bit delayed.

**Being down doesn't always mean hacked.** Most outages are just broken servers, busy times or updates.
"""

SPIKE = """
**What's a lag spike?**

Imagine asking a friend a question. Normally they answer straight away. A **lag spike** is when they
suddenly take ages to answer, then go back to normal. Websites do the same thing.

**A :yellow[●] spike does NOT mean the site is broken or hacked.** It just means it was slow for a moment.

---

**If you see ONE spike:**

1. **Don't panic.** 🙂 One spike of a couple of seconds is a normal blip. Busy times (like a big sale or a
   new game update) and even your own Wi-Fi can cause it.
2. **Watch again in a few minutes.** Press **Watch for lag spikes** again. If the line is back to normal,
   it was just a blip and you're done.

**If spikes KEEP happening, or the site goes :red[●] red:**

1. **Look at the line graph.** Is the line slowly climbing higher and higher? That can mean the site is
   struggling and might crash soon.
2. **Check the calendar below** to see if this happens on the same days or times. That's a pattern.
3. **Check it's not just you.** If every site spikes at the same time, it's probably your internet.

**If it's YOUR store or website:** tell whoever runs your website (your IT person or web host). Tell them
the time it happened and how slow it got. The screenshot of the graph helps!

**If it's someone else's store or a game:** there's nothing you need to fix. Big companies have their own
teams watching their sites. Check their social media or status page if you need to know what's going on.
"""

CALENDAR = """
**How do I read the calendar?**

Each little square is one day. Think of it like a sticker chart for how each website behaved:

- :green[●] **Green:** up and working all day. 🎉
- :yellow[●] **Yellow:** slow at least once that day.
- :red[●] **Red:** crashed (went down) at least once that day.
- **Grey:** nobody checked that day, so we don't know.

Hover over a square to see exactly what happened.

---

**Looking for patterns (be a detective 🕵️):**

1. **Same weekday?** If a store goes red every Friday, maybe it can't handle busy weekend shoppers.
   The "which day of the week" chart shows this.
2. **Same time of year?** Lots of red around sales, holidays or a big game update is common.
3. **Getting worse?** More yellow and red squares each week means the site may be heading for a big crash.

**What to do with a pattern:**

- **If it's YOUR store:** show the calendar to whoever runs your website, and say which days are
  the problem. They might need a bigger server for busy days.
- **If it's a supplier or a store you use:** plan around it. For example, don't leave important orders until
  the day it usually crashes.
- **If it's a game:** now you know when it usually goes down, like update days, so you can plan your
  gaming around it. 🎮

**More checks = a better calendar.** The 24/7 scans fill it in every 3 hours, and every check you run adds to it.
"""
