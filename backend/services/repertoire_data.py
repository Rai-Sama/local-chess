BOT_KEYWORDS = ("stockfish", "lichess ai", "maia", "komodo", "leela", "bot", "computer", "anonymous")

ARCHETYPES = {
    "Tactical Attacker": {
        "vector": [90, 55, 60, 75, 55, 55],
        "preferred_styles": ["sharp", "tactical", "dynamic"],
        "summary": "Thrives in sharp, forcing positions with rapid piece activity and direct kingside attacks.",
    },
    "Solid Positional Grinder": {
        "vector": [40, 70, 75, 80, 85, 85],
        "preferred_styles": ["solid", "positional"],
        "summary": "Prefers clean pawn structures, low-risk maneuvering, and squeezing small advantages in endgames.",
    },
    "Opening Theorist": {
        "vector": [60, 95, 70, 75, 65, 75],
        "preferred_styles": ["positional", "dynamic", "tactical"],
        "summary": "Builds strong early positions through deep book knowledge and structured opening preparation.",
    },
    "Endgame Technician": {
        "vector": [45, 60, 80, 75, 95, 80],
        "preferred_styles": ["solid", "positional"],
        "summary": "Excels once queens come off the board, converting subtle imbalances with high precision.",
    },
    "Time-Scramble Improviser": {
        "vector": [80, 50, 35, 60, 60, 45],
        "preferred_styles": ["sharp", "dynamic", "hypermodern"],
        "summary": "Creates chaotic, practical complications but frequently burns clock and risks late-game blunders.",
    },
}

