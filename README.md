# KnuckleDown heads-up display

A single read-only page for the iPad on session days. It reads that day's
sign-up sheet (built by `build_signup_sheet_v2.py`) and shows NOW / NEXT / THEN
full screen, plus a session timer.

- Open: `https://hex4icor.github.io/kd-hud/?sheet=<spreadsheet-id>`
- Try it with sample data: `https://hex4icor.github.io/kd-hud/?demo=1`
- Optional: `&mins=20` changes the session length (default 15).

## What it does and doesn't do

- Reads cells A1:C60 of the "Sign-up" tab every 10 s through Google's public
  gviz endpoint. The sheet must have link sharing on (it already does on the day).
- Only ever shows initials and slot times. It never reads the Focus column and
  never writes to the sheet: Now / Done are still set in the sheet.
- The next free slot says "Click here to join the queue". That and "Book a time
  for later" open the sheet at that slot; initials are typed in the sheet.
- Shows "Live · updated N s ago"; after 35 s without a reply it greys out and
  says when it last updated. A failed read is never shown as an empty queue.
- Timer start time is kept in this browser (localStorage), so it survives
  switching to the intake app and reloads. No health or form data passes
  through this page, and none may be added to it.

## Wellbeing form link

Add `&form=<tailnet host:port>&site=<site slug>` to the bookmark. Tap a person to
open the form from the Mac in a frame over this page. The frame is a different
origin, so the browser stops this page reading anything in it, and the form sends
only three words: ready, saved, next. "Screened" is held in this browser as slot and
initials, for that day, and is never sent to Google, GitHub or anywhere else.
Add `&embed=0` to open the form in a new tab instead and mark people screened by hand.

This repo holds no client data. The sheet id lives only in the bookmark on
Kenn's iPad.

## Sessions app (app.html and v.html)

The fixed-address replacement for the daily sheet link. The old display above still works
and stays as the fallback.

- **iPad app:** `https://hex4icor.github.io/kd-hud/app.html`. Add it to the Home Screen once.
  Sign in once with the KnuckleDown database login; it stays signed in.
  Sample data, no sign-in: `app.html?demo=1`.
- **Venue page:** `https://hex4icor.github.io/kd-hud/v.html?v=<venue>` (for example `?v=tca`).
  This is the link a venue forwards. It shows what the session is, which times are open or taken,
  and whether the chair is busy and for about how long. People pick a time, add their initials,
  and are on the list; then they can pay online or at the chair. With no venue in the link, people
  pick one first. Sample: `v.html?demo=1`.
- **Free taster page:** `book.knuckledown.app/taster` (`taster.html` here), where companies book Kenn for
  an hour at their own office. Sample: `taster.html?demo=1`.
