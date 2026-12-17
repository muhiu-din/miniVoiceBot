from pydantic import (
    BaseModel,
    Field,
    ConfigDict
)


class KnowledgeFact(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True
    )

    category: str = Field(
        min_length=1,
        max_length=100
    )

    subject: str = Field(
        min_length=1,
        max_length=200
    )

    attribute: str = Field(
        min_length=1,
        max_length=200
    )

    value: str | list[str]

    text: str = Field(
        min_length=1,
        max_length=2000
    )

    evidence: str = Field(
        min_length=1,
        max_length=2000
    )


class ExtractionResult(BaseModel):

    model_config = ConfigDict(
        extra="forbid"
    )

    facts: list[KnowledgeFact] = Field(
        max_length=100
    )