COUNTER_MAP = {
    "Sicilian Defense": [
        {"for_side": "white", "counter": "Sicilian: Alapin Variation (2.c3)", "eco": "B22", "moves": "e4 c5 c3 Nf6 e5 Nd5 d4 cxd4 Nf3", "reason": "Sidesteps heavy Open Sicilian theory and gives White a clean, reliable d4-e4 center."},
        {"for_side": "white", "counter": "Sicilian: Rossolimo Attack (3.Bb5)", "eco": "B30", "moves": "e4 c5 Nf3 Nc6 Bb5 g6 O-O Bg7", "reason": "Puts immediate positional pressure on Black's structure against 2...Nc6."},
    ],
    "French Defense": [
        {"for_side": "white", "counter": "French Defense: Tarrasch Variation (3.Nd2)", "eco": "C03", "moves": "e4 e6 d4 d5 Nd2 Nf6 e5 Nfd7 Bd3 c5 c3", "reason": "Avoids the sharp Winawer pin while keeping strong central flexibility."},
        {"for_side": "white", "counter": "French Defense: Exchange Variation (3.exd5)", "eco": "C01", "moves": "e4 e6 d4 d5 exd5 exd5 Nf3 Nf6 Bd3", "reason": "Eliminates Black's locked-center counterplay and opens clean piece play."},
    ],
    "Caro-Kann Defense": [
        {"for_side": "white", "counter": "Caro-Kann: Advance Variation (3.e5)", "eco": "B12", "moves": "e4 c6 d4 d5 e5 Bf5 Nf3 e6 Be2", "reason": "Seizes space immediately and forces Black to prove counterplay with c5."},
        {"for_side": "white", "counter": "Caro-Kann: Panov-Botvinnik Attack", "eco": "B14", "moves": "e4 c6 d4 d5 exd5 cxd5 c4 Nf6 Nc3 e6 Nf3", "reason": "Creates dynamic open lines against a passive Caro-Kann setup."},
    ],
    "London System": [
        {"for_side": "black", "counter": "Immediate ...c5 & ...Qb6 Counterattack", "eco": "D02", "moves": "d4 d5 Bf4 c5 e3 Nc6 c3 Qb6 Qb3 c4", "reason": "Challenges d4 immediately and targets White's undefended b2 pawn."},
        {"for_side": "black", "counter": "King's Indian Setup vs London", "eco": "A48", "moves": "d4 Nf6 Bf4 g6 Nf3 Bg7 e3 O-O h3 d6", "reason": "Neutralizes the London bishop diagonal and prepares an e5 break."},
    ],
    "Italian Game": [
        {"for_side": "black", "counter": "Two Knights Defense (3...Nf6)", "eco": "C55", "moves": "e4 e5 Nf3 Nc6 Bc4 Nf6 d3 Bc5 c3 d6", "reason": "Takes the initiative against e4 rather than defending passively."},
        {"for_side": "black", "counter": "Petrov's Defense (2...Nf6)", "eco": "C42", "moves": "e4 e5 Nf3 Nf6 Nxe5 d6 Nf3 Nxe4 d4 d5", "reason": "Sidesteps Italian traps completely with rock-solid symmetry."},
    ],
    "Ruy Lopez": [
        {"for_side": "black", "counter": "Ruy Lopez: Berlin Defense (3...Nf6)", "eco": "C65", "moves": "e4 e5 Nf3 Nc6 Bb5 Nf6 O-O Nxe4 d4 Nd6", "reason": "Ultra-solid counterattack on e4 that neutralizes White's attacking plans."},
    ],
    "Queen's Gambit": [
        {"for_side": "black", "counter": "Slav Defense (2...c6)", "eco": "D10", "moves": "d4 d5 c4 c6 Nf3 Nf6 Nc3 dxc4 a4 Bf5", "reason": "Supports d5 without locking in the light-squared bishop."},
        {"for_side": "black", "counter": "Nimzo-Indian Defense (3...Bb4)", "eco": "E20", "moves": "d4 Nf6 c4 e6 Nc3 Bb4 e3 O-O Bd3 d5", "reason": "Dynamic control over e4 with flexible pawn structures."},
    ],
    "King's Indian Defense": [
        {"for_side": "white", "counter": "King's Indian: Samisch Variation (5.f3)", "eco": "E80", "moves": "d4 Nf6 c4 g6 Nc3 Bg7 e4 d6 f3 O-O Be3", "reason": "Locks down g4 and prepares a powerful kingside assault."},
    ],
    "Scandinavian Defense": [
        {"for_side": "white", "counter": "Main Line Rapid Development (3.Nc3 & d4)", "eco": "B01", "moves": "e4 d5 exd5 Qxd5 Nc3 Qa5 d4 Nf6 Nf3 c6 Bc4", "reason": "Punishes early queen moves by gaining tempos and central space."},
    ],
}

WHITE_REPERTOIRE_RECS = [
    {"for_side": "white", "eco": "D02", "name": "London System", "moves": "d4 d5 Bf4 Nf6 e3 c5 c3 Nc6 Nd2 e6 Ngf3", "style": "solid", "why": "Low-theory, reliable pyramid setup with clear middlegame plans against almost any Black setup."},
    {"for_side": "white", "eco": "C53", "name": "Italian Game: Giuoco Piano", "moves": "e4 e5 Nf3 Nc6 Bc4 Bc5 c3 Nf6 d3 d6 O-O", "style": "positional", "why": "Rich strategic maneuvering with safe king and flexible central breaks (d4)."},
    {"for_side": "white", "eco": "C25", "name": "Vienna Game / Gambit", "moves": "e4 e5 Nc3 Nf6 f4 d5 fxe5 Nxe4 Nf3", "style": "sharp", "why": "Aggressive, practical 1.e4 weapon that catches club players off-guard."},
    {"for_side": "white", "eco": "C44", "name": "Scotch Game", "moves": "e4 e5 Nf3 Nc6 d4 exd4 Nxd4 Nf6 Nc3 Bb4", "style": "tactical", "why": "Immediately opens the center for active piece play without memorizing 20 moves of Ruy Lopez."},
    {"for_side": "white", "eco": "D06", "name": "Queen's Gambit", "moves": "d4 d5 c4 e6 Nc3 Nf6 cxd5 exd5 Bg5 Be7 e3", "style": "positional", "why": "Classical central dominance with clean minority-attack or central e4 plans."},
    {"for_side": "white", "eco": "E00", "name": "Catalan Opening", "moves": "d4 Nf6 c4 e6 g3 d5 Bg2 Be7 Nf3 O-O O-O", "style": "positional", "why": "Combines Queen's Gambit structure with relentless Bg2 long-diagonal pressure."},
    {"for_side": "white", "eco": "A10", "name": "English Opening", "moves": "c4 e5 Nc3 Nf6 Nf3 Nc6 g3 d5 cxd5 Nxd5 Bg2", "style": "dynamic", "why": "Flexible flank opening that plays a reversed Sicilian a tempo up."},
    {"for_side": "white", "eco": "B22", "name": "Sicilian: Alapin Variation", "moves": "e4 c5 c3 Nf6 e5 Nd5 d4 cxd4 Nf3 Nc6 cxd4", "style": "solid", "why": "Neutralizes sharp Sicilian theory and fights cleanly for a classical d4-e4 center."},
]

