import random
import unittest
from typing import Dict, List, Set

from algorithms.ai.algorithm_runner import AlgorithmRunner
from algorithms.ai.interfaces.algorithm_config import PriorityAlgorithmConfig
from algorithms.ai.interfaces.algorithm_options import (
    PriorityAlgorithmOptions,
    SocialAlgorithmOptions,
)
from algorithms.ai.interfaces.team_generation_options import TeamGenerationOptions
from algorithms.ai.priority_algorithm.priority.priority import (
    SocialPreferencePriority,
)
from algorithms.ai.relationship_behaviour import (
    apply_behaviour,
    apply_relationship_behaviour,
)
from algorithms.dataclasses.enums import (
    AlgorithmType,
    Relationship,
    RelationshipBehaviour,
)
from algorithms.dataclasses.student import Student
from algorithms.dataclasses.team_set import TeamSet

ENFORCE = RelationshipBehaviour.ENFORCE
INVERT = RelationshipBehaviour.INVERT
IGNORE = RelationshipBehaviour.IGNORE


def create_pair_students(relationship: Relationship) -> List[Student]:
    """Students 1+2 and 3+4 have the given relationship with each other (in both directions)."""
    return [
        Student(_id=1, relationships={2: relationship}),
        Student(_id=2, relationships={1: relationship}),
        Student(_id=3, relationships={4: relationship}),
        Student(_id=4, relationships={3: relationship}),
    ]


def team_member_ids(team_set: TeamSet) -> List[Set[int]]:
    return [{student.id for student in team.students} for team in team_set.teams]


class TestApplyBehaviour(unittest.TestCase):
    def test_apply_behaviour__friend(self):
        self.assertEqual(
            Relationship.FRIEND, apply_behaviour(Relationship.FRIEND, ENFORCE, ENFORCE)
        )
        self.assertEqual(
            Relationship.ENEMY, apply_behaviour(Relationship.FRIEND, INVERT, ENFORCE)
        )
        self.assertIsNone(apply_behaviour(Relationship.FRIEND, IGNORE, ENFORCE))

    def test_apply_behaviour__enemy(self):
        self.assertEqual(
            Relationship.ENEMY, apply_behaviour(Relationship.ENEMY, ENFORCE, ENFORCE)
        )
        self.assertEqual(
            Relationship.FRIEND, apply_behaviour(Relationship.ENEMY, ENFORCE, INVERT)
        )
        self.assertIsNone(apply_behaviour(Relationship.ENEMY, ENFORCE, IGNORE))

    def test_apply_behaviour__friend_switch_does_not_change_enemies(self):
        self.assertEqual(
            Relationship.ENEMY, apply_behaviour(Relationship.ENEMY, INVERT, ENFORCE)
        )
        self.assertEqual(
            Relationship.ENEMY, apply_behaviour(Relationship.ENEMY, IGNORE, ENFORCE)
        )

    def test_apply_behaviour__both_inverted_swaps_friends_and_enemies(self):
        self.assertEqual(
            Relationship.ENEMY, apply_behaviour(Relationship.FRIEND, INVERT, INVERT)
        )
        self.assertEqual(
            Relationship.FRIEND, apply_behaviour(Relationship.ENEMY, INVERT, INVERT)
        )


class TestApplyRelationshipBehaviour(unittest.TestCase):
    def test_apply_relationship_behaviour__enforce_returns_same_students(self):
        students = create_pair_students(Relationship.FRIEND)
        self.assertIs(
            students, apply_relationship_behaviour(students, ENFORCE, ENFORCE)
        )

    def test_apply_relationship_behaviour__does_not_change_original_students(self):
        students = create_pair_students(Relationship.FRIEND)

        adjusted = apply_relationship_behaviour(students, INVERT, ENFORCE)

        self.assertEqual({2: Relationship.ENEMY}, adjusted[0].relationships)
        self.assertEqual({2: Relationship.FRIEND}, students[0].relationships)

    def test_apply_relationship_behaviour__ignore_removes_relationships(self):
        students = [
            Student(
                _id=1, relationships={2: Relationship.FRIEND, 3: Relationship.ENEMY}
            )
        ]

        friends_ignored = apply_relationship_behaviour(students, IGNORE, ENFORCE)
        enemies_ignored = apply_relationship_behaviour(students, ENFORCE, IGNORE)

        self.assertEqual({3: Relationship.ENEMY}, friends_ignored[0].relationships)
        self.assertEqual({2: Relationship.FRIEND}, enemies_ignored[0].relationships)


