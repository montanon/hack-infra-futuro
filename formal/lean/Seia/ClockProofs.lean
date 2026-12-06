import Seia.Calendar

/-! # Properties of the legal clock (HIF-18, ADR-0026)

The calendar is known for 2021-2027 only, so the properties about días hábiles hold inside it:
from `calendarStart` (2021-01-01) to the day before `calendarEnd` (2028-01-01). Facts about
every day of the calendar are checked by `decide` over the 2,556 days (`allDays`); the theorems
are proved from them by induction, for any start day and any number of días. -/
set_option maxRecDepth 100000

namespace Seia

/-! ## The calendar data -/

/-- The weekday function is anchored on an official date: Ley 20.215 (art. transitorio)
declares a holiday on "lunes 17 de septiembre de 2007". -/
theorem weekday_anchor_ley_20215 : weekday (ofYmd 2007 9 17) = 0 := by decide

/-- Days in month `m` of year `y` (Gregorian leap years). -/
def monthLength (y m : Nat) : Nat :=
  if m == 2 then (if y % 4 == 0 && (y % 100 != 0 || y % 400 == 0) then 29 else 28)
  else if m == 4 || m == 6 || m == 9 || m == 11 then 30 else 31

/-- The years the calendar covers. -/
def calendarYears : List Nat := [2021, 2022, 2023, 2024, 2025, 2026, 2027]

/-- `ofYmd` numbers the days of 2021-2027 consecutively: within a month, and from the last day
of each month to the first of the next. So `weekday` is right on every day of the calendar. -/
theorem ofYmd_consecutive :
    calendarYears.all (fun y => (List.range 12).all fun i =>
      let m := i + 1
      (List.range (monthLength y m)).all (fun j => ofYmd y m (j + 1) == ofYmd y m 1 + j) &&
      ofYmd y m 1 + monthLength y m == (if m == 12 then ofYmd (y + 1) 1 1 else ofYmd y (m + 1) 1)) =
      true := by
  decide

/-- The literal days used by the proofs are exactly the dates of `holidays`. -/
theorem holidayDays_eq : holidays.map Holiday.day = holidayDays := by decide

theorem calendarStart_eq : calendarStart = ofYmd calendarFirstYear 1 1 := by decide
theorem calendarEnd_eq_ymd : calendarEnd = ofYmd (calendarLastYear + 1) 1 1 := by decide

/-- Every holiday falls in the years the calendar covers. -/
theorem holidays_in_calendar_years :
    holidays.all (fun h => calendarFirstYear ≤ h.year && h.year ≤ calendarLastYear) = true := by
  decide

/-- Every holiday is in the bit set. -/
theorem holidays_in_mask : holidayDays.all isHoliday = true := by decide +kernel

/-- A holiday is never a día hábil. -/
theorem holiday_not_habil {d : Nat} (h : d ∈ holidayDays) : isHoliday d = true :=
  List.all_eq_true.mp holidays_in_mask d h

/-- Every holiday cites a legal source. -/
theorem every_holiday_cites_a_source : holidays.all (fun h => h.legalSource != "") = true := by
  decide

/-- Ley 19.668: 29 June and 12 October move to the Monday of their week when they fall on a
Tuesday, Wednesday or Thursday, and to the next Monday when on a Friday. -/
def ley19668 (d : Day) : Day :=
  match weekday d with
  | 1 => d - 1 | 2 => d - 2 | 3 => d - 3 | 4 => d + 3 | _ => d

/-- Ley 20.299 art. 2: 31 October moves to the Friday of its week on a Wednesday, and to the
Friday before on a Tuesday. -/
def ley20299 (d : Day) : Day :=
  match weekday d with
  | 1 => d - 4 | 2 => d + 2 | _ => d

/-- The extra Fiestas Patrias holiday: Friday 17 September when the 18th and 19th fall on
Saturday and Sunday (Ley 20.983); Monday 17 when on Tuesday and Wednesday, Friday 20 when on
Wednesday and Thursday (Código del Trabajo art. 35 ter). -/
def fiestasPatriasExtra (y : Nat) : List Day :=
  let d := ofYmd y 9 18
  match weekday d with
  | 5 => [d - 1] | 1 => [d - 1] | 2 => [d + 2] | _ => []