BLACK_REPERTOIRE_RECS = [
    {"for_side": "black", "against": "1.e4", "eco": "B10", "name": "Caro-Kann Defense", "moves": "e4 c6 d4 d5 Nc3 dxe4 Nxe4 Bf5 Ng3 Bg6", "style": "solid", "why": "Rock-solid pawn structure with healthy endgames and an active light-squared bishop."},
    {"for_side": "black", "against": "1.e4", "eco": "B20", "name": "Sicilian: Accelerated Dragon", "moves": "e4 c5 Nf3 Nc6 d4 cxd4 Nxd4 g6 Nc3 Bg7 Be3 Nf6", "style": "dynamic", "why": "Counterattacking setup against 1.e4 with Bg7 pressure and avoids Yugoslav Attack sharp traps."},
    {"for_side": "black", "against": "1.e4", "eco": "C00", "name": "French Defense", "moves": "e4 e6 d4 d5 Nc3 Nf6 e5 Nfd7 f4 c5 Nf3 Nc6", "style": "positional", "why": "Structured counterattacking defense targeting White's d4 pawn base with ...c5."},
    {"for_side": "black", "against": "1.e4", "eco": "C42", "name": "Petrov's Defense", "moves": "e4 e5 Nf3 Nf6 Nxe5 d6 Nf3 Nxe4 d4 d5 Bd3", "style": "solid", "why": "Neutralizes 1.e4 gambits and Italian/Ruy Lopez attacks with clean symmetry."},
    {"for_side": "black", "against": "1.d4", "eco": "D10", "name": "Slav Defense", "moves": "d4 d5 c4 c6 Nf3 Nf6 Nc3 dxc4 a4 Bf5 e3 e6", "style": "solid", "why": "Defends d5 solidly while keeping the c8 bishop free to develop outside the pawn chain."},
    {"for_side": "black", "against": "1.d4", "eco": "E20", "name": "Nimzo-Indian Defense", "moves": "d4 Nf6 c4 e6 Nc3 Bb4 e3 O-O Bd3 d5 Nf3 c5", "style": "positional", "why": "Fights directly for e4 and creates rich positional imbalances against 1.d4."},
    {"for_side": "black", "against": "1.d4", "eco": "E60", "name": "King's Indian Defense", "moves": "d4 Nf6 c4 g6 Nc3 Bg7 e4 d6 Nf3 O-O Be2 e5", "style": "sharp", "why": "Dynamic counterattacking weapon against 1.d4 aiming for a fierce kingside ...f5 attack."},
    {"for_side": "black", "against": "1.d4", "eco": "D30", "name": "Queen's Gambit Declined", "moves": "d4 d5 c4 e6 Nc3 Nf6 Bg5 Be7 e3 O-O Nf3 h6", "style": "solid", "why": "Timeless classical defense with safe king and clear ...c5 or ...e5 breaks."},
]
