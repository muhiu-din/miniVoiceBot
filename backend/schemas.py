from pydantic import (
    BaseModel,
    Field,
    ConfigDict
)


class DocumentCreate(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True
    )

    title: str = Field(
        min_length=1,
        max_length=200
    )

    raw_text: str = Field(
        min_length=1,
        max_length=50000
    )


class DocumentUpdate(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True
    )

    title: str | None = Field(
        default=None,
        min_length=1,
        max_length=200
    )

    raw_text: str | None = Field(
        default=None,
        min_length=1,
        max_length=50000
    )