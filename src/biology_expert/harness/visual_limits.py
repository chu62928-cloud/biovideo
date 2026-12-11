"""Shared, machine-readable bounds for visual promises made by a primitive."""

COUNT_KEYS = ("max_reference_colors", "max_output_colors", "max_managed_labels")
FLAG_KEYS = (
    "supports_extra_sprites", "supports_direction_arrows", "supports_independent_object_translation",
)
LIMIT_KEYS = frozenset((*COUNT_KEYS, *FLAG_KEYS, "grammar_constraints"))


def visual_limits(reference_colors, output_colors, labels, *, extras=False, arrows=False, translation=False, grammar=()):
    return dict(max_reference_colors=reference_colors, max_output_colors=output_colors,
                max_managed_labels=labels, supports_extra_sprites=extras, supports_direction_arrows=arrows,
                supports_independent_object_translation=translation, grammar_constraints=list(grammar))


def legacy_visual_limits(managed_labels=5):
    return visual_limits(1, 1, managed_labels, grammar=[
        "Legacy declaration: use only the named base geometry and motion demonstrated by this primitive; do not promise extra controls."
    ])


def validate_visual_limits(value):
    if not isinstance(value, dict) or value.keys() != LIMIT_KEYS:
        raise ValueError(f"visual_limits must declare exactly {sorted(LIMIT_KEYS)}")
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
