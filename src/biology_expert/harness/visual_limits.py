"""Shared, machine-readable bounds for visual promises made by a primitive."""
import re

COUNT_KEYS = ("max_reference_colors", "max_output_colors", "max_managed_labels")
FLAG_KEYS = (
    "supports_extra_sprites", "supports_direction_arrows", "supports_independent_object_translation",
)
LIMIT_KEYS = frozenset((*COUNT_KEYS, *FLAG_KEYS, "grammar_constraints"))
CHANNEL_SIDES = ("upper", "lower")
GEOMETRY_FIELDS = {"realized_geometry_semantics", "unsupported_kinematics"}
HOST_VISUAL_METADATA = GEOMETRY_FIELDS | {"single_channel_side"}


def visual_limits(reference_colors, output_colors, labels, *, extras=False, arrows=False, translation=False, grammar=()):
    return dict(max_reference_colors=reference_colors, max_output_colors=output_colors,
                max_managed_labels=labels, supports_extra_sprites=extras, supports_direction_arrows=arrows,
                supports_independent_object_translation=translation, grammar_constraints=list(grammar))


def legacy_visual_limits(managed_labels=5):
    return visual_limits(1, 1, managed_labels, grammar=[
        "Legacy declaration: use only the named base geometry and motion demonstrated by this primitive; do not promise extra controls."
    ])


def validate_visual_limits(value):
    if not isinstance(value, dict) or value.keys() - HOST_VISUAL_METADATA != LIMIT_KEYS:
        raise ValueError(f"visual_limits must declare {sorted(LIMIT_KEYS)} with optional {sorted(HOST_VISUAL_METADATA)}")
    if "single_channel_side" in value and value["single_channel_side"] not in CHANNEL_SIDES:
        raise ValueError("visual_limits.single_channel_side must be upper or lower")
    for key in COUNT_KEYS:
        if type(value[key]) is not int or value[key] < 0:
            raise ValueError(f"visual_limits.{key} must be a nonnegative integer")
    for key in FLAG_KEYS:
        if type(value[key]) is not bool:
            raise ValueError(f"visual_limits.{key} must be a boolean")
    clauses = value["grammar_constraints"]
    if not isinstance(clauses, list) or not clauses or any(not isinstance(rule, str) or not rule.strip() for rule in clauses):
        raise ValueError("visual_limits.grammar_constraints must list nonempty generic geometry clauses")
    additional = {}
    for key in GEOMETRY_FIELDS & value.keys():
        entries = value[key]
        if not isinstance(entries, list) or any(not isinstance(item, str) or not item.strip() for item in entries):
            raise ValueError(f"visual_limits.{key} must be a list of nonempty strings")
        entries = [item.strip() for item in entries]
        if key == "unsupported_kinematics" and any(not re.fullmatch(r"[a-z][a-z0-9_]*", item) for item in entries):
            raise ValueError("visual_limits.unsupported_kinematics uses snake_case capabilities")
        additional[key] = list(dict.fromkeys(entries))
    return value | {"grammar_constraints": [rule.strip() for rule in clauses]} | additional


_EXTRA_OBJECT = re.compile(
    r"\b(?:(?:additional|extra|standalone|independent|detached|free[- ](?:floating|moving)|separate)"
    r"\s+(?:[\w#-]+\s+){0,4}(?:sprites?|ovals?|ellipses?|envelopes?|boxes|blocks?|objects?|entities)"
    r"|(?:ovals?|ellipses?|envelopes?|outline boxes|overlay boxes)\s+(?:that\s+)?"
    r"(?:around|surrounds?|encloses?|spans?|overlays?|wrapping|encircling))\b",
    re.I,
)
_OMISSION = re.compile(r"\b(?:no|without|omit(?:ted)?|never|exclude(?:d)?|do not|not shown|unrendered)\b", re.I)
_CAPTION_ONLY = re.compile(r"\b(?:caption|condition strip)[ -]only\b|\bonly in (?:the )?(?:caption|condition strip)\b", re.I)


_MOTION_SUBJECT = r"(?:windows?|bubbles?|bodies|objects?|sprites?|markers?|complex(?:es)?|cursors?)"
_TRANSLATE = r"(?:translat\w*|slid\w*|travel\w*|shift\w*|drift\w*)"
_TRANSLATION = re.compile(
    rf"\b(?:{_MOTION_SUBJECT}\s+(?:[\w-]+\s+){{0,4}}?(?:{_TRANSLATE}|mov(?:e[sd]?|ing))"
    r"\s+(?:\w+\s+){0,2}?(?:horizontally|vertically|sideways|laterally|left(?:ward|wards)?|right(?:ward|wards)?"
    r"|along|across|from left to right|from right to left|to the left|to the right)"
    rf"|{_TRANSLATE}\s+(?:(?:an?|the|local|opening|open|whole|entire|independent)\s+){{0,5}}{_MOTION_SUBJECT}"
    r"|mov(?:e[sd]?|ing)\s+(?:(?:an?|the|local|whole|entire)\s+){0,4}opening windows?)\b",
    re.I,
)


