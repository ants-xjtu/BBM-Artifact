"""The units dispatched by the two serial platform queues."""

from dataclasses import dataclass
from typing import ClassVar, Literal


@dataclass(frozen=True)
class NS3Task:
    group: str
    workload: str
    methods: tuple[str, ...]
    platform: ClassVar[str] = "ns3"

    @property
    def label(self):
        return f"{self.group}/{self.workload}"


@dataclass(frozen=True)
class FPGATask:
    scope: Literal["fpga", "crosscheck"]
    scenario: str
    method: str
    platform: ClassVar[str] = "fpga"

    @property
    def label(self):
        return f"{self.scope}/{self.scenario}/{self.method}"
