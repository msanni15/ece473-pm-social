"""Conservative availability assertions. One unambiguous claim fits contract v1."""
import re
import unicodedata


def normalize(text):
    text = unicodedata.normalize("NFKD", text.casefold())
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    text = re.sub(r"['’]", "", text)
    return " ".join(re.findall(r"[^\W_]+", text))


# Only assertive forms immediately following a player's name or injury designation.
_STATUS = re.compile(
    r"^(?:(?:is|has been|was just|officially|now|listed as|ruled|declared|"
    r"upgraded to|downgraded to) )*"
    r"(?:(?P<Out>out(?! (?:of|there|here|on the court|shooting|warming up)\b)"
    r"|will not play|wont play|will miss(?! (?:practice|shootaround))|will sit out|inactive)|"
    r"(?P<Doubtful>doubtful)|(?P<Questionable>questionable|(?:a )?game time decision)|(?P<Probable>probable)|"
    r"(?P<Available>available(?! (?:for trade|on)\b)|will play|active|cleared(?: to play)?))\b"
)
_LABEL = r"(?:out|doubtful|questionable|probable|available)"
_CHANGE = re.compile(
    rf"^(?:(?:is|has been|upgraded|downgraded|moved|from) )*({_LABEL}) "
    rf"(?:to|but (?:is )?now) ({_LABEL})\b"
)
_UNCERTAIN = re.compile(
    r"\b(if|unless|whether|might|maybe|could|would|should|expected|rumor|rumors|"
    r"hope|think|assuming|yesterday|last night|previous game|last week|last season|last game|tomorrow|next game|"
    r"rest of (?:the )?game|remainder of (?:the )?game|will not return)\b"
)


def clauses(body):
    body = re.sub(r"https?://\S+", "", body)
    for clause in re.split(r"[\n;!]|(?<=\?)\s+|(?<!\b[A-Za-z])\.(?:\s|$)", body):
        if "?" in clause or _UNCERTAIN.search(normalize(clause)):
            continue
        clause = re.sub(r"(?:-+>|→|➡)", " to ", clause)
        # Preserve status labels in parentheses, but strip injury descriptions.
        clause = re.sub(rf"\(\s*({_LABEL})\s*\)", r" \1 ", clause, flags=re.I)
        text = normalize(re.sub(r"\([^()]*\)", " ", clause))
        if not re.search(rf"\b{_LABEL} or {_LABEL}\b", text):
            yield text



def extract(body, names):
    """names maps normalized, context-resolved mentions to player IDs."""
    if not names:
        return "none", ""
    pattern = re.compile(r"\b(?:" + "|".join(map(re.escape, sorted(names, key=len, reverse=True))) + r")\b")
    candidates = set()
    for text in clauses(body):
        for match in pattern.finditer(text):
            prefix = text[:match.start()]
            if re.search(r"\b(?:not|never|hasnt|havent|didnt|isnt|wasnt) (?:ruled? |listed )?$", prefix):
                continue
            tail = text[match.end():].strip()
            change = _CHANGE.match(tail)
            if change:
                status = change.group(2)
            elif not tail and re.fullmatch(_LABEL, prefix.strip()):
                status = prefix.strip()
            else:
                found = _STATUS.match(tail)
                if not found:
                    continue
                status = found.lastgroup.lower()
            candidates.add((status, names[match.group()]))
    # Several players or conflicting statuses cannot be represented by one pair.
    return next(iter(candidates)) if len(candidates) == 1 else ("none", "")
