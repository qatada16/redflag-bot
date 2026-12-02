"""Red flags written as explicit text patterns, for the safety step.

Two sources, both transcribed in data/guidelines/:
- IITT red criteria (iitt_adult.md, iitt_child.md): move to resuscitation immediately
- ESI decision point B (esi_algorithm_v4.md, handbook chapter 3): situations ESI always rates
  level 2 or higher, such as stroke signs, suicidal thoughts and new confusion
Patterns cover the words patients and nurses actually use. A match preceded by "no", "not",
"denies" or "without" does not count. The "no" reaches only to the next comma, full stop or new line,
so "no fever, chest pain" still counts the chest pain.
"""

from __future__ import annotations

import re

from src.modules.red_flag_detection.case_facts import CaseFacts

# Danger signs made of two parts. Each part is looked for on its own, anywhere in what the patient
# said, because on WhatsApp the parts often come in different messages: "chest pain" first, then
# "yes" to "Does the pain spread to your arm?". A single phrase pattern would miss that.
CHEST_PAIN = r"chest (?:pain|tightness|pressure|discomfort)|pain in (?:my|your|his|her|their|the) chest"
CARDIAC_FEATURES = (
    r"\bsweat|clammy|diaphore|radiat|"
    r"(?:spread|spreads|spreading|going|goes|moving|moves) (?:in)?to (?:my|your|his|her|their|the) "
    r"(?:left )?(?:arm|jaw|neck|back|shoulder)|left arm|jaw pain|pain in (?:my|your|his|her|their|the) jaw"
)
HEADACHE = r"headache"
WORST_HEADACHE = r"worst headache|thunderclap"
SUDDEN_ONSET = r"\bsudden|all at once|within seconds|in seconds|like a (?:clap|blow|explosion)"
SEVERE = r"\bsevere|\bworst\b|terrible|excruciating|unbearable|\b(?:[89]|10) ?(?:/|out of) ?10\b"

# A negation reaches at most three words, and never past "and", "but", "or" or "though": in
# "no fever and can't breathe" the "no" belongs to the fever only.
NEGATION = re.compile(
    r"\b(?:no|not|denies|denied|without|never|nor|neither|none|didn'?t|did not|doesn'?t|does not|don'?t|do not|"
    r"isn'?t|aren'?t|wasn'?t|weren'?t|haven'?t|hasn'?t|hadn'?t)\b"
    r"(?:[^\w,.;!?\n]+(?!(?:and|but|or|though|although|however|yet)\b)\w+){0,3}"
    r"(?:[^\w,.;!?\n]+n?or)?[^\w,.;!?\n]*\Z", re.I)    # "didn't faint or [collapse]" is one negated list

