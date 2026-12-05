from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from ..claims.normalize import CsvFormatError
from ..claims.related_import import import_activities_csv
from ..claims.schemas import ActivityOut, ActivityUpdate, ImportResult
from ..claims.service import activity_out
from ..database import get_db
from ..models import Activity, User
from ..security import get_current_user
from ..uploads import read_csv_upload

router = APIRouter(prefix="/api/activities", tags=["activities"], dependencies=[Depends(get_current_user)])


@router.put("/import", response_model=ImportResult)
async def import_activities(file: UploadFile, db: Session = Depends(get_db)):
    """Upload activities CSV. Rows attach to existing claims; re-uploading the same file adds nothing."""
    text = await read_csv_upload(file)
    try:
        result = import_activities_csv(db, text)
        db.commit()
    except CsvFormatError as e:
        db.rollback()
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(e)) from None
    return result


@router.patch("/{activity_id}", response_model=ActivityOut)
def correct_activity(
    activity_id: int,
    data: ActivityUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Correct an entry. Analysts may only correct entries they logged themselves."""
    activity = db.get(Activity, activity_id)
    if activity is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Activity not found")
    if activity.user_id is None or activity.user_id != user.id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "You can only correct activities you logged")

    changes = data.model_dump(exclude_unset=True, exclude_none=True)
    changed = False
    for field, value in changes.items():
        stored = value.value if hasattr(value, "value") else value
        if getattr(activity, field) != stored:
            setattr(activity, field, stored)
            changed = True
    if changed:
        activity.edited_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(activity)
    return activity_out(activity, user)
