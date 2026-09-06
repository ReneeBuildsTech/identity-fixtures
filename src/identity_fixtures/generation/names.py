"""
names.py -- wacky/fun fictional name pools for FinTech Fictional Corp's
roster. Nothing here resembles a real person; names lean absurd on purpose
(pun surnames, over-the-top titles) so nobody mistakes this for real PII.
"""

import random

FIRST_NAMES = [
    "Bartholomew", "Fenwick", "Gwendolyn", "Percival", "Marigold", "Cornelius",
    "Ophelia", "Reginald", "Petunia", "Aloysius", "Clementine", "Barnaby",
    "Wilhelmina", "Thaddeus", "Rosalind", "Ignatius", "Bernadette", "Desmond",
    "Fifi", "Montgomery", "Prudence", "Sylvester", "Beatrix", "Cassius",
    "Henrietta", "Ambrose", "Delphine", "Ferdinand", "Hyacinth", "Leopold",
    "Millicent", "Octavia", "Quentin", "Seraphina", "Ulysses", "Vivienne",
    "Winifred", "Xerxes", "Zinnia", "Alfonzo", "Bijou", "Chauncey", "Dagny",
    "Ebenezer", "Florentine", "Gideon", "Hortensia", "Inigo", "Josephine",
    "Kip", "Lavinia", "Mortimer", "Nell", "Oswin", "Pomeline", "Quincy",
    "Roscoe", "Salvatore", "Tallulah", "Ursula", "Vernon", "Waverly", "Xiomara",
    "Yolanda", "Ziggy", "Archibald", "Bettina", "Clyde", "Dorothea", "Elmore",
    "Fenella", "Gustavo", "Harriet", "Isadora", "Jarvis", "Kimberella",
    "Lucius", "Maribel", "Norbert", "Odalys", "Pierpont", "Rufina",
]

LAST_NAMES = [
    "Moneypenny", "Ledger-Wallace", "Cashflow", "Interestrate", "Vaultworth",
    "Debitson", "Creditman", "Overdraft", "Duediligence", "Underwriter",
    "Compoundington", "Amortize", "Collateral", "Escrowfield", "Solvency",
    "Liquidity", "Actuary-Jones", "Hedgeworth", "Portfolio", "Dividendson",
    "Bondsmith", "Equityhart", "Marginwell", "Reconcile", "Auditwright",
    "Fiduciary", "Custodian", "Leverage", "Amortization-Brown", "Riskoff",
    "Compliancewell", "Regulatory", "Chargeback", "Wireroom", "Reserve-Banks",
    "Notional", "Basispoint", "Yieldman", "Treasurer", "Paypernickel",
    "Ironclaw", "Silverstack", "Goldbrooke", "Copperfield-Rex", "Brassbottom",
    "Sterling", "Pennywhistle", "Nickelby", "Dimeworth", "Quarterman",
    "Buckleman", "Ducatworth", "Florinsky", "Guilderman", "Krugerrand",
    "Sovereign-Pitt", "Escudobright", "Talenthorpe", "Denarius", "Obolstone",
]

# Some employees keep a "professional" first name and a totally different
# short/preferred name -- a real, common source of naming drift across
# HR/Okta/AWS when systems disagree on which one to display.
NICKNAME_MAP = {
    "Bartholomew": "Bart", "Gwendolyn": "Gwen", "Percival": "Percy",
    "Cornelius": "Neil", "Reginald": "Reggie", "Aloysius": "Al",
    "Clementine": "Clem", "Barnaby": "Barn", "Wilhelmina": "Willa",
    "Thaddeus": "Tad", "Ignatius": "Iggy", "Bernadette": "Bernie",
    "Desmond": "Dez", "Montgomery": "Monty", "Prudence": "Pru",
    "Sylvester": "Sly", "Beatrix": "Bea", "Cassius": "Cass",
    "Henrietta": "Hattie", "Ambrose": "Amby", "Ferdinand": "Ferdie",
    "Leopold": "Leo", "Millicent": "Milly", "Octavia": "Tavi",
    "Quentin": "Quin", "Seraphina": "Sera", "Ulysses": "Uly",
    "Vivienne": "Viv", "Winifred": "Winnie", "Zinnia": "Zin",
    "Alfonzo": "Al", "Chauncey": "Chance", "Ebenezer": "Eb",
    "Gideon": "Gid", "Josephine": "Jo", "Lavinia": "Vinny",
    "Mortimer": "Mort", "Oswin": "Ozzie", "Roscoe": "Ross",
    "Salvatore": "Sal", "Tallulah": "Lula", "Vernon": "Vern",
    "Yolanda": "Yoli", "Archibald": "Archie", "Clyde": "Clydie",
    "Dorothea": "Dot", "Fenella": "Fen", "Gustavo": "Gus",
    "Isadora": "Izzy", "Norbert": "Norb", "Rufina": "Rufi",
}


def make_name(rng: random.Random) -> tuple[str, str, str]:
    """Returns (first_name, last_name, preferred_name)."""
    first = rng.choice(FIRST_NAMES)
    last = rng.choice(LAST_NAMES)
    preferred = NICKNAME_MAP.get(first, first)
    return first, last, preferred
