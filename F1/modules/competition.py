# modules/competition.py


from __future__ import annotations

from typing import TypedDict, AbstractSet


# ==================================================
# COMPETITION ANALYSIS
# ==================================================

class CompetitionAnalysis(TypedDict):
    common: set[str]
    exclusive: set[str]
    competition_only: set[str]


# ==================================================
# TIRE COMPETITION ANALYTICS
# ==================================================

def analytics(
    my_tires: AbstractSet[str],
    competition_tires: AbstractSet[str],
) -> CompetitionAnalysis:
    """
    Compare tire compounds used by our team
    and competing teams.

    Returns:
        common:
            Tire compounds used by both teams.

        exclusive:
            Tire compounds used only by our team.

        competition_only:
            Tire compounds used only by competitors.
    """

    return {
        "common": set(
            my_tires & competition_tires
        ),

        "exclusive": set(
            my_tires - competition_tires
        ),

        "competition_only": set(
            competition_tires - my_tires
        ),
    }


