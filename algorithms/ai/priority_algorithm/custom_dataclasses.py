import copy
from dataclasses import dataclass
from typing import List, Dict, Tuple

from algorithms.ai.priority_algorithm.priority.interfaces import Priority
from algorithms.ai.priority_algorithm.scoring import (
    get_priority_satisfaction_array,
    get_multipliers,
    get_satisfaction_ratio,
)
from algorithms.dataclasses.student import Student
from algorithms.dataclasses.team import TeamShell

"""
These dataclasses are used only in the priority algorithm.
We could simply use the normal Team and TeamSet classes, but then all of their metadata would be deeply cloned.
Because the priority algorithm deals with mutating teams, deep-cloning team sets is a frequent occurrence and these
    classes enable a more lightweight representation of the data actually needed by the priority algorithm
"""


@dataclass
class PriorityTeam:
    # just a reference to the team so team requirements can be found easily without duplicating them
    team_shell: TeamShell
    student_ids: List[int]


@dataclass
class PriorityTeamSet:
    priority_teams: List[PriorityTeam]

    def __post_init__(self):
        self.score = None  # not calculated yet
        self.tiebreak_score = None  # not calculated yet

    def clone(self):
        # TODO: keep an eye on this copying properly
        cloned_priority_teams = copy.deepcopy(self.priority_teams)
        return PriorityTeamSet(priority_teams=cloned_priority_teams)

    def calculate_score(
        self, priorities: List[Priority], student_dict: Dict[int, Student]
    ) -> float:
        if self.score:
            return self.score

        priority_satisfaction_array = get_priority_satisfaction_array(
            self.priority_teams, priorities, student_dict
        )
        multipliers = get_multipliers(priorities)
        score = sum(
            [
                satisfaction * multiplier
                for satisfaction, multiplier in zip(
                    priority_satisfaction_array, multipliers
                )
            ]
        )
        self.score = score
        return self.score

    def calculate_tiebreak_score(
        self,
        weighted_priorities: List[Tuple[float, Priority]],
        student_dict: Dict[int, Student],
    ) -> float:
        """
        Secondary score that decides between team sets with the same score.
        It reflects the weights of the options (e.g. preference_weight), see
        weighted_priorities_from_weights() in priority_algorithm.py.
        """
        if self.tiebreak_score is not None:
            return self.tiebreak_score

        self.tiebreak_score = sum(
            weight * get_satisfaction_ratio(self.priority_teams, priority, student_dict)
            for weight, priority in weighted_priorities
        )
        return self.tiebreak_score
