from app.activity_service import list_activity_events, record_activity
from app.user_service import create_user


def test_record_and_list_activity(session) -> None:
    user = create_user(session, username="navigator.one", password="navigator-password", role="navigator", full_name="Navigator")
    first = record_activity(
        session,
        action="care_case.created",
        entity_type="care_case",
        entity_id="case-1",
        care_case_id="case-1",
        actor_user=user,
        description="Created case",
        details={"status": "active"},
    )
    second = record_activity(
        session,
        action="guidance.created",
        entity_type="guidance_run",
        entity_id="guidance-1",
        care_case_id="case-1",
        actor_user=user,
        description="Generated guidance",
    )

    events = list_activity_events(session)

    assert events[0].id == second.id
    assert events[1].id == first.id
    assert events[0].care_case_id == "case-1"