/-- Ley 20.983: Monday 2 January is a holiday when 1 January falls on a Sunday. -/
def januaryTwo (y : Nat) : List Day :=
  if weekday (ofYmd y 1 1) == 6 then [ofYmd y 1 2] else []

/-- The holidays a year gets by rule (Ley 2.977, Ley 19.668, Ley 19.973, Ley 20.148,
Ley 20.299, Ley 20.983, Código del Trabajo art. 35 ter). -/
def ruleDays (y : Nat) : List Day :=
  [ofYmd y 1 1, ofYmd y 5 1, ofYmd y 5 21, ley19668 (ofYmd y 6 29), ofYmd y 7 16, ofYmd y 8 15,
   ofYmd y 9 18, ofYmd y 9 19, ley19668 (ofYmd y 10 12), ley20299 (ofYmd y 10 31),
   ofYmd y 11 1, ofYmd y 12 8, ofYmd y 12 25] ++ januaryTwo y ++ fiestasPatriasExtra y

/-- Good Friday of each year (Ley 2.977 art. 1 N° 3 makes it and Holy Saturday holidays). -/
def goodFridays : List Day :=
  [ofYmd 2021 4 2, ofYmd 2022 4 15, ofYmd 2023 4 7, ofYmd 2024 3 29, ofYmd 2025 4 18,
   ofYmd 2026 4 3, ofYmd 2027 3 26]

/-- The winter solstice holiday of each year (Ley 21.357; 2021 fixed by its art. transitorio). -/
def solstices : List Day :=
  [ofYmd 2021 6 21, ofYmd 2022 6 21, ofYmd 2023 6 21, ofYmd 2024 6 20, ofYmd 2025 6 20,
   ofYmd 2026 6 21, ofYmd 2027 6 21]

/-- Holidays a law declared for one year only. -/
def oneOffHolidays : List Day := [ofYmd 2022 9 16] -- Ley 21.482

/-- What the laws give for 2021-2027. -/
def derivedHolidays : List Day :=
  calendarYears.flatMap ruleDays ++ goodFridays ++ goodFridays.map (· + 1) ++ solstices ++
    oneOffHolidays

/-- The holiday data is exactly what the rules give, plus Easter, the solstice and the one-off
law: nothing missing, nothing extra, no date twice. -/
theorem holidays_follow_the_rules :
    derivedHolidays.length = holidayDays.length ∧
    derivedHolidays.all holidayDays.contains = true ∧
    holidayDays.all derivedHolidays.contains = true ∧
    holidayDays.Nodup := by
  decide

/-! ## Bounded checks over the calendar -/

/-- The number of days the calendar covers. -/
def calendarDays : Nat := 2556

theorem calendarEnd_eq : calendarEnd = calendarStart + calendarDays := by decide

/-- `p` holds on each of the `n` days from `lo` on. -/
def allDays (lo : Day) : Nat → (Day → Bool) → Bool
  | 0, _ => true
  | n + 1, p => p lo && allDays (lo + 1) n p

theorem allDays_spec {lo n : Nat} {p : Day → Bool} (h : allDays lo n p = true) :
    ∀ d, lo ≤ d → d < lo + n → p d = true := by
  induction n generalizing lo with
  | zero => intro d h1 h2; omega
  | succ n ih =>
    intro d h1 h2
    simp only [allDays, Bool.and_eq_true] at h
    rcases Nat.eq_or_lt_of_le h1 with rfl | hlt
    · exact h.1
    · exact ih h.2 d (by omega) (by omega)

/-- On every day of the calendar, a check holds. -/
theorem inCalendar {p : Day → Bool} (h : allDays calendarStart calendarDays p = true) {d : Nat}
    (h1 : calendarStart ≤ d) (h2 : d < calendarEnd) : p d = true :=
  allDays_spec h d h1 (calendarEnd_eq ▸ h2)

/-- After every day of the calendar, `nextHabil` finds a día hábil. -/
theorem nextHabil_isHabil_check :
    allDays calendarStart calendarDays (fun d => isHabil (nextHabil d)) = true := by decide +kernel

