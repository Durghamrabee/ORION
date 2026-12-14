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
