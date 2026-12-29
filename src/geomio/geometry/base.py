from abc import ABC, abstractmethod
from pathlib import Path
from typing import ClassVar, Literal

Family = Literal["point", "mesh", "cad", "grid", "field"]


class Geometry(ABC):
    """The concrete type fixes both the family and the representation."""

    geotype: ClassVar[Family]

    @property
    @abstractmethod
    def representation(self) -> str:
        """Name of the concrete representation within this family."""

    def write(self, file_path: str | Path, **options) -> None:
        from ..io import write

        write(self, file_path, **options)

    def visualize(self) -> None:
        from ..visualization import visualize

        visualize(self)
