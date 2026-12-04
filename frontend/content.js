/* OFTLY product content: Help & Support, Privacy Policy, Terms, Community and Get the App.
   THIS IS THE FILE TO EDIT to change any of that text. It is plain data; pages.js renders it.

   Rules for editing
   - Plain text only (it is escaped when shown). In a string, [label](#/route) makes an in-app link and
     [label](https://example.com) an external link. {{contact}} is replaced with this installation's support contact.
   - A paragraph is a string. { list: [...] } is a bullet list. { note: "..." } is a highlighted note.
   - Every statement must match what the code actually does (docs/LEGAL_REVIEW.md lists where each claim comes from).
   - Do not add a support address, store link or feature that does not exist. Contact details come from the server setting
     OFTLY_SUPPORT_CONTACT; store links go in `app.stores` below only once the listing is live. */
const OFTLY_CONTENT = {
  version: "2.2.0",
  updated: "5 December 2026",
  legalStatus: "This page describes how this version of OFTLY works.",

  /* ------------------------------------------------------------------ HELP & SUPPORT */
  help: {
    title: "Help & support",
    lead: "Answers about using OFTLY, how its suggestions work, and what to do when something goes wrong.",
    sections: [
      { id: "start", title: "Getting started", items: [
        { q: "What is OFTLY?", a: ["OFTLY is a private digital wardrobe and outfit planner. You add the clothes you own, and it suggests outfits made only from those clothes, with a plain-language explanation of why each one works. The aim is to wear more of what you already own."] },
        { q: "How do I get started?", a: [{ list: ["Create an account (your first name, email and a password of at least 12 characters).", "Follow the short walkthrough, including the optional accessibility step.", "Add your clothes with [Add item](#/add): photograph or upload a garment, or enter it by hand.", "Open [Today](#/) and press Style me."] }] },
        { q: "What do I need before Style Me can suggest an outfit?", a: ["A complete outfit needs available shoes plus either a top and a bottom, or a dress. Bags and accessories are added when you have them but are optional.", "If something is missing, Style Me tells you exactly what, and what is in the laundry, instead of showing an empty screen."] },
      ] },
      { id: "garments", title: "Adding and categorising garments", items: [
        { q: "How do I add a garment?", a: ["Choose [Add item](#/add). You can upload a photo (JPEG, PNG or WebP up to 8 MB), take one with your phone camera, import details from a product link, or type everything in. Only a name and a category are required."] },
        { q: "How do categories work?", a: ["Each category belongs to one slot: top, bottom, dress, shoes, bag or accessory. The slot is what Style Me uses to build outfits. For example, Shirts, T-shirts and Tops & Blouses are tops; Pants & Trousers, Jeans & Shorts and Skirts are bottoms; Watches, Glasses, Jewelry, Belts and Other Accessories are accessories.", "If a garment is filed under a bag or accessory category it will never count as a top, bottom or pair of shoes, so check the category first when outfits are missing."] },
        { q: "Which details matter most?", a: ["Colour, formality (1 very casual to 5 formal), occasions and seasons are what the styling logic reads. A colour, occasion or season you leave blank is treated as unknown, never guessed, and the explanation says so."] },
        { q: "The detected colour is wrong.", a: ["Colour detection from a photo is only a suggestion based on the most common colour. Change it on the item before you save."] },
        { q: "How do I mark something as being in the wash?", a: ["Open the item and set its status to Laundry (or Retired if you no longer wear it). Pieces that are not Available are never suggested. Set the status back to Available when they are clean."] },
      ] },
      { id: "styleme", title: "Using Style Me", items: [
        { q: "How do I get an outfit?", a: ["On [Today](#/), choose an occasion if you like, optionally a destination and day, then press Style me. You get one main look and several alternatives."] },
        { q: "What do the buttons do?", a: [{ list: ["Save keeps the outfit in [Saved outfits](#/outfits) and tells OFTLY you liked it.", "Not for me removes it and tells OFTLY you did not like it, so that exact combination is not offered again for 14 days.", "Wear today saves the outfit if needed and records it as worn today, which feeds your history and the variety score.", "Swap on any piece lets you replace just that garment with another available one of the same type; the rest of the outfit stays.", "Another outfit generates fresh options. Make it my look promotes an alternative to the main spot.", "Copy summary copies the outfit's name, pieces and score as text, with no photos."] }] },
        { q: "Style Me says it has nothing to suggest.", a: ["The message tells you why:", { list: ["Missing pieces: it lists what is missing (for example shoes) and what to add.", "Everything is resting: every piece is in the laundry or retired. Mark some as Available.", "You've seen every outfit: with a small wardrobe you can run out of new combinations, or you have rejected them all. Add more pieces or change the occasion."] }] },
      ] },
      { id: "recommendations", title: "Understanding recommendations", items: [
        { q: "How is the match score calculated?", a: ["The score is out of 100 and is built from visible factors. Each applies only when OFTLY has the information:", { list: ["Colour harmony (40): neutrals pair easily; accent colours are judged by how they sit on the colour wheel; two patterns or more than two accents are penalised.", "Formality match (20): how evenly formal the pieces are, and how close they are to the occasion.", "Occasion fit (15): whether pieces are tagged for the occasion you chose.", "Weather fit (10): only when real forecast data is available; compares the destination's temperature band with each piece's season tags.", "Your taste (10): your favourite colours and preferred styles.", "Variety (5): pieces you have not worn lately score higher."] }, "Small adjustments are shown separately: a bonus for favourites, a deduction for repeating an outfit worn in the last 14 days, a deduction for colours you said you avoid, and a gentle amount learned from your Save, Not for me and Wear choices. Open “Why this works for you” on an outfit to see them."] },
        { q: "What does OFTLY not know?", a: ["OFTLY has no data on fit, silhouette, fabric, warmth, breathability or whether shoes are waterproof, so it never comments on them. Every outfit explanation says so. Use your own judgement for those."] },
        { q: "Does OFTLY use AI?", a: ["Suggestions come from fixed, explainable rules, not from a chat or cloud AI service. People who operate OFTLY can optionally connect VEYA Intelligence, a separate rule-based recommendation engine that runs inside the same server, or a local service on the same machine (any other address is refused). When connected it can only nudge a score by a small bounded amount, and the look then shows a “Second opinion” line saying so. It is off unless the operator turns it on."] },
        { q: "How does it learn from me?", a: ["Save, Not for me and Wear today are remembered. Their influence fades over about a month, and one rejection never turns into a permanent dislike."] },
      ] },
      { id: "preferences", title: "Managing preferences", items: [
        { q: "Where are my preferences?", a: ["Open [Settings](#/settings). You can set your name, city, colours you avoid, favourite colours, preferred styles and a default occasion, then press Save preferences."] },
        { q: "Which preferences change the suggestions?", a: ["Favourite colours, preferred styles, colours you avoid and the default occasion affect the suggestions, and your Save, Not for me and Wear choices teach OFTLY over time.", "Gender (Male, Female or Others, optional) only sets which categories are shown at the start, and you can show or hide any category later. Preferred fit and preferred occasions are stored with your preferences but do not change the ranking in this version."] },
        { q: "Can I change how the app looks?", a: ["Yes. Press Alt+A, or use Accessibility in Settings, for themes, text size, contrast, spacing, reduced motion, larger tap targets and presets. These settings are saved on your device only."] },
      ] },
      { id: "weather", title: "Weather and destination planning", items: [
        { q: "How do I style for the weather?", a: ["Turn on weather in [Settings](#/settings) (or on the Today page), set a home city or type a destination, and choose a day from today to six days ahead. OFTLY then reads the temperature, rain chance, humidity and wind and matches the temperature band (cold, cool, mild, hot) to each piece's season tags."] },
        { q: "What is sent to the weather service?", a: ["Only the place name you typed, and then the coordinates of that place, are sent to Open-Meteo by the OFTLY server. Your device's location is never used. Weather is off until you turn it on."] },
        { q: "Weather says it is unavailable.", a: ["The weather service may be unreachable, or the place name may not be found. Style Me carries on without weather and says so; it never guesses a temperature. Try a nearby larger city name."] },
      ] },
      { id: "account", title: "Account and privacy", items: [
        { q: "How do I change my password or sign out everywhere?", a: ["Open [Settings](#/settings) and use Account: Change password (this also signs out your other devices) or Sign out of all devices."] },
        { q: "I forgot my password.", a: ["Use “Forgot your password?” on the [sign-in page](#/login). If email is set up on this installation you will receive a single-use link that expires after 30 minutes. If it is not, the person running OFTLY can create a reset link for you."] },
        { q: "How do I get a copy of my data?", a: ["In [Settings](#/settings), Your data: Export data (JSON) or Backup (database and photos)."] },
        { q: "How do I delete my data?", a: ["Delete all my data removes your garments, outfits, photos, history and preferences but keeps your account. Delete account… removes everything including the account, after you enter your password. Neither can be undone. Read the [Privacy policy](#/privacy) for details."] },
      ] },
      { id: "troubleshooting", title: "Troubleshooting", items: [
        { q: "“Can’t reach OFTLY” or the offline banner appears.", a: ["Your device cannot reach the OFTLY server. Check your connection and that the server is running, then try again. Nothing you have saved is lost."] },
        { q: "A photo will not upload.", a: ["Use a JPEG, PNG or WebP under 8 MB. If you have reached the photo limit for the account, delete photos you no longer need."] },
        { q: "Product import failed.", a: ["Fetch details reads what the product page itself publishes: its product data, page information and title. Many shops block automatic access, and OFTLY does not try to get around sign-in pages or bot protection. Pages that only build their content with JavaScript cannot be read. OFTLY never invents details: whatever it cannot find stays empty, weak guesses are shown as suggestions only, and anything you typed first is kept. The result lists what was filled in, kept, suggested and not found. If it fails, enter the details by hand and upload a photo."] },
        { q: "The Take photo button does nothing on my computer.", a: ["Take photo works on phones and tablets with a camera. On a computer use Upload photo."] },
        { q: "I was signed out unexpectedly.", a: ["Sessions end after 7 days without use, or 30 days after sign-in. Changing your password, or choosing Sign out of all devices, ends every session."] },
        { q: "I am told there were too many attempts.", a: ["OFTLY limits repeated sign-in, password and reset attempts to protect accounts. After several failed sign-ins an account is locked for 15 minutes. Wait and try again."] },
        { q: "A page says “That didn’t load”.", a: ["Press Try again or reload. If it keeps happening, tell the person running OFTLY what you were doing and the message shown."] },
      ] },
    ],
    contact: {
      title: "Contact support",
      withContact: "For help that is not answered above, contact the person running this installation of OFTLY:",
      withoutContact: "No support contact has been set up for this installation of OFTLY, so there is nowhere in the app to send a message. Please ask the person who gave you access, or use the answers above.",
      operatorNote: "Running OFTLY yourself? Set OFTLY_SUPPORT_CONTACT (an email address or an https:// link) in your .env file and restart; it will appear here and in the Privacy policy.",
    },
  },

  /* ------------------------------------------------------------------ PRIVACY POLICY */
  privacy: {
    title: "Privacy policy",
    lead: "What OFTLY stores about you, why, who else is involved, how long it is kept, and how you can see or delete it.",
    sections: [
      { id: "who", title: "Who this covers", body: [
        "OFTLY is software that is run by an operator: the person or organisation that hosts this installation. That operator decides where the data is stored and is responsible for it. This policy describes what the OFTLY software itself does.",
        { note: "Questions about this installation, or requests about your data, go to the operator: {{contact}}" },
      ] },
      { id: "collect", title: "What OFTLY stores", body: [
        "Only what you enter or what the app needs to run it. There are no analytics, advertising, tracking pixels or third-party scripts, and the fonts are served by OFTLY itself.",
        { list: [
          "Account: your email address, your first name (required, used for the greeting), a random account ID, when you registered and last signed in, and a count of recent failed sign-ins. Your password is never stored; only a one-way Argon2id hash of it is.",
          "Sign in with Apple (iOS app, only if the operator has turned it on): Apple gives OFTLY a random identifier for you, and the first time also the email address you chose to share (this can be an Apple private-relay address) and your first name. OFTLY stores that identifier with your account so you can sign in again. It receives nothing else from Apple.",
          "Sessions: for each signed-in browser, a hash of its session token, the times it was created and last used, when it expires, and the browser's user-agent text.",
          "Wardrobe: for each garment, the name, category, colours, pattern, brand, product link, price, description, style, occasions, seasons, formality, favourite flag, status (available, laundry or retired) and notes that you enter.",
          "Photos: the garment photos you upload or take (see below). If you use Extract from an outfit photo, the original photo is kept privately in your account (never shown as a product image, never shared) and removed when the last item taken from it is deleted or when you delete all your data.",
          "Preferences: your preferred name, optional gender and fit, which categories you have hidden, city, weather on/off, favourite and avoided colours, preferred styles and occasions, and your default occasion.",
          "Styling and usage history: outfits you save, outfits you plan or wear with dates, and your Save, Not for me and Wear choices (stored as the combination of garment IDs, the choice and a timestamp), which OFTLY uses to learn your taste.",
          "Weather and location: only place names you type (your city and destinations). OFTLY does not read your device's location; the app's security settings block it.",
          "Security log: for events such as registering, signing in, a failed sign-in, signing out, changing a password, requesting or completing a reset, and deleting an account, OFTLY records the time, the event, your account ID and your IP address.",
          "On your device: two cookies (oftly_session, which is HttpOnly, and oftly_csrf) used to keep you signed in and protect against forged requests; your accessibility settings and a short list of recent destinations in the browser's local storage; and a browser cache of OFTLY's own screens, fonts and icons so the app can open offline. That cache holds no wardrobe, photo or account data.",
        ] },
      ] },
      { id: "use", title: "How it is used", body: [
        "To run the app for you: show your wardrobe, build and explain outfits, remember what you saved and wore, plan the week, keep your account secure and limit abuse. Your data is not sold, not used for advertising and not used to train any model. Suggestions are made by fixed rules; nothing about you is decided automatically in a way that affects your legal rights.",
      ] },
      { id: "photos", title: "Photographs", body: [
        "Every uploaded photo is checked, re-encoded as a JPEG, resized to at most 1600 pixels on its longest side, and saved with its camera and location metadata removed. A suggested colour is calculated on the server from the image. Photos are stored in your account's own folder and are only served to your signed-in account.",
        "Photos you upload are not sent to any third party. A product photo found by Fetch details is downloaded by the OFTLY server from the shop's own image address, checked and stored like an upload. If the person running OFTLY has enabled the optional intelligence integration (off by default; VEYA Intelligence runs inside the same server, other services must be on the same machine), a photo may be analysed by it to suggest a garment colour. Suggestions are never saved unless you accept them.",
      ] },
      { id: "third", title: "Third parties and integrations", body: [
        "OFTLY contains no third-party analytics or advertising. These are the only places data can go, and each happens only as described:",
        { list: [
          "Open-Meteo (weather): only if you turn weather on. The OFTLY server sends the place name you typed, and then the coordinates Open-Meteo returned for that place, to Open-Meteo's geocoding and forecast services. Open-Meteo sees the server's IP address, not your device's. Their own policy applies to what they do next.",
          "Shop websites (product import): only if you use Fetch details. The OFTLY server requests the link you pasted and, if found, the product image on that page; that shop sees the server's IP address and the requests. Only public web addresses are contacted.",
          "Apple (Sign in with Apple): only if you choose it in the iOS app and the operator has turned it on. Your phone talks to Apple to sign you in. The OFTLY server contacts Apple only to download Apple's public signing keys, which does not include any information about you. Apple's own privacy policy applies to what Apple does.",
          "Email: only if the operator has set up email, to send password-reset messages. Your email address and that message pass through the operator's mail provider.",
          "Hosting and network providers: the operator chooses how OFTLY is hosted and reached (for example a hosting company or a secure tunnel). Traffic and stored data pass through whatever they choose. This policy cannot describe their practices; ask the operator.",
          "Intelligence integration: optional and off by default. VEYA Intelligence runs inside the OFTLY server and receives only garment ids, categories, colours, patterns, styles, formality ratings, your favourite and avoided colours, the occasion and the weather values for that look; never names, notes, brands, prices or photos. Separately, for a colour suggestion it analyses a photo inside the server. A local service must be on the same machine (see Photographs).",
        ] },
      ] },
      { id: "retention", title: "How long data is kept", body: [
        { list: [
          "Wardrobe, photos, outfits, history and preferences: until you delete them or your account.",
          "Sessions: end after 7 days without use or 30 days after sign-in, or when you sign out, change your password or choose Sign out of all devices.",
          "Password-reset links: valid for 30 minutes, usable once, stored only as a hash.",
          "Security log: there is currently no automatic expiry. Entries stay until the operator removes them. Entries recorded before you delete your account stay in the log, identified only by a random account ID and an IP address, and the deletion itself is logged without your ID. The operator should set a retention period.",
          "Backups and exports: a backup or export you download, or a backup the operator makes, is a separate copy that OFTLY cannot delete for you.",
        ] },
      ] },
      { id: "delete", title: "Deleting your data", body: [
        "In [Settings](#/settings): “Delete all my data” removes your garments, outfits, photos, history and preferences and keeps your account. “Delete account…” asks for your password (or, if you signed up with Apple and have no password, for your confirmation through Apple) and then immediately removes your account record, sessions, reset links and your account's whole data folder, including every photo. The person running OFTLY can also delete an account for you.",
      ] },
      { id: "security", title: "Security measures", body: [
        "What the software does:",
        { list: [
          "Passwords are hashed with Argon2id; sign-in, registration, password and reset attempts are rate-limited, with a temporary lock after repeated failures.",
          "Sessions use an HttpOnly cookie with SameSite=Lax; the server stores only a hash of the token. State-changing requests need a matching CSRF token.",
          "Each account has its own database and photo folder, and the server only opens the folder of the signed-in account.",
          "Uploads are validated and re-encoded; request sizes are limited; responses carry a strict content-security policy and other protective headers.",
        ] },
        "What it does not do: OFTLY does not encrypt the database or photos on disk (use disk encryption on the host) and does not provide HTTPS by itself (the operator must serve it over HTTPS). It has not had an independent security assessment. No system is perfectly secure.",
      ] },
      { id: "rights", title: "Your rights and choices", body: [
        "You can view and correct your information in the app, take a copy with Export data (JSON) or Backup, delete your data or account in Settings, and turn weather off at any time. Depending on where you live you may have further rights, such as to restrict or object to processing, or to complain to a data-protection authority. For anything you cannot do in the app, contact the operator: {{contact}}",
      ] },
      { id: "children", title: "Children", body: ["OFTLY is not directed at children. You must be old enough to agree to these terms where you live."] },
      { id: "changes", title: "Changes to this policy", body: ["When OFTLY's behaviour changes, this text changes with it, and the date at the top is updated."] },
    ],
  },

  /* ------------------------------------------------------------------ TERMS */
  terms: {
    title: "Terms of use",
    lead: "The rules for using this installation of OFTLY.",
    sections: [
      { id: "agreement", title: "Agreement", body: ["By creating an account or using OFTLY you agree to these terms and to the [Privacy policy](#/privacy). If you do not agree, do not use it. OFTLY is run by an operator (the person or organisation hosting this installation); in these terms “we” means that operator. {{contact}}"] },
      { id: "accounts", title: "Accounts", body: [{ list: ["Give an email address you control. You need an invite code if this installation requires one.", "Choose a password of at least 12 characters and keep it private. You are responsible for what happens under your account.", "One account is for one person. Tell us if you think someone else has access to yours."] }] },
      { id: "use", title: "Acceptable use", body: ["You agree not to:", { list: ["break the law or infringe anyone's rights with OFTLY;", "try to access another person's account or data, or probe, scan or test the service for weaknesses without permission;", "overload the service, or use automated tools to create accounts or bulk-collect data;", "upload malicious files, or images you do not have the right to use, or photos of other people without their permission;", "work around limits such as rate limits, upload limits or invite codes."] }] },
      { id: "content", title: "Your content", body: ["Your garment details, photos and notes stay yours. You give the operator only the permission needed to store, process and show them to you in order to run OFTLY. You are responsible for what you upload. Export a backup regularly; the service is not a backup of your data."] },
      { id: "ip", title: "Intellectual property", body: ["The OFTLY software is released under the MIT licence (see the LICENSE file shipped with it). The bundled fonts, Fraunces, Instrument Sans and Atkinson Hyperlegible, are under the SIL Open Font License. The OFTLY name and logo are not licensed by the software licence."] },
      { id: "recommendations", title: "Styling recommendations", body: ["Outfit suggestions come from fixed rules applied to the details you entered. They are ideas, not professional styling, medical, safety or dress-code advice. OFTLY has no data on fit, fabric, warmth, breathability or waterproofing and does not judge them. The match score is an internal measure of colour, formality and the other listed factors, not a guarantee that an outfit is suitable. Weather comes from a third party and may be wrong or unavailable. Check conditions and dress codes yourself."] },
      { id: "availability", title: "Availability and changes", body: ["OFTLY is provided as is. It may be unavailable, interrupted, changed or discontinued, and features may be added or removed. We do not promise any particular uptime."] },
      { id: "suspension", title: "Suspension and deletion", body: ["You can stop at any time and delete your account in [Settings](#/settings). The operator may suspend or delete an account that breaks these terms or threatens the security or operation of the service, and may delete accounts when the service closes. Deleting an account permanently removes its data (see the Privacy policy)."] },
      { id: "liability", title: "Liability", body: ["To the extent the law allows, the service is provided without warranties of any kind, and the operator is not liable for indirect or consequential loss, loss of data, or loss arising from relying on a suggestion. Nothing in these terms limits liability that cannot be limited by law, such as for death or personal injury caused by negligence or for fraud."] },
      { id: "law", title: "Governing law", body: [{ note: "Governing law and where disputes are heard have not been specified for this installation. The operator must complete this, with legal advice, before offering OFTLY to the public." }] },
      { id: "changes", title: "Changes", body: ["If these terms change, the new version appears here with a new date. Continuing to use OFTLY after that means you accept the change."] },
    ],
  },

  /* ------------------------------------------------------------------ COMMUNITY */
  community: {
    title: "Community",
    lead: "OFTLY is private by default. Sharing and discussion are not part of this version, and this page is honest about it.",
    statusTitle: "Not available yet",
    status: "There is no community server in this version of OFTLY, so nothing can be published, moderated or discussed, and no other people's looks are shown. OFTLY will not show invented members, posts, likes or statistics.",
    todayTitle: "What you can do today",
    today: [
      "Build your own looks with [Style Me](#/) and keep them in [Saved outfits](#/outfits).",
      "Press Copy summary on a look to copy its name, pieces and score as text. You can paste that anywhere you choose. It contains no photos or personal details.",
      "See your own style at a glance below, calculated from your wardrobe only.",
    ],
    guidelinesTitle: "Community guidelines (apply when sharing exists)",
    guidelines: [
      "Be kind. Critique outfits, never people, bodies or backgrounds.",
      "Share only your own clothes and photos, and only photos you have the right to share.",
      "Keep faces, children, other people and identifying details out of shared photos.",
      "No harassment, hate, spam, advertising or selling.",
      "Reports are reviewed by a person, and content that breaks these guidelines is removed.",
    ],
    privacyTitle: "How sharing would protect your privacy",
    privacy: [
      "Nothing is shared by default. Sharing would be switched on by you, per outfit, and could be undone at any time.",
      "Wardrobe photos would never be shared unless you choose to include them for that outfit.",
      "Your name, email, preferences, history and garment details would never be shown to others.",
      "You could delete anything you shared, and deleting your account would delete it too.",
    ],
    buildTitle: "What it needs before it can exist",
    build: [
      "A server-side community service: accounts, posts, reports and a moderation queue, with its own tables and permissions.",
      "Consent and visibility controls checked on the server before any photo or text leaves a private account.",
      "A person or team to moderate reports, a published contact for them, and legal review of the guidelines.",
      "The step-by-step plan is in docs/COMMUNITY_IMPLEMENTATION.md in the project.",
    ],
    reportTitle: "Reporting",
    report: "Because nothing is shared, there is nothing to report in the app. To report a problem with OFTLY itself, use the contact on the [Help page](#/help).",
  },

  /* ------------------------------------------------------------------ GET THE APP */
  app: {
    title: "Get the app",
    lead: "OFTLY runs in your browser on any device. You can add it to your home screen or desktop so it opens like an app.",
    /* Add a store URL here ONLY once the listing is live and verified. A button appears automatically; nothing else changes.
       iOS must start with https://apps.apple.com/ and Android with https://play.google.com/store/apps/. */
    stores: { ios: "", android: "" },
    availability: [
      { name: "Web app", state: "Available now", detail: "Open OFTLY in any modern browser on a phone, tablet, laptop or desktop." },
      { name: "Add to home screen (installable web app)", state: "Available now", detail: "Your browser can install OFTLY with its own icon and window. This is a web app, not an App Store or Google Play app." },
      { name: "iPhone and iPad app (App Store)", state: "Planned, not published", detail: "No App Store listing exists yet." },
      { name: "Android app (Google Play)", state: "Planned, not published", detail: "No Google Play listing exists yet." },
    ],
    guides: [
      { id: "ios", title: "iPhone and iPad (Safari)", steps: ["Open OFTLY in Safari at the address you normally use.", "Tap the Share button.", "Choose Add to Home Screen, then Add.", "Open OFTLY from the new icon."] },
      { id: "android", title: "Android phones, including Samsung Galaxy (Chrome)", steps: ["Open OFTLY in Chrome.", "Open the menu (three dots).", "Choose Install app, or Add to Home screen.", "Confirm. OFTLY appears with the other apps."] },
      { id: "samsung", title: "Samsung Internet", steps: ["Open OFTLY in Samsung Internet.", "Open the menu.", "Choose Add page to, then Home screen."] },
      { id: "desktop", title: "Windows, Mac and Linux (Chrome or Edge)", steps: ["Open OFTLY in Chrome or Edge.", "Click the install icon at the right of the address bar, or open the browser menu and choose Install.", "OFTLY opens in its own window. In Safari on a Mac use File, then Add to Dock."] },
    ],
    notes: [
      "The exact wording of the menus can differ between browser versions and devices.",
      "Installing adds a shortcut; your wardrobe stays on the OFTLY server and you still sign in the same way.",
      "Offline: after the first visit the app's screens can open without a connection, but your wardrobe lives on the server, so it needs a connection to load, save or style. Nothing about you is stored for offline use.",
      "The camera is only used when you choose Take photo while adding an item.",
    ],
  },
};
