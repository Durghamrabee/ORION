"""Local-first supervisor for RPC planning. Models propose, never execute."""
from .cognition import CognitiveEngine
from .gateway import ModelPlanner, MODEL_NAME
from .planning import Orchestrator


class RoutedPlanner:
    def __init__(self, core, local_model=None, *, model_factory=ModelPlanner):
        if local_model is not None and (not isinstance(local_model,str)
                or not MODEL_NAME.fullmatch(local_model)):
            raise ValueError("Invalid local model name")
        self.rules=Orchestrator()
        self.model=None
        self.route="rules"
        if local_model is not None:
            # Policy-filtered catalog only. No DB contents or secrets are sent.
            self.model=model_factory("ollama",local_model,CognitiveEngine(core).available_tools())

    def propose(self,text):
        self.route="rules"
        proposal=self.rules.propose(text)
        if proposal is not None:
            return proposal
        if self.model is None:
            return None
        self.route="ollama"
        return self.model.propose(text)