/-- `nextHabil` never moves back from one day to the next. -/
theorem nextHabil_mono_check :
    allDays calendarStart calendarDays (fun d => decide (nextHabil d ≤ nextHabil (d + 1))) = true := by
  decide +kernel

/-- Between a day and the next día hábil there is exactly one día hábil: that one. -/
theorem nextHabil_count_check :
    allDays calendarStart calendarDays (fun d => diasHabilesBetween d (nextHabil d) == 1) = true := by
  decide +kernel

/-- The bit set holds nothing but holidays. -/
theorem mask_only_holidays_check :
    allDays calendarStart calendarDays (fun d => !isHoliday d || holidayDays.contains d) = true := by
  decide +kernel

/-- Inside the calendar, `isHoliday` is exactly membership in `holidayDays`. -/
theorem isHoliday_iff {d : Nat} (h1 : calendarStart ≤ d) (h2 : d < calendarEnd) :
    isHoliday d = true ↔ d ∈ holidayDays := by
  refine ⟨fun h => ?_, holiday_not_habil⟩
  have := inCalendar mask_only_holidays_check h1 h2
  simp only [h, Bool.not_true, Bool.false_or] at this
  exact List.contains_iff_mem.mp this

/-! ## The clock arithmetic -/

theorem firstHabilFrom_ge (k e : Nat) : e ≤ firstHabilFrom k e := by
  induction k generalizing e with
  | zero => simp [firstHabilFrom]
  | succ k ih =>
    simp only [firstHabilFrom]
    split
    · exact Nat.le_refl e
    · exact Nat.le_trans (Nat.le_succ e) (ih (e + 1))

theorem nextHabil_gt (d : Nat) : d < nextHabil d := firstHabilFrom_ge habilSearch (d + 1)

theorem start_le_addDiasHabiles (s : Nat) (n : Nat) : s ≤ addDiasHabiles s n := by
  induction n with
  | zero => exact Nat.le_refl s
  | succ n ih => exact Nat.le_trans ih (Nat.le_of_lt (nextHabil_gt _))

/-- Each further día hábil ends strictly later. -/
theorem addDiasHabiles_lt_succ (s : Nat) (n : Nat) :
    addDiasHabiles s n < addDiasHabiles s (n + 1) := nextHabil_gt _

/-- `addDiasHabiles` is strictly monotone in the number of días. -/
theorem addDiasHabiles_strictMono (s : Nat) {n₁ n₂ : Nat} (h : n₁ < n₂) :
    addDiasHabiles s n₁ < addDiasHabiles s n₂ := by
  induction n₂ with
  | zero => omega
  | succ n ih =>
    rcases Nat.lt_succ_iff_lt_or_eq.mp h with hlt | rfl
    · exact Nat.lt_trans (ih hlt) (addDiasHabiles_lt_succ s n)
    · exact addDiasHabiles_lt_succ s _

/-- `addDiasHabiles` is monotone in the number of días. -/
theorem addDiasHabiles_mono_days (s : Nat) {n₁ n₂ : Nat} (h : n₁ ≤ n₂) :
    addDiasHabiles s n₁ ≤ addDiasHabiles s n₂ := by
  rcases Nat.eq_or_lt_of_le h with rfl | hlt
  · exact Nat.le_refl _
  · exact Nat.le_of_lt (addDiasHabiles_strictMono s hlt)

