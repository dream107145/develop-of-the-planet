from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Header, Request
from pydantic import BaseModel, Field

from app.api.auth import CurrentUser
from app.domain.rules import LOT, PPM
from app.services import autopilot, claims, commands, dashboard, management, trade

router = APIRouter()
Key = Annotated[str, Header(alias="Idempotency-Key", min_length=8, max_length=100)]
Money = Annotated[int, Field(ge=0, le=10**15)]
Lots = Annotated[float, Field(gt=0, le=100_000)]
Percent = Annotated[float, Field(ge=0, le=100)]
Name = Annotated[str, Field(max_length=50)]


class Flag(BaseModel):
    pattern: Literal[claims.PATTERNS]
    colors: list[str] = Field(min_length=3, max_length=3)
    emblem: Literal[claims.EMBLEMS]


class Claim(BaseModel):
    country_name: str = Field(max_length=100)
    capital_name: str = Field(max_length=100)
    flag: Flag
    focus: Literal[claims.FOCUSES]


@router.post("/planets/{planet_id}/charters/{slot}/claim", status_code=201)
async def claim(
    planet_id: UUID,
    slot: int,
    body: Claim,
    user: CurrentUser,
    request: Request,
    idempotency_key: Key,
) -> dict:
    async with request.app.state.pool.acquire() as conn:
        country = await claims.claim(
            conn,
            user.id,
            planet_id,
            slot,
            idempotency_key,
            body.country_name,
            body.capital_name,
            body.flag.model_dump(),
            body.focus,
        )
        return await dashboard.dashboard(conn, user.id, country)


@router.get("/me/countries")
async def my_countries(user: CurrentUser, request: Request) -> dict:
    async with request.app.state.pool.acquire() as conn:
        return {"countries": await dashboard.my_countries(conn, user.id)}


@router.get("/countries/{country_id}/dashboard")
async def country_dashboard(country_id: UUID, user: CurrentUser, request: Request) -> dict:
    async with request.app.state.pool.acquire() as conn:
        return await dashboard.dashboard(conn, user.id, country_id)


@router.get("/countries/{country_id}/management")
async def country_management(country_id: UUID, user: CurrentUser, request: Request) -> dict:
    """Everything a president can act on: buildings, projects, stock, reserve, policies and credit."""
    async with request.app.state.pool.acquire() as conn:
        return await management.management(conn, user.id, country_id)


@router.get("/countries/{country_id}/ledger")
async def country_ledger(country_id: UUID, user: CurrentUser, request: Request) -> dict:
    async with request.app.state.pool.acquire() as conn:
        return await management.ledger(conn, user.id, country_id)


class Construction(BaseModel):
    type: Name
    from_level: Annotated[int, Field(ge=-1, le=1)] = -1  # -1 is a new building; 0 and 1 upgrade it
    plot: Annotated[int, Field(ge=0, le=9999)] | None = None  # None leaves the choice to the server


class Project(Construction):
    max_price_minor: Money


class Town(BaseModel):
    x: Annotated[int, Field(ge=0, le=10**6)]
    y: Annotated[int, Field(ge=0, le=10**6)]


class ConfirmedTown(Town):
    max_price_minor: Money


class Purchase(BaseModel):
    resource: Name
    lots: Lots
    payer: Literal["companies", "treasury"] = "companies"
    credit: bool = False

    def args(self) -> dict:
        actor = {"companies": "firm", "treasury": "gov"}[self.payer]
        return {"res": self.resource, "qty": round(self.lots * LOT), "actor": actor, "credit": self.credit}


class ConfirmedPurchase(Purchase):
    max_total_minor: Money


class Order(BaseModel):
    resource: Name
    side: Literal["buy", "sell"]
    lots: Lots
    price_minor: Annotated[int, Field(gt=0, le=10**12)]  # the highest to pay or the lowest to accept, per lot
    payer: Literal["companies", "treasury"] = "companies"
    credit: bool = False
    hours: Annotated[int, Field(ge=1, le=168)] = 24

    def wish(self) -> dict:
        return {
            "res": self.resource,
            "side": self.side,
            "qty": round(self.lots * LOT),
            "price": self.price_minor,
            "actor": "gov" if self.payer == "treasury" and self.side == "buy" else "firm",
            "hours": self.hours,
            "credit": self.credit,
        }


