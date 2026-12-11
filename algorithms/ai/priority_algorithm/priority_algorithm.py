import time
from typing import cast, Dict, List, Tuple

from algorithms.ai.interfaces.algorithm import Algorithm
from algorithms.ai.interfaces.algorithm_config import (
    PriorityAlgorithmConfig,
    PriorityAlgorithmStartType,
)
from algorithms.ai.interfaces.algorithm_options import (
    PriorityAlgorithmOptions,
    WeightAlgorithmOptions,
    RandomAlgorithmOptions,
)
from algorithms.ai.priority_algorithm.custom_dataclasses import (
    PriorityTeamSet,
    PriorityTeam,
)
from algorithms.ai.priority_algorithm.priority.interfaces import Priority
from algorithms.ai.priority_algorithm.priority.priority import (
    DiversityPriority,
    ProjectPreferencePriority,
    RequirementPriority,
    SocialPreferencePriority,
)
from algorithms.ai.random_algorithm.random_algorithm import RandomAlgorithm
from algorithms.ai.utils import save_students_to_team
from algorithms.ai.weight_algorithm.weight_algorithm import WeightAlgorithm
from algorithms.dataclasses.enums import (
    DiversifyType,
    PreferenceDirection,
    Relationship,
)
from algorithms.dataclasses.student import Student
from algorithms.dataclasses.team import Team
from algorithms.dataclasses.team_set import TeamSet


