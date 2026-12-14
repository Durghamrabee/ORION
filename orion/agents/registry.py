"""Fixed model profiles: model selection is explicit, no cloud fallback."""
from dataclasses import dataclass,asdict
from types import MappingProxyType


@dataclass(frozen=True)
class Profile:
    id: str
    model: str
    description: str
    instruction: str


PROFILES=MappingProxyType({
    "general":Profile("general","qwen3.5:4b","General assistance",
        "Answer clearly in the user's language. Identify assumptions and uncertainty."),
    "coding":Profile("coding","qwen2.5-coder:7b","Coding and code review",
        "Explain code, identify edge cases and propose tests. Do not claim that code was executed."),
    "engineering":Profile("engineering","deepseek-r1:8b","Engineering analysis",
        "State assumptions, equations, SI units and dimensional checks. Distinguish ideal models from physical systems. Do not claim that calculations or simulations were verified."),
})


def catalog():
    return [{k:v for k,v in asdict(profile).items() if k!="instruction"}
            for profile in PROFILES.values()]