_CLAUSE = re.compile(
    r"[;\n]|(?<=[.!?])\s+|\b(?:but|however|whereas|instead(?!\s+of))\b"
    r"|,\s*(?=(?:then|next|show|draw|render|depict|animate)\b)",
    re.I,
)
_NEGATED_ITEM = re.compile(r"\b(?:not(?!\s+only\b)|rather than|instead of)\s+(?:(?:a|an|the|any)\s+)?$", re.I)


def _explicit_promise(text, pattern):
    # A comma can separate items in one negated list. Contrast or a new action ends that scope.
    for clause in _CLAUSE.split(text):
        for match in pattern.finditer(clause):
            before, after = clause[:match.start()], clause[match.end():match.end()+28]
            if not (_OMISSION.search(before) or _NEGATED_ITEM.search(before)
                    or _OMISSION.search(after) or _CAPTION_ONLY.search(clause)):
                return match.group()
    return None


def explicit_extra_sprite(text):
    """Recognize explicit pictorial promises. Leave implicit geometry to semantic review."""
    return _explicit_promise(text, _EXTRA_OBJECT)


def explicit_object_translation(text):
    """Recognize rigid movement promises while allowing local expansion and path growth."""
    return _explicit_promise(text, _TRANSLATION)


_STRAIGHT = re.compile(
    r"\b(?:strictly|perfectly|absolutely|entirely)\s+straight\b"
    r"|\b(?:stay|remain|keep)\b(?:\s+[\w-]+){0,3}\s+(?:straight|unbowed)\b"
    r"|\bonly\s+(?:the\s+)?(?:rungs?\s+(?:dissolv\w*|fad\w*|disappear\w*)|rung dissolution)\b"
    r"|\b(?:rungs?|crossbars?)\s+(?:dissolv\w*|fad\w*|disappear\w*)[^.;]+"
    r"\bwhile\b[^.;]+(?:tracks?|rails?|reference paths?)\s+(?:stay put|stay stationary|remain stationary)\b",
    re.I,
)
_BOW = re.compile(r"\b(?:bow(?:s|ed|ing)?|curv(?:e|es|ed|ing)|bend(?:s|ing)?|bubble(?:s|d)?)\b", re.I)
_OTHER_BOW = re.compile(
    r"\b(?:separate|independent|detached|sliding|traveling|overlay|sprite|initially|before the opening)\b", re.I
)
_BAN_BOW = re.compile(
    r"\b(?:no|without|never|must not|do not|forbid(?:den|s)?|avoid|prohibit(?:ed|s)?)\b"
    r"(?:\s+[\w-]+){0,5}\s+(?:bow(?:s|ed|ing)?|curv(?:e|es|ed|ing)|bend(?:s|ing)?|bubble(?:s|d)?)\b",
    re.I,
)
_ASYMMETRIC = re.compile(
    r"\b(?:rewind(?:s|ing)?|rewound|reclos(?:e|es|ed|ing)|clos(?:e|es|ed|ing)|tighten(?:s|ed|ing)?)"
    r"(?:\s+[\w-]+){0,3}\s+behind\b"
    r"|\b(?:trailing|rear|left)\s+flanks?\b(?:\s+[\w-]+){0,4}\s+"
    r"(?:rewind(?:s|ing)?|rewound|reclos(?:e|es|ed|ing)|clos(?:e|es|ed|ing))\b"
    r"|\b(?:flanks?\s+behind|span\s+ahead)\b[^.;]{0,100}\b(?:rewound|closed|closes?|open(?:s|ed)?)\b",
    re.I,
)
_ANTIPARALLEL_GROWTH = re.compile(
    r"\b(?:grow\w*|extend\w*|assembl\w*|elongat\w*)\s+(?:in\s+)?(?:opposite|antiparallel)\s+directions?\b"
    r"|\b(?:segmented|discontinuous|reverse[- ]direction)\s+(?:growth|synthesis|extension)\b"
    r"|\b(?:grow\w*|extend\w*|assembl\w*)\b(?:\s+[\w-]+){0,4}\s+(?:in|as)\s+(?:short\s+)?(?:separate\s+)?fragments\b",
    re.I,
)
KINEMATIC_PATTERNS = {
    "straight_unbowed_local_opening": _STRAIGHT,
    "asymmetric_flank_rewinding": _ASYMMETRIC,
    "traveling_window_translation": _TRANSLATION,
    "antiparallel_segmented_growth": _ANTIPARALLEL_GROWTH,
}


def conflicting_kinematics(text, capability, *, forbidden=False):
    pattern = KINEMATIC_PATTERNS.get(capability)
    if pattern is None:
        return None
    if capability == "straight_unbowed_local_opening":
        if _CAPTION_ONLY.search(text):
            return None
        if not _OTHER_BOW.search(text):
            if forbidden and not _OMISSION.search(text) and (match := _BOW.search(text)):
                return match.group()
            if match := _BAN_BOW.search(text):
                return match.group()
        if forbidden:
            return _explicit_promise(text, pattern)
    return None if forbidden else _explicit_promise(text, pattern)