class ConfirmedOrder(Order):
    max_total_minor: Money = 0  # the money set aside for a purchase, with fee and transport

    def args(self) -> dict:
        wish = self.wish()
        return wish | {"max_total": self.max_total_minor} if self.side == "buy" else wish


class Share(BaseModel):
    percent: Percent


async def _do(request: Request, user, country_id: UUID, key: str, command: str, args: dict, price=None):
    """Run one command and answer with the new state of the country."""
    async with request.app.state.pool.acquire() as conn:
        result = await commands.execute(conn, user.id, country_id, key, command, args, price)
        return {"result": result, "management": await management.management(conn, user.id, country_id)}


@router.post("/countries/{country_id}/construction/preview")
async def preview_project(country_id: UUID, body: Construction, user: CurrentUser, request: Request) -> dict:
    async with request.app.state.pool.acquire() as conn:
        return await commands.preview_project(
            conn, user.id, country_id, body.type, body.from_level, body.plot
        )


@router.post("/countries/{country_id}/projects", status_code=201)
async def start_project(
    country_id: UUID, body: Project, user: CurrentUser, request: Request, key: Key
) -> dict:
    args = {"type": body.type, "plot": body.plot} | (
        {"level": body.from_level} if body.from_level >= 0 else {}
    )
    command = "upgrade" if body.from_level >= 0 else "build"
    return await _do(request, user, country_id, key, command, args, body.max_price_minor)


@router.post("/countries/{country_id}/towns/preview")
async def preview_town(country_id: UUID, body: Town, user: CurrentUser, request: Request) -> dict:
    async with request.app.state.pool.acquire() as conn:
        return await commands.preview_town(conn, user.id, country_id, body.x, body.y)


@router.post("/countries/{country_id}/towns", status_code=201)
async def found_town(
    country_id: UUID, body: ConfirmedTown, user: CurrentUser, request: Request, key: Key
) -> dict:
    async with request.app.state.pool.acquire() as conn:
        result = await commands.found_town(
            conn, user.id, country_id, key, body.x, body.y, body.max_price_minor
        )
        return {"result": result, "management": await management.management(conn, user.id, country_id)}


@router.post("/countries/{country_id}/projects/{project_id}/cancel")
async def cancel_project(
    country_id: UUID, project_id: int, user: CurrentUser, request: Request, key: Key
) -> dict:
    return await _do(request, user, country_id, key, "cancel_project", {"project": project_id})


@router.put("/countries/{country_id}/staffing/{building}")
async def set_staffing(
    country_id: UUID, building: Name, body: Share, user: CurrentUser, request: Request, key: Key
) -> dict:
    target = round(body.percent * PPM / 100)
    return await _do(request, user, country_id, key, "staffing", {"type": building, "target": target})


@router.post("/countries/{country_id}/policies/income_tax/preview")
async def preview_income_tax(country_id: UUID, body: Share, user: CurrentUser, request: Request) -> dict:
    async with request.app.state.pool.acquire() as conn:
        return await commands.preview_tax(conn, user.id, country_id, round(body.percent * PPM / 100))


@router.put("/countries/{country_id}/policies/income_tax")
async def set_income_tax(
    country_id: UUID, body: Share, user: CurrentUser, request: Request, key: Key
) -> dict:
    return await _do(request, user, country_id, key, "income_tax", {"rate": round(body.percent * PPM / 100)})


@router.post("/countries/{country_id}/purchases/preview")
async def preview_purchase(country_id: UUID, body: Purchase, user: CurrentUser, request: Request) -> dict:
    async with request.app.state.pool.acquire() as conn:
        return await commands.preview_purchase(conn, user.id, country_id, **body.args())


@router.post("/countries/{country_id}/purchases", status_code=201)
async def purchase(
    country_id: UUID, body: ConfirmedPurchase, user: CurrentUser, request: Request, key: Key
) -> dict:
    return await _do(request, user, country_id, key, "purchase", body.args(), body.max_total_minor)


@router.get("/countries/{country_id}/trade")
async def country_trade(country_id: UUID, user: CurrentUser, request: Request) -> dict:
    """Prices, order books, own orders and shipments."""
    async with request.app.state.pool.acquire() as conn:
        return await trade.trade(conn, user.id, country_id)


@router.post("/countries/{country_id}/orders/preview")
async def preview_order(country_id: UUID, body: Order, user: CurrentUser, request: Request) -> dict:
    async with request.app.state.pool.acquire() as conn:
        return await trade.preview_order(conn, user.id, country_id, **body.wish())