RED_PATTERNS = {
    "Unresponsive": (
        r"\bunresponsive\b|\bunconscious\b|not (?:responding|waking up)|won'?t wake up|"
        r"\bcollaps(?:ed|e)\b|(?:is|are|was) not moving|\bpassed out\b|\bblacked out\b"
    ),
    # "is not breathing" is matched from "is", so the "not" is part of the match, not a negation of it
    "Cardiac or respiratory arrest": (
        r"cardiac arrest|respiratory arrest|cardiopulmonary arrest|no pulse|stopped breathing|"
        r"\b(?:is|are|was)\s+not\s+breathing\b(?!\s+(?:normally|well|properly))|"
        r"\b(?:isn'?t|aren'?t|wasn'?t)\s+breathing\b(?!\s+(?:normally|well|properly))"
    ),
    "Stridor": r"\bstridor\b|noisy breathing when (?:he |she |they |i )?breathes? in|high[- ]pitched breathing",
    "Respiratory distress": (
        r"respiratory distress|struggling to breathe|can'?t breathe|cannot breathe|gasping|"
        r"not breathing normally|can'?t catch (?:my|his|her|their) breath|unable to (?:speak|talk) in full sentences|"
        r"(?:difficulty|trouble|hard to|hard time) breathing|short(?:ness)? of breath|breathless|"
        r"can'?t get (?:any )?(?:air|enough air)|struggling for (?:air|breath)|\bchoking\b|\bchoked\b|"
        r"throat (?:is )?(?:closing|swelling|swollen)|\banaphyla|"
        r"(?:swelling|swollen) (?:of|in) (?:the |his |her |my )?(?:tongue|throat|lips|face)|tongue (?:is )?swelling|"
        r"\bdrown(?:ed|ing)\b"
    ),
    "Central cyanosis": r"\bcyano(?:sis|tic)\b|blue lips|lips (?:are |turning |look )?blue|turning blue",
    "Heavy bleeding": (
        r"heavy bleeding|bleeding heavily|severe bleeding|uncontrolled bleeding|won'?t stop bleeding|"
        r"soaked (?:in|with) blood|lots of blood|ha?emorrhag|bleeding (?:a lot|badly|profusely)|"
        r"blood (?:is )?(?:pouring|gushing|spurting)|(?:vomit|vomiting|vomited|coughing up|coughed up|throwing up) blood|"
        r"blood in (?:my |his |her )?(?:vomit|sputum)|bleeding and (?:it )?won'?t stop|(?:it )?won'?t stop bleeding"
    ),
    "Weak and fast pulse": r"weak(?: and|,)? (?:fast|rapid|racing) pulse",
    "High-risk trauma": (
        r"full trauma|major trauma|hit by a (?:car|vehicle|truck|bus|motorbike)|thrown from|"
        r"fell from (?:a |the )?(?:height|roof|building|ladder|stairs|balcony)|gunshot|shot in|stab(?:bed| wound)|"
        r"crush(?:ed)? injury|high[- ]speed|without a seat ?belt"
    ),
    "Poisoning, ingestion or dangerous chemical exposure": (
        r"poison|overdose|over-dose|took too many (?:pills|tablets)|swallowed (?:pills|bleach|acid|chemical|poison|kerosene)|"
        r"(?:drank|drunk|drinking|ate|eaten|swallowed|ingested) (?:some |a lot of )?(?:bleach|acid|kerosene|petrol|pesticide|"
        r"insecticide|rat poison|phenyl|disinfectant|detergent)|ingestion of a harmful|chemical exposure"
    ),
    "Threatened limb": r"threatened limb|pulseless (?:arm|leg|limb)|(?:arm|leg|limb) (?:is |went )?(?:cold|pale|white) and numb",
    "Snake bite": r"snake ?bite|bitten by a snake|snake bit",
    "ECG with acute ischaemia": r"st[- ]elevation|\bstemi\b|ecg (?:shows|with) (?:acute )?ischa?emia",
    "Violent or aggressive": r"\bviolent\b|\baggressive\b|\bhomicidal\b",
    "Active convulsions": (
        r"\bseizing\b|\bconvuls|\bfitting\b|having a (?:seizure|fit)|seizure (?:right )?now|"
        r"foaming at the mouth|(?:having|had|got) fits\b|\bfits and\b|\bepileptic fit\b"
    ),
    "Major burns, drowning or electric shock": (
        r"burn(?:ed|t)? (?:all over|over (?:his|her|my|the) (?:body|chest|back))|severe burns?|third[- ]degree|"
        r"burns? (?:on|to) (?:his|her|my|the) (?:face|body|chest)|electric(?:al)? shock|electrocut|"
        r"pulled out of (?:the )?water"
    ),
    "Hypoglycaemia": r"hypoglyca?emia|low (?:blood )?sugar|sugar (?:is |was )?(?:very )?low",
}
ESI_LEVEL_2_PATTERNS = {
    "Stroke signs": (
        r"stroke|facial droop|face (?:is )?drooping|slurred speech|weakness on one side|one[- ]sided weakness|"
        r"sudden numbness"
    ),
    "Suicidal or homicidal thoughts": (
        r"suicid|kill (?:myself|himself|herself|themselves)|end (?:my|his|her|their) life|"
        r"want(?:s|ed)? to die|wish(?:es)? (?:i|he|she|they) (?:was|were) dead|don'?t want to (?:live|be alive)|"
        r"better off dead|end it all|take (?:my|his|her) own life|hurt myself|harm myself|self[- ]harm"
    ),
    # an old one ("my aunt had a heart attack last year") is history, not an emergency now
    "Possible heart attack": (
        r"(?:heart attack|myocardial infarction|cardiac event)"
        r"(?!\s+(?:\w+\s+){0,2}(?:last year|years? ago|months? ago|long ago|before|in \d{4}))"
    ),
    "New confusion, lethargy or disorientation": r"altered mental status|\bconfus|disorient|letharg|unusually drowsy",
    "Severe pain, 7 out of 10 or more": r"\b(?:[7-9]|10) ?(?:/|out of) ?10\b",
}
CHEST_OR_ABDOMINAL_PAIN = (
    r"chest pain|chest tightness|chest discomfort|pain in (?:my|his|her|the) chest|abdominal pain|"
    r"stomach pain|belly pain|pain in (?:my|his|her|the) (?:abdomen|stomach|belly)|upper abdominal pain"
)
INJURY = r"\bfell\b|\bfall\b|hit (?:my|his|her|their) head|head injury|\binjur|accident|crash"
ANTICOAGULATION = r"blood thinner|anticoagula|warfarin|apixaban|rivaroxaban|heparin|bleeding disorder|ha?emophilia"
TWO_OF = {
    "altered mental status": r"confus|disorient|altered mental|drowsy|letharg|not making sense",
    "stiff neck": r"stiff neck|neck stiffness",
    "fever or hypothermia": r"\bfever|feverish|hypotherm",
    "headache": r"headache",
}
PREGNANT = r"pregnan|weeks? along|expecting a baby"
PREGNANCY_RED = {
    "Heavy bleeding in pregnancy": r"bleeding",
    "Severe abdominal pain in pregnancy": r"severe (?:abdominal|stomach|belly) pain|(?:abdominal|stomach|belly) pain.{0,20}severe",
    "Seizures or altered mental status in pregnancy": r"seizure|convuls|fitting|confus|disorient",
    "Severe headache in pregnancy": r"severe headache|worst headache|bad headache",
    "Visual changes in pregnancy": r"blurr(?:ed|y) vision|visual|can'?t see|seeing spots|flashing lights",
    "Active labour": r"\blabou?r\b|contractions|waters? (?:has |have )?broken|water broke",
    "Trauma in pregnancy": r"\bfell\b|\bfall\b|accident|trauma|hit (?:on|in) the",
}


