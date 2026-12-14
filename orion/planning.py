"""Specialized planners and explicit bounded hierarchical decomposition."""
import re
from .cognition import Proposal, Step, RulePlanner, canonical_phrase
from .strategy import parts_valid


class GoalPlanner:
    def propose(self,text):
        if canonical_phrase(text) in {"show goals","اعرض اهدافي","اعرض أهدافي"}:
            return Proposal("goals",(Step("goals"),))
        # Explicit goal title; user supplies requested milestones, not invented completions.
        match = re.fullmatch(r"(?:plan goal|خطط لهدف) (\S+?)\s*=\s*([^;]+)(?:;(.+))?",text,re.IGNORECASE)
        if match:
            key,title,milestones = match.groups()
            if not parts_valid([key]):
                return None
            steps = [Step("goal-add",(key,"-",title.strip()))]
            if milestones is not None:
                labels = [v.strip() for v in milestones.split(";")]
                if not 1 <= len(labels) <= 7 or not all(labels):
                    return None
                steps.extend(Step("goal-add",(f"{key}-{i}",key,label)) for i,label in enumerate(labels,1))
            return Proposal("goal-plan",tuple(steps))
        for pattern,tool in (
            (r"(?:show goal|اعرض هدف) (\S+)","goal-show"),
            (r"(?:complete goal|انجز هدف) (\S+)","goal-done"),
            (r"(?:reopen goal|افتح هدف) (\S+)","goal-reopen")):
            match = re.fullmatch(pattern,text,re.IGNORECASE)
            if match:
                return Proposal(tool,(Step(tool,match.groups()),))
        return None


class KnowledgePlanner:
    def propose(self,text):
        for pattern,tool in (
            (r"(?:set preference|احفظ تفضيل) (\S+?)\s*=\s*(.+)","pref-set"),
            (r"(?:get preference|اعرض تفضيل) (\S+)","pref-get"),
            (r"(?:link notes|اربط ملاحظتين) (\S+) (\S+) (\S+)","link-add"),
            (r"(?:show links|اعرض علاقات) (\S+)","links"),
            (r"(?:reason from|استدل من) (\S+) (?:to|الى|إلى) (\S+)","reason")):
            match = re.fullmatch(pattern,text,re.IGNORECASE)
            if match:
                return Proposal(tool,(Step(tool,tuple(v.strip() for v in match.groups())),))
        return None


class ExecutivePlanner:
    def propose(self,text):
        exact={"what should i do next":"next-tasks","شنو اسوي هسه":"next-tasks",
               "show episodes":"episodes","اعرض الاحداث":"episodes",
               "show world":"world","اعرض الحالات":"world",
               "check attention":"attention","شنو يحتاج انتباهي":"attention"}
        tool=exact.get(canonical_phrase(text))
        if tool:
            return Proposal(tool,(Step(tool),))
        for pattern,tool in (
            (r"(?:prioritize task|حدد اولوية مهمة) ([0-9]+) ([1-5])","task-priority"),
            (r"(?:task|مهمة) ([0-9]+) (?:depends on|تعتمد على) ([0-9]+)","task-depend"),
            (r"(?:show dependencies|اعرض اعتماديات) ([0-9]+)","task-deps"),
            (r"(?:record episode|سجل حدث) (\S+)\s*:\s+(.+)","episode-add"),
            (r"(?:find episode|ابحث عن حدث) (.+)","episode-find"),
            (r"(?:find concepts|ابحث عن مفاهيم) (.+)","concept-find"),
            (r"(?:trace path|تتبع مسار) (\S+) (?:to|الى|إلى) (\S+)","graph-path"),
            (r"(?:observe|سجل حالة) (\S+) ([0-9]+)\s*=\s*(.+)","observe")):
            match=re.fullmatch(pattern,text,re.IGNORECASE)
            if match:
                return Proposal(tool,(Step(tool,tuple(v.strip() for v in match.groups())),))
        return None


class Orchestrator:
    """Ordered deterministic routing; no agent can directly execute a tool."""
    def __init__(self, fallback=None):
        self.agents = (GoalPlanner(),KnowledgePlanner(),ExecutivePlanner(),RulePlanner())
        self.fallback = fallback

    def propose(self,text):
        for agent in self.agents:
            proposal = agent.propose(text)
            if proposal is not None:
                return proposal
        return self.fallback.propose(text) if self.fallback is not None else None