- **book.knuckledown.app** is the same page, served from the
  [kd-book](https://github.com/Hex4ICOR/kd-book) repository. After changing `v.html`, `taster.html` or a
  file they load (`look.css`, `book.css`, `venues.js`, `fonts/`, `motion/`), run `python3 stamp.py`, then copy them there
  as its README says. The stamp gives a visitor the exact files the page was tested with, however recently they called.

### Idle promo

Open `app.html?demo=1&promo=1` to preview the poster immediately with an empty
demo chair. The poster shows the logo of
the venue you are at: four climbs on the turning Spaces logo at Spaces, four gym workouts on the JIM logo at The Social
Hub, and the KnuckleDown climber anywhere else. A day without a session uses the next session's venue, and the demo
plays all eight. Each clip lasts 80 seconds and each opening starts with the next one. The clips are `SETS` in
`promo/traverse-poster.js`, and `promoLogo` in `app.html` picks the set from the venue's name. After returning to the
board, use **Show promo** or leave it idle for a minute. Tap the poster, choose
**Back to board**, or press Escape to return. The animation has a pause button
and defaults to the still when the device requests reduced motion.

On the Sessions board, the promo is available with a confirmed empty chair.
The poster shows the venue’s configured treatment duration when available.
A known empty day shows the service without a duration. Editing the start-day form stops
the automatic promo, and unsaved values stay in place when you return.

#### Welcome screens

A venue can have a welcome title, for example "Wellness day reset". Set it in **Set-up**, in the
venue's own settings, under **Welcome title for the idle screens**. With a title, the promo turns
through three welcome screens and then the poster, 12 seconds each: the welcome (venue name,
title, today's hours and "Where to find you"), what to expect (minutes in the chair), and how it
works (three steps). Leave the title empty for the poster alone.

- The title is kept on this iPad only (in the browser's own storage). It is not sent to the
  database, so set it on the iPad that stands by the chair.
- The screens are words only: no code, no link, no initials and nothing about which times are open.
- **Pause animation** also stops the screens turning. With reduced motion the first welcome screen
  stays put.
- The climb on the poster waits while a welcome screen is up and carries on from the same pose
  when the poster comes back, so each turn shows the next 12 seconds of it.
- Preview with sample data: `app.html?demo=1&promo=1&welcome=Wellness%20day%20reset`.

How it stays live:

- Venues, session days and slots live in the KnuckleDown Supabase project (tables `sess_venues`,
  `sess_days`, `sess_slots`). "Today" is always worked out in Glasgow time on each refresh, so the
  board and the venue page never show an earlier day. The board refreshes every 5 seconds, the
  venue page every 10.
- **Weekly days:** in Set-up, "Weekly days" adds a venue's day every week (for example Thursdays
  10:00 to 14:00). The database keeps the next four weeks of those days on the list (`sess_weekly`,
  topped up nightly). "Skip this date" on one of them removes that date and it is not added back.
  Days that already have bookings are never removed or moved by a rule change.
- The venue page lets people pick any session day in the next four weeks, then a free time.
- A day is a venue, a date and a from/until time. Free slots are worked out from those and the
  venue's slot length; only taken slots are stored. Change any of it in Set-up on the iPad.
- **Show on the website:** in Set-up, each venue has this box. Ticked venues are the ones people can
  pick on book.knuckledown.app and knuckledown.app, soonest day first. A new venue starts unticked,
  and its own link works either way.
- **Free tasters** (book.knuckledown.app/taster, `taster.html`): a company types its office's postcode and
  sees the Mondays and Fridays it can have in the next four weeks. The database works the times out: out of
  Glasgow city centre at 10:00 or later, an hour at the office, back by 14:00, with 45 minutes kept clear
  around any venue session that day. The travel minutes for each postcode area are estimates and sit in
  `taster_areas`. Outside the SPT area the page says a travel supplement applies.
- In Set-up, **Free tasters** lists the visits. It has the amount of the supplement for each one outside
  the SPT area, a ready-written email to confirm, and a way to cancel a visit or close a day. The box
  stays away until the taster tables exist.
- **Email me each booking**, in the same box, makes a small script (`taster-mail.gs`) for Kenn's own Google account. Every
  15 minutes it looks for new visits, sends Kenn an email for each one, and puts the trip in Kenn's calendar. A cancelled
  visit leaves the calendar, and so does any visit after two years.
- **Busy times:** the same script says when Kenn's Google Calendar shows Busy in the hours when a taster could be. The page
  then offers no trip that touches those times, there and back included. The main calendar counts, and any other with
  "conflict" or "busy" in its name. Free entries and declined invitations do not. Set-up lists what is kept clear.
- That script carries a key. The key can only read the coming visits and send those busy times. The database keeps its
  fingerprint, not the key, and a new script ends the old one's access.
- With no session set for today the board offers "Start today's session" (venue, from, until).
- **The version** is the date and time a release went online. It stands under that first screen and at the
  foot of Set-up. An app that comes back from the background looks for a newer one and loads it, unless
  someone is in the chair, a change is not saved yet, or a screen is open on top of the board.
- Changes made on the iPad show at once and are queued if the connection drops, then sent when
  it returns. The footer says Live, Saving, or when it last updated.

What is and is not stored:

- With a booking: initials, slot time, status (waiting, in the chair, done, no-show), and two
  yes/no ticks: screened and paid. Nothing else. No names, no contact details, no health or form
  content.
- With a free taster: company, address, postcode, and one person's name, work email and, if they give it,
  phone. Never who will be treated, and nothing about health. Deleted two years after the visit, here and in the calendar.
- From Kenn's calendar: from when until when Kenn is busy, four weeks ahead, on the days and hours of the tasters only
  (`taster_busy`). Never with what or with whom. Every look replaces the whole list.
- On its own: an email address, only from someone who ticks "Email me news and offers" on the venue
  page or the taster page. See "The email offer" below.
- The tables are closed to everyone except the signed-in owner (row level security through
  `is_app_owner()`). The public pages can only call five functions on them: `sess_venues_public` (the
  ticked venues: names, days and how many times are free), `sess_public` (one venue's times taken and
  chair status, never initials), `sess_public_join` (add initials to a free time on an open day),
  `taster_public` (the free times for a postcode) and `taster_book` (book one of them). Two more, `taster_feed`
  and `taster_busy_times`, answer only the key in Kenn's script.
- The wellbeing form is still the Mac form in a frame (the venue's "Wellbeing form address"),
  with the same three words as above. "Paid" is set by Kenn's press-and-hold after seeing the
  customer's confirmation; the QR code is the venue's Stripe payment link.
- `sessions-config.js` holds the project address and the publishable key. That key is meant to be
  public; it gives no access to the tables.

### The email offer

The question step of the venue page offers news and offers by email, and so does the taster page. The box
starts unticked, and a booking never needs it or waits for it.

- Only a ticked box sends anything. After the booking is saved, the address goes to KnuckleDown's
  sign-up list (the `snn-signup` function and its `taster_signups` table, also used by
  knuckledown.app) with the words shown beside the box, and `booking-page` and the venue, or
  `taster-page` and the postcode. No initials and no slot time go with it. Nothing links it to a
  booking made with initials, apart from the two being saved seconds apart. A taster has the address
  anyway, as the way to reach the company.
- If it does not save, the page says so and the booking stands.
- That function answers only the web addresses in its `ALLOWED` list. A new address for this page
  has to be added there before the offer can work on it.
- An address goes when its owner unsubscribes, or after two years.
- Change the words only with care: they are the record of what people agreed to.

`vendor/` holds pinned copies of supabase-js 2.45.4 and qrcode-generator 1.4.4 so the app does
not depend on a CDN on the day.

In Sessions **Set-up**, adding a venue reuses the private Mac form address from your existing venues. If the Mac address is new or ambiguous, enter it once. Open **Connect this venue on the Mac** and confirm. The first saved form creates a secure folder named for the permanent venue ID. Renaming the venue keeps that folder. An existing venue with no form can be connected by entering the Mac form address in its settings.

After the wellbeing form says **Saved**, tap **Back to Sessions board** to return to treatment. The booking keeps its place and payment status. **Next client** continues the sign-in or payment flow when the form is inside Sessions, and opens a fresh form when the form is on its own.

### Screen changes

A screen grows out of what you tapped and goes back into it. The panels are places and the
initials are people: **Finish** shrinks the timer into NOW while the next person's initials move
from the bar into NEXT, and a client's chosen time travels with them through sign-in. The venue page
moves the same way: a venue opens into its own page, and the chosen time goes from the list to the
question to "You're in". A booking made there comes into the iPad's open list from the side, lit up
for a moment.

- `app.html`, `v.html` and `taster.html` change everything first, in one go, inside `change(...)`.
  `motion/screens.js` (the iPad) or `motion/booking.js` (the booking pages) then compares before and
  after and plays the move over the top, so a tap, a save or the timer never waits for one. If the
  `motion/` files are missing, the pages work the same with instant changes.
- `motion/stage.js` holds what the two share: pictures of the old screen, and moves that tidy up
  after themselves.
- `data-fly="who:<slot id>"` marks something that may travel. The same value before and after means
  the same person or time. `data-parts` marks a place whose parts come in one by one.
- All lengths and curves are at the top of `motion/screens.css`: 150 ms, 250 ms, and 420 ms for a
  whole panel. The device's Reduce Motion setting turns every move off.
- Checks: `python3 tests/screen_motion.py` and `python3 tests/first_screen.py` for the iPad, `python3 tests/booking_page.py` for the venue
  page and the email offer, `python3 tests/taster_page.py` for the taster page, and `python3 tests/taster_mail.py` for the
  script in Kenn's Google account (Python Playwright, sample data only).
