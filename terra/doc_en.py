"""Documentation — English."""
PAGES = [
    ("Documentation",
     "Terra Divina is a god game. You do not command your followers: you shape the land for them, "
     "and they build, grow and set off to conquer. Your power, faith, comes from their numbers.\n\n"
     "Choose a chapter, or turn the pages with ← and → (or the buttons below).",
     None),
    ("The goal of the game",
     "Each people starts on its own island with a handful of followers. Wipe out the enemy peoples: "
     "a people with no dwelling and no follower left is eliminated, and the last one alive wins.\n\n"
     "• Flatten the land: on a large flat area, your followers build bigger dwellings.\n"
     "• The more inhabitants you have, the more faith you earn, and the more powers you can cast.\n"
     "• The islands are separated by the sea: raise land in the water to build a bridge to the enemy.\n"
     "• A full dwelling sends out half of its inhabitants: they go and build further away, "
     "or attack a nearby enemy dwelling.\n\n"
     "The bar at the top of the screen shows each people's strength: for all its dwellings and all its "
     "followers on the move, the inhabitants multiplied by the strength of their dwelling.",
     None),
    ("Shaping the land",
     "The first power, always available, costs 1 faith point per corner moved.\n\n"
     "• Raising a corner lifts the land (in the sea, it emerges).\n"
     "• Lowering a corner sinks it (until it drowns).\n\n"
     "You can only act on your territory: the area around your dwellings and followers, "
     "edged with a dotted line (key T to show or hide it). Slopes stay gentle: "
     "a corner is never more than one level above its neighbours, the land follows.\n\n"
     "Beware: a dwelling whose ground is no longer flat falls into ruin, and its inhabitants come out.",
     None),
    ("Dwellings and strength",
     "The size of a dwelling depends on the flat, free ground around it. The bigger it is, "
     "the stronger its inhabitants, but the slower they are born.\n\n"
     "• A dwelling's strength = its inhabitants × the strength of one inhabitant.\n"
     "• A group of followers stronger than an enemy dwelling takes it; otherwise it weakens it.\n"
     "• A growing dwelling absorbs the small dwellings of its own side that are in its way.\n"
     "• Houses and manors take up 2×2 tiles, the castle 3×3.",
     "demeures"),
    ("Followers",
     "Followers leaving a dwelling form groups: their strength is that of the inhabitants in them. "
     "Depending on their strength, they look like vagrants, peasants, militiamen, knights or princes.\n\n"
     "• Outside a dwelling, a follower wears out: his small life bar empties in 80 seconds.\n"
     "• He does not let himself die: nearly exhausted, if he cannot build, he goes into a dwelling "
     "of his own side that has room.\n"
     "• Fallen into the water, he swims to the shore, but his life melts away in 5 seconds.\n"
     "• Two enemy groups that meet fight a duel: each blow costs both, "
     "the stronger keeps roughly the difference.\n"
     "• A very strong group (over 120) no longer builds: it sets off to conquer.",
     None),
    ("Powers (1 to 4)",
     "Each power has a fixed price in faith. Faith comes from your inhabitants, a little every second.\n\n"
     "• Shape (1 per corner): raise, lower.\n"
     "• Earthquake (150): the earth shakes around the target; dwellings no longer on flat ground fall into ruin.\n"
     "• Call to arms (40): you plant a flag for 30 seconds; your followers on the move gather there, "
     "merge, then attack the nearby enemy dwellings.\n"
     "• Swamp (90): on flat ground, even on enemy land. It swallows the dwellings in the area, "
     "then each swamp tile swallows one group of followers and closes up.",
     "pouvoirs_a"),
    ("Powers (5 to 8)",
     "• Mountain (200): a mountain rises around the target, even outside your territory; "
     "everything flat there is upset.\n"
     "• Knight (120): see the next page.\n"
     "• Flood (450): the waters rise, all the land sinks by one level, for everyone. "
     "The peoples living low lose the most.\n"
     "• Armageddon (800): the final battle, see further on.\n\n"
     "With the keyboard, choose a power with the digits 1 to 8, aim with the cursor, cast with Enter. "
     "With the mouse or a finger, touch its button at the bottom of the screen, then the target.",
     "pouvoirs_b"),
    ("The knight",
     "Cast the spell on your territory: it sets up a rally point for 45 seconds at most.\n\n"
     "• While it lasts, your followers on the move walk there and merge into a single knight, "
     "stronger and stronger.\n"
     "• Cast the spell again (it is free) to end the rally: the knight then sets off to attack "
     "the enemy. The spell's button shows the time left.\n"
     "• The knight does not take dwellings: he razes them, one after another, as long as he is stronger "
     "than them. He needs a path on foot: without a bridge, he waits.\n"
     "• He does not wear out. If he falls, you are told.",
     None),
    ("Armageddon",
     "The most expensive power (800) ends the game.\n\n"
     "• It breaks out at once in the centre of the map: an arena rises from the sea, linked to each island by a causeway.\n"
     "• All dwellings empty: every inhabitant of every people walks to the arena and fights there.\n"
     "• Nobody can cast any power any more, not even shape the land.\n"
     "• There, everyone runs and strikes three times faster. A follower with no path to the arena "
     "wears out in a few seconds.\n"
     "• After 30 seconds at most, the strongest people (or team) wins.\n\n"
     "Total strength is what counts, not faith: cast it when your people is clearly stronger.",
     None),
    ("Several peoples, teams",
     "From 2 to 4 peoples can play: blues, reds, greens and yellows. With 2, two islands face each other; "
     "with 3 or 4, four islands (with 3, one stays free).\n\n"
     "• Every god for himself: an eliminated people watches the rest, the last one alive wins.\n"
     "• Two against two (with 4): the blues and the greens, on the two islands of the same side, against "
     "the reds and the yellows. Allies do not fight each other or take each other's dwellings; their knight "
     "and Armageddon only target the other team.\n"
     "• Terrain spells (earthquake, flood, mountain) hit everyone: do not drown your ally!\n"
     "• A team wins when the other is gone, even if one of its peoples fell along the way.\n\n"
     "Against the computer, choose 1, 2 or 3 rivals, or “Teams”: the greens are then your allies.",
     None),
    ("Playing on a local network",
     "PCs and Android phones play together on the same network (the same router or Wi-Fi), "
     "without Internet.\n\n"
     "• Host: you play the blues; the other devices choose “Join a game”, "
     "the game shows up by itself (otherwise, type the address shown by the host).\n"
     "• Server: a PC runs the game without playing, for instance for several phones.\n"
     "• First choose the number of peoples. The game starts when all places are taken, "
     "or earlier with “Start the game now”: the computer takes the free places.\n"
     "• If a player leaves, the computer takes over.\n"
     "• All devices must have the same version of the game. Each one keeps its own language.",
     None),
    ("Controls",
     "Mouse: left click to raise, right click to lower, wheel to zoom; the view scrolls when the mouse "
     "touches the edge of the screen. Phone: one finger applies the tool chosen at the bottom (holding "
     "“Raise” removes land), dragging moves the view, two fingers zoom.\n\n"
     "Your keys (to change in Settings → Keyboard keys):",
     "touches"),
    ("Tips",
     "• At first, flatten around your first tents: huts, then houses, fill up faster.\n"
     "• Keep some faith aside: a well-placed earthquake on the big enemy dwellings is worth more "
     "than ten small reshapings.\n"
     "• A narrow bridge is easy to defend: the knight and the flags have to cross it.\n"
     "• The swamp is fearsome on crowded flat ground, but it does not last.\n"
     "• Do not cast Armageddon to get out of a tight spot: the strongest wins.\n"
     "• Game too fast? Settings → Game pace: slower births, or the whole game slower.\n"
     "• F1 in game: a reminder of the controls. Esc: the menu.",
     None),
]
