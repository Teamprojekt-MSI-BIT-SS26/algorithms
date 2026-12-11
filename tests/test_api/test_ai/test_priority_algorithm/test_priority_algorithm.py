import random
import unittest
from unittest.mock import MagicMock
from typing import List
from unittest.mock import MagicMock

from algorithms.ai.interfaces.algorithm_config import PriorityAlgorithmConfig
from algorithms.ai.interfaces.algorithm_options import PriorityAlgorithmOptions
from algorithms.ai.interfaces.team_generation_options import TeamGenerationOptions
from algorithms.ai.priority_algorithm.custom_dataclasses import (
    PriorityTeamSet,
    PriorityTeam,
)
from algorithms.ai.priority_algorithm.mutations.local_max import LocalMaxMutation
from algorithms.ai.priority_algorithm.mutations.random_swap import RandomSwapMutation
from algorithms.ai.priority_algorithm.priority.priority import (
    DiversityPriority,
    ProjectPreferencePriority,
    RequirementPriority,
    SocialPreferencePriority,
)
from algorithms.ai.priority_algorithm.priority_algorithm import (
    PriorityAlgorithm,
    weighted_priorities_from_weights,
)
from algorithms.dataclasses.enums import PreferenceDirection, Relationship
from algorithms.dataclasses.student import Student
from algorithms.dataclasses.team import TeamShell
from benchmarking.data.simulated_data.mock_student_provider import (
    MockStudentProvider,
    MockStudentProviderSettings,
)


