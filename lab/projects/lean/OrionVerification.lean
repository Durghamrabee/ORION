-- Model-level interlock proof; not a proof of Python, wiring, or hardware.
inductive Phase where
  | aGreen | aYellow | allRedAB | bGreen | bYellow | allRedBA | stopped
  deriving DecidableEq

def aActive : Phase → Bool
  | .aGreen | .aYellow => true
  | _ => false

def bActive : Phase → Bool
  | .bGreen | .bYellow => true
  | _ => false

def next : Phase → Phase
  | .aGreen => .aYellow
  | .aYellow => .allRedAB
  | .allRedAB => .bGreen
  | .bGreen => .bYellow
  | .bYellow => .allRedBA
  | .allRedBA => .aGreen
  | .stopped => .stopped

theorem no_conflicting_outputs (p : Phase) :
    (aActive p && bActive p) = false := by
  cases p <;> rfl

theorem next_preserves_interlock (p : Phase) :
    (aActive (next p) && bActive (next p)) = false :=
  no_conflicting_outputs (next p)

theorem a_yellow_has_clearance : next .aYellow = .allRedAB := rfl
theorem b_yellow_has_clearance : next .bYellow = .allRedBA := rfl
theorem stopped_stays_stopped : next .stopped = .stopped := rfl


namespace Orion

def permits (granted denied : Bool) : Bool := granted && !denied
def restricted (granted requested denied extraDenied : Bool) : Bool :=
  permits (granted && requested) (denied || extraDenied)

theorem deny_wins (g : Bool) : permits g true = false := by
  cases g <;> decide

theorem restriction_never_escalates (g r d e : Bool) :
    restricted g r d e = true → permits g d = true := by
  cases g <;> cases r <;> cases d <;> cases e <;> decide

theorem extra_deny_blocks (g r d : Bool) :
    restricted g r d true = false := by
  cases g <;> cases r <;> cases d <;> decide

inductive Risk where
  | safe | monitor | ask | block
  deriving DecidableEq, Repr

def risk (allowed write sensitive knownRead : Bool) : Risk :=
  if !allowed then .block
  else if write then .ask
  else if sensitive then .monitor
  else if knownRead then .safe
  else .block

theorem denied_tool_blocked (w s r : Bool) : risk false w s r = .block := by
  cases w <;> cases s <;> cases r <;> decide

theorem allowed_write_asks (s r : Bool) : risk true true s r = .ask := by
  cases s <;> cases r <;> decide

theorem unknown_tool_blocked : risk true false false false = .block := rfl

def writeAllowed (policy fingerprint approval requestId : Bool) : Bool :=
  policy && fingerprint && approval && requestId

theorem no_approval_no_write (p f r : Bool) :
    writeAllowed p f false r = false := by
  cases p <;> cases f <;> cases r <;> decide

theorem changed_plan_no_write (p a r : Bool) :
    writeAllowed p false a r = false := by
  cases p <;> cases a <;> cases r <;> decide

theorem no_request_id_no_write (p f a : Bool) :
    writeAllowed p f a false = false := by
  cases p <;> cases f <;> cases a <;> decide

theorem write_requires_policy (f a r : Bool) :
    writeAllowed false f a r = false := by
  cases f <;> cases a <;> cases r <;> decide

inductive JobState where
  | pending | approved | completed | failed | cancelled
  deriving DecidableEq, Repr

def stage : JobState := .pending
def approve (s : JobState) (exactMatch allowed : Bool) : JobState :=
  if s = .pending ∧ exactMatch = true ∧ allowed = true then .approved else s

def runAllowed (s : JobState) (stopped currentPolicy exactMatch inWindow : Bool) : Bool :=
  decide (s = .approved) && !stopped && currentPolicy && exactMatch && inWindow

theorem stage_not_approved : stage ≠ .approved := by decide

theorem pending_cannot_run (s p e w : Bool) :
    runAllowed .pending s p e w = false := by
  cases s <;> cases p <;> cases e <;> cases w <;> decide

theorem stopped_cannot_run (s : JobState) (p e w : Bool) :
    runAllowed s true p e w = false := by
  cases s <;> cases p <;> cases e <;> cases w <;> decide

theorem expired_cannot_run (s : JobState) (stop p e : Bool) :
    runAllowed s stop p e false = false := by
  cases s <;> cases stop <;> cases p <;> cases e <;> decide

theorem denied_cannot_run (s : JobState) (stop e w : Bool) :
    runAllowed s stop false e w = false := by
  cases s <;> cases stop <;> cases e <;> cases w <;> decide