theorem nextHabil_mono {x y : Nat} (hx : calendarStart ≤ x) (hxy : x ≤ y) (hy : y < calendarEnd) :
    nextHabil x ≤ nextHabil y := by
  induction y with
  | zero =>
    have : x = 0 := by omega
    subst this; exact Nat.le_refl _
  | succ y ih =>
    rcases Nat.eq_or_lt_of_le hxy with rfl | hlt
    · exact Nat.le_refl _
    · have hxy' : x ≤ y := Nat.le_of_lt_succ hlt
      have hy' : y < calendarEnd := Nat.lt_trans (Nat.lt_succ_self y) hy
      have h1 := ih hxy' hy'
      have h2 := inCalendar nextHabil_mono_check (d := y) (Nat.le_trans hx hxy') hy'
      exact Nat.le_trans h1 (of_decide_eq_true h2)

/-- `addDiasHabiles` is monotone in the start day: a later notification never ends a plazo
earlier (inside the calendar). -/
theorem addDiasHabiles_mono_start {d₁ d₂ : Nat} (n : Nat) (h1 : calendarStart ≤ d₁)
    (h12 : d₁ ≤ d₂) (h2 : addDiasHabiles d₂ n < calendarEnd) :
    addDiasHabiles d₁ n ≤ addDiasHabiles d₂ n := by
  induction n with
  | zero => exact h12
  | succ n ih =>
    have hlt := addDiasHabiles_lt_succ d₂ n
    have hle := ih (Nat.lt_trans hlt h2)
    exact nextHabil_mono (Nat.le_trans h1 (start_le_addDiasHabiles d₁ n)) hle (Nat.lt_trans hlt h2)

/-- A plazo of one or more días hábiles never ends on a weekend or a holiday (inside the
calendar). -/
theorem addDiasHabiles_lands_on_a_dia_habil {d : Nat} {n : Nat} (h1 : calendarStart ≤ d)
    (hn : 0 < n) (h2 : addDiasHabiles d n < calendarEnd) :
    weekday (addDiasHabiles d n) < 5 ∧ addDiasHabiles d n ∉ holidayDays := by
  obtain ⟨m, rfl⟩ : ∃ m, n = m + 1 := ⟨n - 1, by omega⟩
  have hlt := addDiasHabiles_lt_succ d m
  have h := inCalendar nextHabil_isHabil_check (d := addDiasHabiles d m)
    (Nat.le_trans h1 (start_le_addDiasHabiles d m)) (Nat.lt_trans hlt h2)
  simp only [isHabil, Bool.and_eq_true, decide_eq_true_eq, Bool.not_eq_true'] at h
  change weekday (nextHabil (addDiasHabiles d m)) < 5 ∧
    nextHabil (addDiasHabiles d m) ∉ holidayDays
  refine ⟨h.1, fun hm => ?_⟩
  rw [holiday_not_habil hm] at h
  exact Bool.false_ne_true h.2.symm

theorem countHabil_add (e a b : Nat) :
    countHabil e (a + b) = countHabil e a + countHabil (e + a) b := by
  induction a generalizing e with
  | zero => simp [countHabil]
  | succ a ih =>
    rw [show a + 1 + b = (a + b) + 1 by omega]
    simp only [countHabil]
    rw [ih (e + 1), show e + 1 + a = e + (a + 1) by omega, Nat.add_assoc]

theorem diasHabilesBetween_trans {a b c : Nat} (hab : a ≤ b) (hbc : b ≤ c) :
    diasHabilesBetween a c = diasHabilesBetween a b + diasHabilesBetween b c := by
  unfold diasHabilesBetween
  rw [show c - a = (b - a) + (c - b) by omega, countHabil_add,
    show a + 1 + (b - a) = b + 1 by omega]

theorem diasHabilesBetween_self (a : Nat) : diasHabilesBetween a a = 0 := by
  simp [diasHabilesBetween, countHabil]

/-- Counting is the inverse of adding: from notification to the end of a plazo of `n` días
hábiles, exactly `n` días hábiles run (inside the calendar). -/
theorem diasHabilesBetween_addDiasHabiles {d : Nat} (n : Nat) (h1 : calendarStart ≤ d)
    (h2 : addDiasHabiles d n < calendarEnd) : diasHabilesBetween d (addDiasHabiles d n) = n := by
  induction n with
  | zero => exact diasHabilesBetween_self d
  | succ n ih =>
    have hlt := addDiasHabiles_lt_succ d n
    have hx := start_le_addDiasHabiles d n
    have hc := inCalendar nextHabil_count_check (d := addDiasHabiles d n)
      (Nat.le_trans h1 hx) (Nat.lt_trans hlt h2)
    show diasHabilesBetween d (nextHabil (addDiasHabiles d n)) = n + 1
    rw [diasHabilesBetween_trans hx (Nat.le_of_lt (nextHabil_gt _)), ih (Nat.lt_trans hlt h2)]
    simpa using hc

/-- Más días hábiles run by a later day: the count never goes back. -/
theorem diasHabilesBetween_mono {s t₁ t₂ : Nat} (h : t₁ ≤ t₂) :
    diasHabilesBetween s t₁ ≤ diasHabilesBetween s t₂ := by
  by_cases hs : s ≤ t₁
  · rw [diasHabilesBetween_trans (b := t₁) hs h]; exact Nat.le_add_right _ _
  · have : diasHabilesBetween s t₁ = 0 := by
      rw [diasHabilesBetween, show t₁ - s = 0 by omega]; rfl
    omega

/-- Known dates: a plazo of one día hábil notified on 2024-09-17 ends on Monday 2024-09-23
(18, 19 and 20 September are holidays, then a weekend). -/
example : addDiasHabiles (ofYmd 2024 9 17) 1 = ofYmd 2024 9 23 := by decide

/-! ## The stopped clock -/

/-- The clock does not advance while stopped. -/
theorem stopped_clock_does_not_advance (c : Clock) {since : Nat} {reason : State}
    (h : c.status = .stopped since reason) (t₁ t₂ : Nat) : c.elapsedAt t₁ = c.elapsedAt t₂ := by
  simp [Clock.elapsedAt, h]

/-- A running clock never goes back. -/
theorem running_clock_is_monotone (c : Clock) {since : Nat} (h : c.status = .running since)
    {t₁ t₂ : Nat} (ht : t₁ ≤ t₂) : c.elapsedAt t₁ ≤ c.elapsedAt t₂ := by
  simp only [Clock.elapsedAt, h]
  exact Nat.add_le_add_left (diasHabilesBetween_mono ht) _

/-- Only a state that stops the clock (Adenda awaited, new participation round) can stop it,
only a running clock stops, and never before the day it started running. -/
theorem stop_needs_a_stopping_state {c c' : Clock} {day : Nat} {reason : State}
    (h : c.stop day reason = some c') :
    reason.clockStopped = true ∧ ∃ since, c.status = .running since ∧ since ≤ day := by
  unfold Clock.stop at h
  split at h
  · rename_i hr
    refine ⟨hr, ?_⟩
    cases hc : c.status with
    | running since =>
      simp only [hc] at h
      split at h
      · rename_i hle; exact ⟨since, rfl, hle⟩
      · simp at h
    | stopped _ _ => simp [hc] at h
  · simp at h

/-- Stopping keeps what had run up to the stop, and from then on the count is frozen. -/
theorem stop_freezes_the_count {c c' : Clock} {day : Nat} {reason : State}
    (h : c.stop day reason = some c') (t : Nat) : c'.elapsedAt t = c.elapsedAt day := by
  unfold Clock.stop at h
  split at h
  · cases hc : c.status with
    | running since =>
      simp only [hc] at h
      split at h
      · simp only [Option.some.injEq] at h
        subst h
        simp [Clock.elapsedAt, hc]
      · simp at h
    | stopped _ _ => simp [hc] at h
  · simp at h

/-- Resuming loses nothing: on the day of resumption the count is what it was when stopped. And a
clock never resumes before the day it stopped, so no stopped day is counted. -/
theorem resume_keeps_the_count {c c' : Clock} {day : Nat} (h : c.resume day = some c') :
    c'.elapsedAt day = c.elapsedAt day ∧ ∃ since reason, c.status = .stopped since reason ∧ since ≤ day := by
  unfold Clock.resume at h
  cases hc : c.status with
  | stopped since reason =>
    simp only [hc] at h
    split at h
    · rename_i hle
      simp only [Option.some.injEq] at h
      subst h
      exact ⟨by simp [Clock.elapsedAt, hc, diasHabilesBetween_self], since, reason, rfl, hle⟩
    · simp at h
  | running _ => simp [hc] at h

/-- A stopped clock has no deadline. -/
theorem stopped_clock_has_no_deadline (c : Clock) {since : Nat} {reason : State}
    (h : c.status = .stopped since reason) (total : Nat) : c.deadline total = none := by
  simp [Clock.deadline, h]

end Seia