class PriorityAlgorithm(Algorithm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.algorithm_options: PriorityAlgorithmOptions = cast(
            PriorityAlgorithmOptions, self.algorithm_options
        )
        if self.algorithm_config:
            self.algorithm_config: PriorityAlgorithmConfig = cast(
                PriorityAlgorithmConfig, self.algorithm_config
            )
        else:
            self.algorithm_config = PriorityAlgorithmConfig()

        self.student_dict: Dict[int, Student] = {}
        self.weighted_priorities: List[Tuple[float, Priority]] = []

    def generate_initial_team_set(
        self,
        students: List[Student],
    ) -> PriorityTeamSet:
        if self.algorithm_config.START_TYPE == PriorityAlgorithmStartType.RANDOM:
            team_set = RandomAlgorithm(
                algorithm_options=RandomAlgorithmOptions(),
                team_generation_options=self.team_generation_options,
            ).generate(students)
        elif self.algorithm_config.START_TYPE == PriorityAlgorithmStartType.WEIGHT:
            team_set = WeightAlgorithm(
                algorithm_options=weight_options_from_priority_options(
                    self.algorithm_options
                ),
                team_generation_options=self.team_generation_options,
            ).generate(students)
        else:
            # This shouldn't trigger unless user intentionally sets it to None because the config has a default value set
            raise ValueError("Priority algorithm start type must be set")

        return PriorityTeamSet(
            priority_teams=[
                PriorityTeam(
                    team_shell=team.to_shell(),
                    student_ids=[s.id for s in team.students],
                )
                for team in team_set.teams
            ]
        )

    def generate(self, students: List[Student]) -> TeamSet:
        self.student_dict = create_student_dict(students)
        self.weighted_priorities = weighted_priorities_from_weights(
            self.algorithm_options, students
        )

        start_time = time.time()
        iteration = 0
        team_sets = [self.generate_initial_team_set(students)]

        while (
            time.time() - start_time < self.algorithm_config.MAX_TIME
            and iteration < self.algorithm_config.MAX_ITERATE
        ):
            new_team_sets: List[PriorityTeamSet] = []
            for team_set in team_sets:
                new_team_sets += self.mutate(team_set)
            team_sets = new_team_sets + team_sets
            team_sets = sorted(team_sets, key=self._sort_key, reverse=True)
            team_sets = team_sets[: self.algorithm_config.MAX_KEEP]
            iteration += 1

        # the first team set is the "best" one
        return self._unpack_priority_team_set(team_sets[0])

    def _sort_key(self, team_set: PriorityTeamSet) -> Tuple[float, float]:
        """
        The priorities decide first. Between team sets with the same priority score, the
        weights of the options decide (e.g. preference_weight). Without this, a variant
        that is worse for the weights but equal for the priorities replaces the better
        one, so e.g. fulfilled project preferences get lost again during the search.
        """
        return (
            team_set.calculate_score(
                self.algorithm_options.priorities, self.student_dict
            ),
            team_set.calculate_tiebreak_score(
                self.weighted_priorities, self.student_dict
            ),
        )

    def _unpack_priority_team_set(self, priority_team_set: PriorityTeamSet) -> TeamSet:
        teams: List[Team] = []

        # students will be assigned a .team from the generate_initial_teams(), this must be removed
        for student in self.student_dict.values():
            student.team = None

        for priority_team in priority_team_set.priority_teams:
            students = [
                self.student_dict[student_id]
                for student_id in priority_team.student_ids
            ]
            team = Team.from_shell(priority_team.team_shell)
            save_students_to_team(team, students)
            teams.append(team)

        return TeamSet(teams=teams)

    def mutate(
        self,
        team_set: PriorityTeamSet,
    ) -> List[PriorityTeamSet]:
        return [
            mutated_set
            for mutation in self.algorithm_config.MUTATIONS
            for mutated_set in mutation.mutate(
                team_set,
                self.algorithm_options.priorities,
                self.student_dict,
                self.team_generation_options,
            )
        ]


def create_student_dict(students: List[Student]) -> Dict[int, Student]:
    student_dict = {}
    for student in students:
        student_dict[student.id] = student
    return student_dict


def weight_options_from_priority_options(
    options: PriorityAlgorithmOptions,
) -> WeightAlgorithmOptions:
    return WeightAlgorithmOptions(
        requirement_weight=options.requirement_weight,
        social_weight=options.social_weight,
        diversity_weight=options.diversity_weight,
        preference_weight=options.preference_weight,
        max_project_preferences=options.max_project_preferences,
        friend_behaviour=options.friend_behaviour,
        enemy_behaviour=options.enemy_behaviour,
        attributes_to_diversify=options.attributes_to_diversify,
        attributes_to_concentrate=options.attributes_to_concentrate,
    )


def weighted_priorities_from_weights(
    options: PriorityAlgorithmOptions, students: List[Student]
) -> List[Tuple[float, Priority]]:
    """
    Translates the weights of the options into priorities that measure the same goals,
    each paired with its weight. They are only used to break ties between team sets with
    the same priority score, so the priorities always stay more important.
    A weight of 0 (the default) adds nothing.
    """
    weighted_priorities: List[Tuple[float, Priority]] = []

    if options.preference_weight and options.max_project_preferences:
        weighted_priorities.append(
            (
                options.preference_weight,
                ProjectPreferencePriority(
                    direction=PreferenceDirection.INCLUDE,
                    max_project_preferences=options.max_project_preferences,
                ),
            )
        )

    if options.requirement_weight:
        weighted_priorities.append((options.requirement_weight, RequirementPriority()))

    if options.social_weight:
        max_num_friends = _max_relationship_count(students, Relationship.FRIEND)
        max_num_enemies = _max_relationship_count(students, Relationship.ENEMY)
        if max_num_friends or max_num_enemies:
            weighted_priorities.append(
                (
                    options.social_weight,
                    SocialPreferencePriority(
                        max_num_friends=max_num_friends,
                        max_num_enemies=max_num_enemies,
                    ),
                )
            )

    if options.diversity_weight:
        for attribute_id in options.attributes_to_diversify:
            weighted_priorities.append(
                (
                    options.diversity_weight,
                    DiversityPriority(
                        attribute_id=attribute_id, strategy=DiversifyType.DIVERSIFY
                    ),
                )
            )
        for attribute_id in options.attributes_to_concentrate:
            max_num_choices = max(
                [len(s.attributes.get(attribute_id, [])) for s in students] or [0]
            )
            weighted_priorities.append(
                (
                    options.diversity_weight,
                    DiversityPriority(
                        attribute_id=attribute_id,
                        strategy=DiversifyType.CONCENTRATE,
                        max_num_choices=max(max_num_choices, 1),
                    ),
                )
            )

    return weighted_priorities


def _max_relationship_count(students: List[Student], relationship: Relationship) -> int:
    return max(
        [
            sum(1 for r in student.relationships.values() if r == relationship)
            for student in students
        ]
        or [0]
    )
