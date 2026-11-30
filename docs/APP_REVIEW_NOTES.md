# App Review notes and demo account

**No demo account exists yet**: it must be created on the real production server, because the app needs a live back end. Do not put real credentials in this repository.

How to create it: register in the app (or at `https://DOMAIN`) with an email you control, age range 18 or over, then add 8 to 10 garments (tops, bottoms, shoes) by hand so Style me has something to suggest, wear one outfit, and check the diary. Enter the email and password only in App Store Connect, App Review Information, Sign-in required.

Notes to paste for the reviewer:
* OFTLY needs an account because wardrobe data is private to the user. Sign in with the demo account above, or create your own (age range required; under-13 is refused).
* Account deletion: Settings, Delete my account.
* Camera is used only for Take a photo when adding a garment; photos can also be chosen from the library without a permission prompt.
* No in-app purchases, subscriptions, ads, tracking or third-party login. Automatic clothing recognition is not part of this version; garment details are entered manually.
* Password reset sends an email to the account's address (requires SMTP configured on the server).
