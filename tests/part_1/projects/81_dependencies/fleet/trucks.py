from fastapi import APIRouter, Depends, Security

from fleet.deps import Db, Paging, Period, RoleChecker, limit_again, limit_low, reason, truck_exists, user

router = APIRouter(prefix="/trucks", dependencies=[Depends(truck_exists)])


@router.get("/{truck}")
def show(truck: int, db: Db, who: str = Depends(user)):
    return truck


@router.get("/{truck}/trips")
def trips(period: Period = Depends(), paging: Paging = Depends(Paging)):
    return []


@router.post("/{truck}/stop", dependencies=[Security(RoleChecker("chief"), scopes=["stop"])])
def stop(why: str = Depends(reason), notify: bool = True):
    return why


@router.get("/{truck}/logs", dependencies=[Depends(limit_low), Depends(limit_again)])
def logs(db1: Db, db2: dict = Depends(Db.__metadata__[0].dependency, use_cache=False)):
    return []
