# BuzzzHub on your phone

BuzzzHub listens only on your computer. To reach it from a phone, use [Tailscale](https://tailscale.com): a private network between your own devices. Nothing is opened to the internet.

## Setup

1. Install Tailscale on the computer and on the phone, and sign in with the same account on both.
2. On the computer, run once (Studio → Automations → Phone shows the command with the right port):

   ```
   tailscale serve --bg http://127.0.0.1:4778
   ```

   The first time, Tailscale may give you a link where you allow HTTPS for your network.
3. In BuzzzHub: Studio → Automations → Phone → **Find the address** → **Turn access on** → **New code**.
4. On the phone, open the address (`https://….ts.net`) and type the code. Then use "Add to Home Screen" in the browser to get an icon.

The computer must be on and awake, with BuzzzHub open.

## What a phone can do

See agents, usage, accounts, limits and tasks; read an agent's whole chat and write to it, up to 50,000 characters a message, with pictures and files (📎, up to 20 MB each, kept in `cache/attachments` on the computer for 30 days); put it to sleep, compact it, change its model, name or project; move it to another account or program (it goes on in the background); make a new project (name, emoji, color, description; the rest of its settings, and deleting it, stay on the computer); start a new agent in the background; search in all conversations; restart BuzzzHub; ask another program or model to review what an agent changed (🔍 in the chat), read the review and send it to the agent; edit tasks; add, edit, delete and run scheduled tasks.

**A written "yes" is not an approval.** A message to a running agent arrives through another Claude session, and Claude never treats such a message as your consent, for example to publish something. BuzzzHub tells the agent to ask you with a real question; the question appears in the Inbox and your answer there counts as yours.

**Notifications.** ⋯ Options → Notifications on this phone. You get one when an agent needs you and, if you want, when one finishes, even with BuzzzHub closed. On an iPhone, first add BuzzzHub to the Home Screen (Share → Add to Home Screen) and open it from there. The message that goes through your browser's notification service (Google, Apple, Mozilla or Microsoft) is empty: the phone asks your computer, over Tailscale, what happened. If the computer cannot be reached at that moment, the notification says only that there is something new.

**Dictation.** 🎤 in the chat turns speech into text in the box. It listens until you tap 🎤 again or send, also over pauses, and stops by itself after a minute of silence. RO / EN next to it is the language you speak, whatever the language of the page. The phone's browser does this, usually on Google's or Apple's servers.

**Listen.** 🔊 in a chat, or on the Overview, plays the progress as a voice message, with big buttons, ±15 seconds and a faster speed. Start it before you drive.

When an agent asks for permission or asks you a question, answer it in the Inbox (✋): allow once, allow always, or say no with a message. The tab title shows how many agents wait. For agents you open yourself in a terminal, first click once on the computer: Studio → Automations → Phone → **Approvals from terminals**.

Everything else is refused by the server: opening windows on the computer, deleting agents, changing projects, accounts and sign-in, alerts, connections, and the phone settings themselves.

An agent you start or write to can do on your computer whatever its permissions allow, so treat a paired phone like the computer itself.

## Safety

- Access is off until you turn it on, and only the one address you set is accepted.
- The code has 8 digits, works once, expires after 10 minutes or 5 wrong tries, and is shown only on the computer.
- A phone stays connected for 90 days. BuzzzHub keeps only a hash of its key, in `cache/phone.json`.
- Lost phone: disconnect it in the same place, and remove it from your Tailscale account.
- Do not use Tailscale **Funnel** for BuzzzHub: it makes the address public. BuzzzHub refuses requests that come through it.

To stop: **Turn access off**, and `tailscale serve reset` (this clears every address Tailscale serves from this computer).
