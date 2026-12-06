// Generated from frontend/guides.js. Regenerate rather than editing by hand so the app and website stay identical.
import Foundation

struct StyleGuide: Identifiable { let id: String; let title: String; let blurb: String; let lede: String; let sections: [(String, String)] }

enum StyleGuides {
    static let all: [StyleGuide] = [
        StyleGuide(id: "fabrics", title: "Fabrics, in plain words", blurb: "What cotton, linen, wool and the rest do on a real day.", lede: "Fabric decides how a garment hangs, breathes and ages. Learn six and you can judge most labels.", sections: [
            ("Cotton", "Breathable, easy to wash, creases readily. The everyday default for shirts and tees. Heavier weaves such as twill hold shape; thin poplin looks sharper but wrinkles."),
            ("Linen", "Cool and airy for heat. It creases by nature, so wear it where a relaxed look is welcome. Blends with cotton crease less."),
            ("Wool and merino", "Insulates when cold and releases heat when warm. Fine merino is soft enough against skin. Air it between wears; wash rarely."),
            ("Denim", "Tough cotton twill. Darker, plain denim dresses up; lighter or distressed denim reads casual."),
            ("Silk and satin", "Drape well and catch light, so they dress an outfit up. They mark with water and snag, so treat them gently."),
            ("Polyester and nylon", "Resist creasing, dry quickly and hold up to rain and travel. They hold heat, so they suit cool or active days more than hot ones.")
        ]),
        StyleGuide(id: "white-shirt", title: "The white shirt, five ways", blurb: "One shirt, from desk to weekend.", lede: "A good white shirt is the most versatile piece you can own. These are the changes that matter.", sections: [
            ("Tucked and tailored", "Tuck into dark trousers with leather shoes for work. Keep the top button open and the collar flat."),
            ("Half-tucked", "Tuck only the front into jeans. It defines the waist and looks relaxed but intentional."),
            ("Open over a tee", "Wear it untucked and open over a plain tee in a darker colour, sleeves rolled once or twice."),
            ("Under knitwear", "Let the collar and cuffs show under a crew or V-neck sweater for a layered, smart-casual look."),
            ("Check the fabric", "Thin white fabric can show what is underneath. Choose a slightly heavier cotton if it does.")
        ]),
        StyleGuide(id: "denim-fits", title: "Denim fits, decoded", blurb: "Straight, slim, relaxed and wide, and who they suit.", lede: "Fit is about where the jean sits and how the leg falls. Try the same size in two cuts before you change size.", sections: [
            ("Straight", "Even width from knee to hem. The safest cut; works with sneakers, boots and loafers."),
            ("Slim and skinny", "Close through the leg. Balance with a looser or longer top and a slimmer shoe."),
            ("Relaxed and wide", "Roomier through the thigh and leg. Keep the top more fitted so the outfit has a shape, and choose a chunkier shoe."),
            ("Length", "A small stack or a clean break at the shoe both work. Decide which you want and hem to suit."),
            ("Colour", "Dark indigo is the most adaptable. Mid-blue is casual. Black denim works like black trousers.")
        ]),
        StyleGuide(id: "shoes", title: "Shoes and what they go with", blurb: "Match shoe to trouser to occasion.", lede: "A shoe sets the formality of the whole outfit. Choose it first when the occasion matters.", sections: [
            ("White sneakers", "Clean, plain leather or canvas goes with jeans, chinos and casual dresses. Keep them clean; scuffs show."),
            ("Loafers", "The bridge between smart and casual. Wear with chinos, tailored trousers, or jeans with a shirt."),
            ("Boots", "Chelsea boots suit slim and straight trousers. Heavier lace-ups suit denim and cooler weather."),
            ("Leather and belts", "Keep belt and shoe leather in the same colour family. Black with black, brown with brown."),
            ("Socks", "Match the sock to the trouser or the shoe, not to the shirt, for the cleanest line.")
        ]),
        StyleGuide(id: "colour", title: "Colour coordination", blurb: "Simple rules that make colours work together.", lede: "You need three ideas: neutrals go with everything, one colour can lead, and tonal looks are safe.", sections: [
            ("Start with neutrals", "Black, white, grey, navy, beige and cream pair with nearly anything. A wardrobe built on them is easy to mix."),
            ("Let one colour lead", "Pick a single colour for the outfit and keep the rest quiet. Two strong colours compete."),
            ("Go tonal", "Different shades of the same colour, such as cream with tan, always look composed."),
            ("Repeat a colour", "Echo a colour from your shoes or bag somewhere else in the outfit so it looks chosen."),
            ("Mind your skin and hair", "A colour near your face matters most. If a colour makes you look tired, wear it lower down.")
        ]),
        StyleGuide(id: "capsule", title: "Building a capsule wardrobe", blurb: "Fewer pieces, more outfits.", lede: "A capsule is a small set of pieces that all work together. It reduces decisions and what you buy.", sections: [
            ("Pick a palette", "Choose two or three neutrals and one or two accent colours. Every piece should match at least three others."),
            ("Count the basics", "A common starting point is a few tops, two or three bottoms, two pairs of shoes, a jacket and a bag. Adjust to your life."),
            ("Fill real gaps", "Before buying, check what you already own and what the outfit is missing. OFTLY's gap notes on Today use your own wardrobe for this."),
            ("Quality where you wear most", "Spend more on what you wear weekly, such as shoes and outerwear, and less on trend pieces."),
            ("Review each season", "Retire what you do not wear and note why. The reason tells you what to buy next.")
        ]),
        StyleGuide(id: "care", title: "Garment care basics", blurb: "Make clothes last.", lede: "Washing less and drying carefully does more for a garment than any product.", sections: [
            ("Read the label", "It states the safest wash and dry method. When unsure, wash cool and dry flat."),
            ("Wash less", "Air wool, denim and jackets between wears. Wash denim inside out to keep colour."),
            ("Dry carefully", "Heat shrinks and wears fibres. Hang or lay flat where you can, especially knitwear."),
            ("Store properly", "Fold knitwear so it does not stretch. Hang shirts and jackets on shaped hangers. Stuff leather shoes to hold their form."),
            ("Fix early", "Replace a button or close a seam before it fails. A small repair extends a garment's life.")
        ]),
        StyleGuide(id: "occasions", title: "Dressing for the occasion", blurb: "Work, dates, weddings and travel.", lede: "Match the formality to the event and add one detail that is yours.", sections: [
            ("Work", "Follow the office baseline, then adjust for the day's meetings. Clean, pressed pieces and polished shoes matter more than brand."),
            ("Date", "Choose something comfortable that fits well. Feeling at ease reads better than trying hard."),
            ("Weddings", "Read the invitation. Avoid white or anything that competes with the couple, and check the venue and weather."),
            ("Travel", "Choose pieces that layer, resist creasing and share a palette so a few items make many outfits."),
            ("College and casual", "Comfort first, with one considered piece such as a good jacket or clean sneakers to lift it.")
        ]),
    ]
}