class TestPriorityAlgorithm(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        students = MockStudentProvider(
            settings=MockStudentProviderSettings(
                number_of_students=10,
            )
        ).get()
        cls.team_set = PriorityTeamSet(
            priority_teams=[
                PriorityTeam(
                    team_shell=TeamShell(_id=1),
                    student_ids=[_.id for _ in students[0:5]],
                ),
                PriorityTeam(
                    team_shell=TeamShell(_id=2),
                    student_ids=[_.id for _ in students[5:10]],
                ),
            ]
        )
        cls.students = students
        cls.algorithm_options = PriorityAlgorithmOptions(
            priorities=[],
            max_project_preferences=0,
        )
        cls.team_generation_options = TeamGenerationOptions(
            max_team_size=5,
            min_team_size=4,
            total_teams=2,
            initial_teams=[],
        )

    def test_generate_mutations__calls_mutations_correct_number_of_times(self):
        random_mock = MagicMock(return_value=PriorityTeamSet(priority_teams=[]))
        local_mock = MagicMock(return_value=PriorityTeamSet(priority_teams=[]))
        random_swap = RandomSwapMutation(7)
        random_swap.mutate_one = random_mock
        local_max = LocalMaxMutation(3)
        local_max.mutate_one = local_mock

        algorithm_config = PriorityAlgorithmConfig(
            MAX_SPREAD=10,
            MAX_TIME=100,
            MAX_ITERATE=1,
            MAX_KEEP=3,
            MUTATIONS=[random_swap, local_max],
        )
        algorithm = PriorityAlgorithm(
            algorithm_options=self.algorithm_options,
            team_generation_options=self.team_generation_options,
            algorithm_config=algorithm_config,
        )

        algorithm.mutate(self.team_set)
        self.assertEqual(7, random_swap.mutate_one.call_count)
        self.assertEqual(3, local_max.mutate_one.call_count)

    def test_generate_mutations__returns_correct_number_of_mutated_team_sets(self):
        mutation_set = [
            RandomSwapMutation(7),
            LocalMaxMutation(3),
        ]
        algorithm_config = PriorityAlgorithmConfig(
            MAX_SPREAD=10,
            MAX_TIME=100,
            MAX_ITERATE=1,
            MAX_KEEP=3,
            MUTATIONS=mutation_set,
        )
        algorithm = PriorityAlgorithm(
            algorithm_options=self.algorithm_options,
            team_generation_options=self.team_generation_options,
            algorithm_config=algorithm_config,
        )

        mutated_team_sets = algorithm.mutate(self.team_set)
        self.assertEqual(10, len(mutated_team_sets))

    def test_mutate__returns_correct_type(self):
        mutation_set = [
            RandomSwapMutation(7),
            LocalMaxMutation(3),
        ]
        algorithm_config = PriorityAlgorithmConfig(
            MAX_SPREAD=10,
            MAX_TIME=100,
            MAX_ITERATE=1,
            MAX_KEEP=3,
            MUTATIONS=mutation_set,
        )
        algorithm = PriorityAlgorithm(
            algorithm_options=self.algorithm_options,
            team_generation_options=self.team_generation_options,
            algorithm_config=algorithm_config,
        )
        mutated_team_sets = algorithm.mutate(self.team_set)
        self.assertIsInstance(mutated_team_sets, List)
        self.assertIsInstance(mutated_team_sets[0], PriorityTeamSet)


class TestPriorityAlgorithmWeights(unittest.TestCase):
    """Bug 8: the weights must still count after the initial solution."""

    @classmethod
    def setUpClass(cls) -> None:
        # two students per project, each with that project as their first choice
        cls.students = [
            Student(_id=i, project_preferences=[project_id])
            for i, project_id in enumerate([1, 1, 2, 2, 3, 3], start=1)
        ]
        cls.team_generation_options = TeamGenerationOptions(
            max_team_size=2,
            min_team_size=2,
            total_teams=3,
            initial_teams=[
                TeamShell(_id=project_id, project_id=project_id)
                for project_id in [1, 2, 3]
            ],
        )

    def setUp(self):
        random.seed(1)

    def test_generate__keeps_fulfilled_project_preferences_without_priorities(self):
        # the weight algorithm puts everyone into their first choice; the search must not lose that
        algorithm = PriorityAlgorithm(
            algorithm_options=PriorityAlgorithmOptions(
                priorities=[], max_project_preferences=1, preference_weight=1
            ),
            team_generation_options=self.team_generation_options,
            algorithm_config=PriorityAlgorithmConfig(MAX_ITERATE=200, MAX_TIME=10),
        )

        team_set = algorithm.generate(self.students)

        for team in team_set.teams:
            for student in team.students:
                self.assertEqual([team.project_id], student.project_preferences)

    def test_sort_key__weights_break_ties_between_equal_priority_scores(self):
        algorithm = PriorityAlgorithm(
            algorithm_options=PriorityAlgorithmOptions(
                priorities=[], max_project_preferences=1, preference_weight=1
            ),
            team_generation_options=self.team_generation_options,
        )
        algorithm.student_dict = {s.id: s for s in self.students}
        algorithm.weighted_priorities = weighted_priorities_from_weights(
            algorithm.algorithm_options, self.students
        )
        shells = self.team_generation_options.initial_teams
        good = PriorityTeamSet(
            priority_teams=[
                PriorityTeam(team_shell=shells[0], student_ids=[1, 2]),
                PriorityTeam(team_shell=shells[1], student_ids=[3, 4]),
                PriorityTeam(team_shell=shells[2], student_ids=[5, 6]),
            ]
        )
        bad = PriorityTeamSet(
            priority_teams=[
                PriorityTeam(team_shell=shells[0], student_ids=[3, 5]),
                PriorityTeam(team_shell=shells[1], student_ids=[1, 6]),
                PriorityTeam(team_shell=shells[2], student_ids=[2, 4]),
            ]
        )

        ranked = sorted([bad, good], key=algorithm._sort_key, reverse=True)

        self.assertIs(good, ranked[0])

    def test_sort_key__priorities_stay_more_important_than_weights(self):
        # the priority prefers students outside their chosen project, the weight the opposite
        algorithm = PriorityAlgorithm(
            algorithm_options=PriorityAlgorithmOptions(
                priorities=[
                    ProjectPreferencePriority(
                        direction=PreferenceDirection.EXCLUDE, max_project_preferences=1
                    )
                ],
                max_project_preferences=1,
                preference_weight=100,
            ),
            team_generation_options=self.team_generation_options,
        )
        algorithm.student_dict = {s.id: s for s in self.students}
        algorithm.weighted_priorities = weighted_priorities_from_weights(
            algorithm.algorithm_options, self.students
        )
        shells = self.team_generation_options.initial_teams
        in_chosen_project = PriorityTeamSet(
            priority_teams=[
                PriorityTeam(team_shell=shells[0], student_ids=[1, 2]),
                PriorityTeam(team_shell=shells[1], student_ids=[3, 4]),
                PriorityTeam(team_shell=shells[2], student_ids=[5, 6]),
            ]
        )
        outside_chosen_project = PriorityTeamSet(
            priority_teams=[
                PriorityTeam(team_shell=shells[0], student_ids=[3, 5]),
                PriorityTeam(team_shell=shells[1], student_ids=[1, 6]),
                PriorityTeam(team_shell=shells[2], student_ids=[2, 4]),
            ]
        )

        ranked = sorted(
            [in_chosen_project, outside_chosen_project],
            key=algorithm._sort_key,
            reverse=True,
        )

        self.assertIs(outside_chosen_project, ranked[0])

    def test_weighted_priorities_from_weights__only_weights_above_zero(self):
        students = [
            Student(
                _id=1, attributes={7: [1, 2]}, relationships={2: Relationship.FRIEND}
            ),
            Student(_id=2, attributes={7: [1]}),
        ]
        no_weights = PriorityAlgorithmOptions(priorities=[], max_project_preferences=3)
        all_weights = PriorityAlgorithmOptions(
            priorities=[],
            max_project_preferences=3,
            preference_weight=1,
            requirement_weight=2,
            social_weight=3,
            diversity_weight=4,
            attributes_to_diversify=[5],
            attributes_to_concentrate=[7],
        )

        self.assertEqual([], weighted_priorities_from_weights(no_weights, students))
        weighted = weighted_priorities_from_weights(all_weights, students)
        self.assertEqual(
            [
                (1, ProjectPreferencePriority),
                (2, RequirementPriority),
                (3, SocialPreferencePriority),
                (4, DiversityPriority),
                (4, DiversityPriority),
            ],
            [(weight, type(priority)) for weight, priority in weighted],
        )
        self.assertEqual(2, weighted[4][1].max_num_choices)
