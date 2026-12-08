import sqlite3

from fastapi import APIRouter, Depends, HTTPException, status

from ..claims.schemas import ActivityOut, ActivityUpdate
from ..claims.service import activity_out
from ..database import get_db, utcnow
from ..models import Activity, User
from ..security import get_current_user

router = APIRouter(prefix="/api/activities", tags=["activities"], dependencies=[Depends(get_current_user)])


@router.patch("/{activity_id}", response_model=ActivityOut)
def correct_activity(
    activity_id: int,
    data: ActivityUpdate,
    db: sqlite3.Connection = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Correct an entry. Analysts may only correct entries they logged themselves."""
    row = db.execute("SELECT * FROM activities WHERE id = ?", (activity_id,)).fetchone()
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Activity not found")
    activity = Activity(**row)
    if activity.user_id is None or activity.user_id != user.id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "You can only correct activities you logged")

    # Fields left out of the request keep their current value.
    new_type = data.type.value if data.type is not None else activity.type
    new_date = data.activity_date if data.activity_date is not None else activity.activity_date
    new_note = data.note if data.note is not None else activity.note
    if (new_type, new_date, new_note) == (activity.type, activity.activity_date, activity.note):
        return activity_out(activity, user)

    row = db.execute(
        "UPDATE activities SET type = ?, activity_date = ?, note = ?, edited_at = ? WHERE id = ? RETURNING *",
        (new_type, new_date, new_note, utcnow(), activity_id),
    ).fetchone()
    db.commit()
    return activity_out(Activity(**row), user)
