from pydantic import BaseModel, Field, model_validator

ID = r"^[A-Za-z0-9_.\-]{1,32}$"


class CheckIn(BaseModel):
    id: str = Field(pattern=ID)
    ok: bool
    points: int = Field(ge=0, le=1000)
    message: str = Field(default="", max_length=2000)


class ResultIn(BaseModel):
    lab_id: str = Field(pattern=r"^\d{1,2}\.\d{1,2}$")
    score: int = Field(ge=0, le=1000)
    max_score: int = Field(gt=0, le=1000)
    passed: bool
    checks: list[CheckIn] = Field(max_length=100)
    client_version: str = Field(default="", max_length=32)
    hostname: str = Field(default="", max_length=64)

    @model_validator(mode="after")
    def _sums(self):
        if self.score > self.max_score:
            raise ValueError("score больше max_score")
        if sum(c.points for c in self.checks) != self.score:
            raise ValueError("score не равен сумме баллов проверок")
        return self
