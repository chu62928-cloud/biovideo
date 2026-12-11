"""Shared, machine-readable bounds for visual promises made by a primitive."""
import re

COUNT_KEYS = ("max_reference_colors", "max_output_colors", "max_managed_labels")
FLAG_KEYS = (
    "supports_extra_sprites", "supports_direction_arrows", "supports_independent_object_translation",
)
LIMIT_KEYS = frozenset((*COUNT_KEYS, *FLAG_KEYS, "grammar_constraints"))
CHANNEL_SIDES = ("upper", "lower")


def visual_limits(reference_colors, output_colors, labels, *, extras=False, arrows=False, translation=False, grammar=()):
    return dict(max_reference_colors=reference_colors, max_output_colors=output_colors,
                max_managed_labels=labels, supports_extra_sprites=extras, supports_direction_arrows=arrows,
                supports_independent_object_translation=translation, grammar_constraints=list(grammar))


def legacy_visual_limits(managed_labels=5):
    return visual_limits(1, 1, managed_labels, grammar=[
        "Legacy declaration: use only the named base geometry and motion demonstrated by this primitive; do not promise extra controls."
    ])


def validate_visual_limits(value):
    if not isinstance(value, dict) or value.keys() - {"single_channel_side"} != LIMIT_KEYS:
        raise ValueError(f"visual_limits must declare {sorted(LIMIT_KEYS)} with optional single_channel_side")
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
    return value | {"grammar_constraints": [rule.strip() for rule in clauses]}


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
