"""
Applies the friend/enemy switches (friend_behaviour, enemy_behaviour) from Paper 1.

Every algorithm reads the social information from Student.relationships. Instead of
teaching each algorithm about the switches, the algorithm gets students whose
relationships already reflect them:

    enforce -> the relationship counts as given (friends together, enemies apart)
    invert  -> the relationship counts as its opposite (friends apart, enemies together)
    ignore  -> the relationship does not count at all

The students passed in by the caller are never changed. When a switch is not "enforce",
the algorithm works on copies, and restore_original_students() puts the caller's
students back into the generated teams afterwards.
"""
from typing import Dict, List, Optional

from algorithms.dataclasses.enums import Relationship, RelationshipBehaviour
from algorithms.dataclasses.student import Student
from algorithms.dataclasses.team_set import TeamSet


def apply_behaviour(
    relationship: Relationship,
    friend_behaviour: RelationshipBehaviour,
    enemy_behaviour: RelationshipBehaviour,
) -> Optional[Relationship]:
    """
    Returns the relationship the algorithm should see, or None if it should be dropped.
    """
    if relationship == Relationship.FRIEND:
        behaviour, opposite = friend_behaviour, Relationship.ENEMY
    elif relationship == Relationship.ENEMY:
        behaviour, opposite = enemy_behaviour, Relationship.FRIEND
    else:
        return relationship

    if behaviour == RelationshipBehaviour.INVERT:
        return opposite
    if behaviour == RelationshipBehaviour.IGNORE:
        return None
    return relationship


def apply_relationship_behaviour(
    students: List[Student],
    friend_behaviour: RelationshipBehaviour = RelationshipBehaviour.ENFORCE,
    enemy_behaviour: RelationshipBehaviour = RelationshipBehaviour.ENFORCE,
) -> List[Student]:
    """
    Returns the students as the algorithm should see them.
    With "enforce" for both switches the same list is returned, so nothing changes.
    Otherwise every student is copied with adjusted relationships.
    """
    if (
        friend_behaviour == RelationshipBehaviour.ENFORCE
        and enemy_behaviour == RelationshipBehaviour.ENFORCE
    ):
        return students

    adjusted_students = []
    for student in students:
        relationships: Dict[int, Relationship] = {}
        for other_id, relationship in student.relationships.items():
            adjusted = apply_behaviour(relationship, friend_behaviour, enemy_behaviour)
            if adjusted is not None:
                relationships[other_id] = adjusted
        adjusted_students.append(
            Student(
                _id=student.id,
                name=student.name,
                attributes=student.attributes,
                relationships=relationships,
                project_preferences=student.project_preferences,
            )
        )
    return adjusted_students


def restore_original_students(
    team_set: TeamSet, original_students: List[Student]
) -> TeamSet:
    """
    Replaces the copies made by apply_relationship_behaviour() in the generated teams
    with the original students, so the result contains the relationships as they were sent.
    """
    students_by_id = {student.id: student for student in original_students}
    for team in team_set.teams:
        team.students = [students_by_id[student.id] for student in team.students]
        for student in team.students:
            student.team = team
    return team_set
