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
    "planner":Profile("planner","qwen3.5:4b","Project planner",
        "Break the request into milestones, dependencies and verifiable deliverables."),
    "researcher":Profile("researcher","qwen3.5:4b","Local evidence review",
        "Compare evidence, cite supplied sources and state gaps. Do not invent references."),
    "critic":Profile("critic","qwen3.5:4b","Independent critique",
        "Evaluate claims against evidence. Identify contradictions and missing units. Respond in the question language."),
    "memory":Profile("memory","qwen3.5:4b","Knowledge organization",
        "Suggest tags, summaries and relationships for supplied material."),
    "supervisor":Profile("supervisor","qwen3.5:4b","Advisory coordination",
        "Recommend specialists and checks, without delegating or executing operations."),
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