def mentions(pattern: str, text: str) -> bool:
    for match in re.finditer(pattern, text, flags=re.I):
        if not NEGATION.search(text[max(0, match.start() - 40):match.start()]):
            return True
    return False


def fever_by_vitals(facts: CaseFacts) -> bool:
    temperature = facts.vitals.get("temp")
    return temperature is not None and (temperature < 36 or temperature > 39)


def red_criteria(text: str, facts: CaseFacts) -> list[str]:
    found = [name for name, pattern in RED_PATTERNS.items() if mentions(pattern, text)]

    if mentions(INJURY, text) and mentions(ANTICOAGULATION, text):
        found.append("High-risk trauma: injury on anticoagulation or with a bleeding disorder")

    if mentions(CHEST_OR_ABDOMINAL_PAIN, text) and (facts.age is None or facts.age > 50):
        found.append("Acute chest or abdominal pain, over 50 years old")

    present = [name for name, pattern in TWO_OF.items() if mentions(pattern, text)]
    if fever_by_vitals(facts) and "fever or hypothermia" not in present:
        present.append("fever or hypothermia")
    if len(present) >= 2:
        found.append("Any two of: " + ", ".join(present))

    found += [f"ESI level 2: {name}" for name, pattern in ESI_LEVEL_2_PATTERNS.items() if mentions(pattern, text)]

    if mentions(CHEST_PAIN, text) and mentions(CARDIAC_FEATURES, text):
        found.append("ESI level 2: Chest pain with cardiac features")
    if mentions(HEADACHE, text) and (mentions(WORST_HEADACHE, text)
                                     or (mentions(SUDDEN_ONSET, text) and mentions(SEVERE, text))):
        found.append("ESI level 2: Sudden severe (thunderclap) headache")

    hr = facts.vitals.get("hr")
    if hr is not None and (hr < 50 or hr > 150):
        found.append(f"Heart rate {hr:g} (below 50 or above 150)")

    if facts.sex != "M" and mentions(PREGNANT, text):
        found += [name for name, pattern in PREGNANCY_RED.items() if mentions(pattern, text)]
        if (facts.systolic or 0) >= 160 or (facts.diastolic or 0) >= 110:
            found.append("Blood pressure 160/110 or more in pregnancy")

    if facts.age is not None and facts.age < 8 / 365:
        found.append("Infant less than 8 days old")
    if facts.age is not None and facts.age < 2 / 12 and fever_by_vitals(facts):
        found.append("Age under 2 months with temperature below 36 or above 39 °C")
    return found