class TestAlgorithmRunnerRelationshipBehaviour(unittest.TestCase):
    """The switches must change the generated teams (Bug 6)."""

    def setUp(self):
        random.seed(1)
        self.team_generation_options = TeamGenerationOptions(
            max_team_size=2, min_team_size=2, total_teams=2, initial_teams=[]
        )

    def run_priority(
        self,
        students: List[Student],
        friend_behaviour: RelationshipBehaviour,
        enemy_behaviour: RelationshipBehaviour,
    ) -> TeamSet:
        options = PriorityAlgorithmOptions(
            priorities=[SocialPreferencePriority(max_num_friends=1, max_num_enemies=1)],
            max_project_preferences=0,
            friend_behaviour=friend_behaviour,
            enemy_behaviour=enemy_behaviour,
        )
        return AlgorithmRunner(
            algorithm_type=AlgorithmType.PRIORITY,
            team_generation_options=self.team_generation_options,
            algorithm_options=options,
            algorithm_config=PriorityAlgorithmConfig(MAX_ITERATE=50, MAX_TIME=10),
        ).generate(students)

    def run_social(
        self,
        students: List[Student],
        friend_behaviour: RelationshipBehaviour,
    ) -> TeamSet:
        options = SocialAlgorithmOptions(
            max_project_preferences=0,
            social_weight=1,
            friend_behaviour=friend_behaviour,
        )
        return AlgorithmRunner(
            algorithm_type=AlgorithmType.SOCIAL,
            team_generation_options=self.team_generation_options,
            algorithm_options=options,
        ).generate(students)

    def assert_pairs_together(self, team_set: TeamSet):
        self.assertCountEqual([{1, 2}, {3, 4}], team_member_ids(team_set))

    def assert_pairs_apart(self, team_set: TeamSet):
        for members in team_member_ids(team_set):
            self.assertNotEqual({1, 2}, members)
            self.assertNotEqual({3, 4}, members)

    def test_generate__friends_enforce_puts_friends_together(self):
        team_set = self.run_priority(
            create_pair_students(Relationship.FRIEND), ENFORCE, ENFORCE
        )
        self.assert_pairs_together(team_set)

    def test_generate__friends_invert_keeps_friends_apart(self):
        team_set = self.run_priority(
            create_pair_students(Relationship.FRIEND), INVERT, ENFORCE
        )
        self.assert_pairs_apart(team_set)

    def test_generate__enemies_enforce_keeps_enemies_apart(self):
        team_set = self.run_priority(
            create_pair_students(Relationship.ENEMY), ENFORCE, ENFORCE
        )
        self.assert_pairs_apart(team_set)

    def test_generate__enemies_invert_puts_enemies_together(self):
        team_set = self.run_priority(
            create_pair_students(Relationship.ENEMY), ENFORCE, INVERT
        )
        self.assert_pairs_together(team_set)

    def test_generate__social_algorithm_respects_switches(self):
        enforced = self.run_social(create_pair_students(Relationship.FRIEND), ENFORCE)
        ignored = self.run_social(create_pair_students(Relationship.FRIEND), IGNORE)
        inverted = self.run_social(create_pair_students(Relationship.FRIEND), INVERT)

        self.assert_pairs_together(enforced)
        # without friendships, the social algorithm has no reason to build these teams
        self.assertNotEqual(team_member_ids(enforced), team_member_ids(ignored))
        self.assert_pairs_apart(inverted)

    def test_generate__result_contains_original_students(self):
        students = create_pair_students(Relationship.FRIEND)
        originals: Dict[int, Student] = {s.id: s for s in students}

        team_set = self.run_priority(students, INVERT, ENFORCE)

        result_students = [s for team in team_set.teams for s in team.students]
        self.assertEqual(4, len(result_students))
        for student in result_students:
            self.assertIs(originals[student.id], student)
            self.assertIsNotNone(student.team)
        # the relationships in the result are the ones that were sent
        self.assertEqual({2: Relationship.FRIEND}, originals[1].relationships)
