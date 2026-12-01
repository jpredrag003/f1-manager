# modules/concurention.py


from __future__ import annotations

from typing import TypedDict, AbstractSet


class CompetitionAnalysis(TypedDict):
    common: set[str]
    exclusive: set[str]
    competition_only: set[str]


def analytics(
    my_tires: AbstractSet[str],
    competition_tires: AbstractSet[str],
) -> CompetitionAnalysis:
    """Compare tire compounds used by our team and competitors."""

    return {
        "common": set(my_tires & competition_tires),
        "exclusive": set(my_tires - competition_tires),
        "competition_only": set(competition_tires - my_tires),
    }

