from pydantic import BaseModel


class Chunk(BaseModel):
    """A piece of a specification, small enough to embed and cite."""

    order: int
    section_number: str | None = None
    section_path: list[str]
    text: str
    has_table: bool = False

    @property
    def heading(self) -> str:
        return self.section_path[-1] if self.section_path else "Preamble"

    def with_context(self) -> str:
        """Text prefixed by its section path, used for embedding and prompts."""
        return f"{' > '.join(self.section_path)}\n\n{self.text}"