@router.post("/countries/{country_id}/orders", status_code=201)
async def place_order(
    country_id: UUID, body: ConfirmedOrder, user: CurrentUser, request: Request, key: Key
) -> dict:
    return await _do(request, user, country_id, key, "order", body.args())


@router.post("/countries/{country_id}/orders/{order_id}/cancel")
async def cancel_order(
    country_id: UUID, order_id: int, user: CurrentUser, request: Request, key: Key
) -> dict:
    return await _do(request, user, country_id, key, "cancel_order", {"order": order_id})


class Contract(BaseModel):
    partner_slot: Annotated[int, Field(ge=0, le=9999)]
    side: Literal["buy", "sell"]
    resource: Name
    lots: Lots  # per day
    price_minor: Annotated[int, Field(gt=0, le=10**12)]
    days: Annotated[int, Field(ge=1, le=365)]
    payer: Literal["companies", "treasury"] = "companies"

    def terms(self) -> dict:
        return {
            "side": self.side,
            "res": self.resource,
            "qty": round(self.lots * LOT),
            "price": self.price_minor,
            "days": self.days,
            "actor": "gov" if self.payer == "treasury" and self.side == "buy" else "firm",
        }


class Answer(BaseModel):
    payer: Literal["companies", "treasury"] = "companies"


@router.post("/countries/{country_id}/contracts/preview")
async def preview_contract(country_id: UUID, body: Contract, user: CurrentUser, request: Request) -> dict:
    async with request.app.state.pool.acquire() as conn:
        args = await trade.contract_args(conn, user.id, country_id, body.partner_slot, body.terms())
        return await trade.preview_contract(conn, user.id, country_id, args)


@router.post("/countries/{country_id}/contracts", status_code=201)
async def offer_contract(
    country_id: UUID, body: Contract, user: CurrentUser, request: Request, key: Key
) -> dict:
    async with request.app.state.pool.acquire() as conn:
        args = await trade.contract_args(conn, user.id, country_id, body.partner_slot, body.terms())
    return await _do(request, user, country_id, key, "contract_offer", args)


@router.post("/countries/{country_id}/contracts/{contract_id}/accept")
async def accept_contract(
    country_id: UUID, contract_id: int, body: Answer, user: CurrentUser, request: Request, key: Key
) -> dict:
    args = {"contract": contract_id, "actor": "gov" if body.payer == "treasury" else "firm"}
    return await _do(request, user, country_id, key, "contract_accept", args)


@router.post("/countries/{country_id}/contracts/{contract_id}/end")
async def end_contract(
    country_id: UUID, contract_id: int, user: CurrentUser, request: Request, key: Key
) -> dict:
    """Withdraw or decline an offer, or leave a running contract early."""
    return await _do(request, user, country_id, key, "contract_end", {"contract": contract_id})


class AutopilotRule(BaseModel):
    kind: Literal["buy", "sell"]
    resource: Name
    price_minor: Annotated[int, Field(gt=0, le=10**12)]  # the highest to pay or the lowest to accept, per lot
    low_lots: Annotated[float, Field(ge=0, le=100_000)]  # buy below this, or always keep this
    high_lots: Annotated[float, Field(ge=0, le=100_000)] = 0
    cap_minor: Money = 0
    payer: Literal["companies", "treasury"] = "companies"
    reserve: bool = False


class PlannedProject(BaseModel):
    type: Name
    from_level: Annotated[int, Field(ge=-1, le=1)] = -1
    max_price_minor: Money


class Autopilot(BaseModel):
    on: bool
    rules: Annotated[list[AutopilotRule], Field(max_length=50)] = []
    pause_without_materials: bool = False
    plan: Annotated[list[PlannedProject], Field(max_length=50)] = []
    plan_cap_minor: Money = 0


@router.get("/countries/{country_id}/autopilot")
async def get_autopilot(country_id: UUID, user: CurrentUser, request: Request) -> dict:
    async with request.app.state.pool.acquire() as conn:
        return await autopilot.view(conn, user.id, country_id)


@router.put("/countries/{country_id}/autopilot")
async def set_autopilot(
    country_id: UUID, body: Autopilot, user: CurrentUser, request: Request, key: Key
) -> dict:
    """Replaces all settings. Switching on gives permission for the next seven days."""
    args = autopilot.args(*body.model_dump().values())
    return await _do(request, user, country_id, key, "autopilot", args)