theorem altered_job_cannot_run (s : JobState) (stop p w : Bool) :
    runAllowed s stop p false w = false := by
  cases s <;> cases stop <;> cases p <;> cases w <;> decide

theorem wrong_fingerprint_does_not_approve (p : Bool) :
    approve .pending false p = .pending := by
  cases p <;> decide

theorem terminal_not_reapproved (e p : Bool) :
    approve .completed e p = .completed := by
  cases e <;> cases p <;> decide

def transactionResult (before proposed : Nat) (success : Bool) : Nat :=
  if success then proposed else before

theorem rollback_preserves_state (before proposed : Nat) :
    transactionResult before proposed false = before := rfl

theorem success_commits_proposed (before proposed : Nat) :
    transactionResult before proposed true = proposed := rfl

def receiptResult (before proposed : Nat) (alreadyCommitted : Bool) : Nat :=
  if alreadyCommitted then before else proposed

theorem replay_has_no_new_mutation (before proposed : Nat) :
    receiptResult before proposed true = before := rfl

-- Integer reference formulas; floating-point accuracy needs separate tests.
def buckMilli (vin dutyPermille : Nat) : Nat := vin * dutyPermille / 1000
theorem zero_duty (vin : Nat) : buckMilli vin 0 = 0 := by
  simp [buckMilli]

def nyquist (bandwidth : Nat) : Nat := bandwidth + bandwidth
theorem nyquist_at_least_bandwidth (b : Nat) : b ≤ nyquist b := by
  exact Nat.le_add_right b b

def phaseAt (t g y r : Nat) (enabled : Bool) : Phase :=
  if !enabled then .stopped
  else
    let n := t % (2 * (g + y + r))
    if n < g then .aGreen
    else if n < g+y then .aYellow
    else if n < g+y+r then .allRedAB
    else if n < g+y+r+g then .bGreen
    else if n < g+y+r+g+y then .bYellow
    else .allRedBA

theorem disabled_is_stopped (t g y r : Nat) :
    phaseAt t g y r false = .stopped := rfl

theorem phase_interlock (t g y r : Nat) (enabled : Bool) :
    (aActive (phaseAt t g y r enabled) &&
      bActive (phaseAt t g y r enabled)) = false :=
  no_conflicting_outputs (phaseAt t g y r enabled)

def agentMayExecute (_confirmed : Bool) : Bool := false

theorem model_never_executes (confirmed : Bool) :
    agentMayExecute confirmed = false := rfl

end Orion

#print axioms Orion.restriction_never_escalates
#print axioms Orion.no_approval_no_write
#print axioms Orion.pending_cannot_run
#print axioms Orion.rollback_preserves_state
#print axioms Orion.phase_interlock
#print axioms Orion.model_never_executes


namespace Orion

-- General PLC Boolean block semantics, independent of any application.
def resetLatch (previous set reset : Bool) : Bool :=
  (previous || set) && !reset

def risingEdge (previous current : Bool) : Bool := current && !previous

def timerNext (previous scan preset : Nat) (enabled : Bool) : Nat :=
  if enabled then min (previous + scan) preset else 0

def counterNext (previous preset : Nat) (oldInput input reset : Bool) : Nat :=
  if reset then 0 else min (previous + if risingEdge oldInput input then 1 else 0) preset

theorem latch_reset_dominates (previous set : Bool) :
    resetLatch previous set true = false := by
  cases previous <;> cases set <;> decide

theorem latch_holds_without_commands (previous : Bool) :
    resetLatch previous false false = previous := by
  cases previous <;> decide

theorem latch_sets_without_reset (previous : Bool) :
    resetLatch previous true false = true := by
  cases previous <;> decide

theorem rising_requires_current (previous : Bool) :
    risingEdge previous false = false := by
  cases previous <;> decide

theorem no_repeated_edge (current : Bool) :
    risingEdge current current = false := by
  cases current <;> decide

theorem timer_reset (previous scan preset : Nat) :
    timerNext previous scan preset false = 0 := rfl

theorem counter_reset_dominates (previous preset : Nat) (oldInput input : Bool) :
    counterNext previous preset oldInput input true = 0 := rfl

theorem and_commutative (a b : Bool) : (a && b) = (b && a) := by
  cases a <;> cases b <;> decide

theorem de_morgan (a b : Bool) : (!(a && b)) = ((!a) || (!b)) := by
  cases a <;> cases b <;> decide

end Orion

#print axioms Orion.latch_reset_dominates
#print axioms Orion.timer_reset
#print axioms Orion.counter_reset_dominates
#print axioms Orion.de_morgan
