import Seia.Vocab

/-!
# The legal clock: días hábiles and the stopped clock (HIF-18, ADR-0023)

Every plazo of Ley 19.300 and of the RSEIA is in días hábiles: Monday to Friday, holidays
excluded, counted from the day after notification (Ley 19.300 art. 88; RSEIA art. 23). This file
holds the holiday calendar for 2021-2027 as data, each holiday with the law that fixes it
(`.agents/skills/corpus/seia/holidays.md` has the sources and the per-year checks), and the clock
arithmetic the generated Python mirrors. The proofs are in `Seia.ClockProofs`.

A day is a `Nat`: days since 0000-03-01 in the proleptic Gregorian calendar, so dates compare
and subtract as numbers and every function here is decidable.
-/
namespace Seia

/-- A calendar day, counted from 0000-03-01 (proleptic Gregorian). -/
abbrev Day := Nat

/-- The day of a civil date (year, month 1-12, day 1-31): the days-from-civil algorithm, with
March as the first month so that February's length only matters at the end of a year. -/
def ofYmd (y m d : Nat) : Day :=
  let y' := if m ≤ 2 then y - 1 else y
  let era := y' / 400
  let yoe := y' % 400
  let mp := (m + 9) % 12
  let doy := (153 * mp + 2) / 5 + d - 1
  let doe := yoe * 365 + yoe / 4 - yoe / 100 + doy
  era * 146097 + doe

/-- Day of the week, 0 = Monday ... 4 = Friday, 5 = Saturday, 6 = Sunday. The offset is fixed by
an official anchor, checked in `Seia.ClockProofs`: Ley 20.215 (art. transitorio) declares a
holiday on "lunes 17 de septiembre de 2007". -/
def weekday (d : Day) : Nat := (d + 2) % 7

/-- A holiday: its date, the law that makes it one, and what is not verified about it. -/
structure Holiday where
  year : Nat
  month : Nat
  dayOfMonth : Nat
  name : String
  legalSource : String
  /-- Why the date is not confirmed by an official source; empty when it is. -/
  unverified : String
  deriving Repr

def Holiday.day (h : Holiday) : Day := ofYmd h.year h.month h.dayOfMonth

/-- The national holidays (feriados legales) of 2021-2027, weekends included. Regional holidays
(Arica 7 June, Chillán 20 August, the one-off ones) and election days are not listed:
`holidays.md` says why. Each date is the law's rule applied to that year; `Seia.ClockProofs`
proves the list equals the rules, plus Easter, the solstice and Ley 21.482 as data. -/
def holidays : List Holiday := [
  -- 2021
  ⟨2021, 1, 1, "Año Nuevo", "Ley 2.977 art. 1 N° 2", ""⟩, -- Fri
  ⟨2021, 4, 2, "Viernes Santo", "Ley 2.977 art. 1 N° 3", ""⟩, -- Fri
  ⟨2021, 4, 3, "Sábado Santo", "Ley 2.977 art. 1 N° 3", ""⟩, -- Sat
  ⟨2021, 5, 1, "Día Nacional del Trabajo", "Ley 19.973 art. 2", "Ley 19.973 art. 2 presupposes the holiday; the norm that declared it was not located"⟩, -- Sat
  ⟨2021, 5, 21, "Día de las Glorias Navales", "Ley 2.977 art. 1 N° 5", ""⟩, -- Fri
  ⟨2021, 6, 21, "Día Nacional de los Pueblos Indígenas", "Ley 21.357 art. transitorio", ""⟩, -- Mon
  ⟨2021, 6, 28, "San Pedro y San Pablo", "Ley 2.977 art. 1 N° 2; Ley 19.668", ""⟩, -- Mon
  ⟨2021, 7, 16, "Virgen del Carmen", "Ley 20.148 art. 1", ""⟩, -- Fri
  ⟨2021, 8, 15, "Asunción de la Virgen", "Ley 2.977 art. 1 N° 2", ""⟩, -- Sun
  ⟨2021, 9, 17, "Feriado adicional de Fiestas Patrias", "Ley 20.983", ""⟩, -- Fri
  ⟨2021, 9, 18, "Independencia Nacional", "Ley 2.977 art. 1 N° 4", ""⟩, -- Sat
  ⟨2021, 9, 19, "Día de las Glorias del Ejército", "Ley 2.977 art. 1 N° 5", ""⟩, -- Sun
  ⟨2021, 10, 11, "Encuentro de Dos Mundos", "Ley 19.668", ""⟩, -- Mon
  ⟨2021, 10, 31, "Día de las Iglesias Evangélicas y Protestantes", "Ley 20.299 arts. 1-2", ""⟩, -- Sun
  ⟨2021, 11, 1, "Día de Todos los Santos", "Ley 2.977 art. 1 N° 2", ""⟩, -- Mon
  ⟨2021, 12, 8, "Inmaculada Concepción", "Ley 2.977 art. 1 N° 2", ""⟩, -- Wed
  ⟨2021, 12, 25, "Navidad", "Ley 2.977 art. 1 N° 2", ""⟩, -- Sat
  -- 2022
  ⟨2022, 1, 1, "Año Nuevo", "Ley 2.977 art. 1 N° 2", ""⟩, -- Sat
  ⟨2022, 4, 15, "Viernes Santo", "Ley 2.977 art. 1 N° 3", ""⟩, -- Fri
  ⟨2022, 4, 16, "Sábado Santo", "Ley 2.977 art. 1 N° 3", ""⟩, -- Sat
  ⟨2022, 5, 1, "Día Nacional del Trabajo", "Ley 19.973 art. 2", "Ley 19.973 art. 2 presupposes the holiday; the norm that declared it was not located"⟩, -- Sun
  ⟨2022, 5, 21, "Día de las Glorias Navales", "Ley 2.977 art. 1 N° 5", ""⟩, -- Sat
  ⟨2022, 6, 21, "Día Nacional de los Pueblos Indígenas", "Ley 21.357", "solstice date from the press calendars, not checked against SHOA"⟩, -- Tue
  ⟨2022, 6, 27, "San Pedro y San Pablo", "Ley 2.977 art. 1 N° 2; Ley 19.668", ""⟩, -- Mon
  ⟨2022, 7, 16, "Virgen del Carmen", "Ley 20.148 art. 1", ""⟩, -- Sat
  ⟨2022, 8, 15, "Asunción de la Virgen", "Ley 2.977 art. 1 N° 2", ""⟩, -- Mon
  ⟨2022, 9, 16, "Feriado nacional 16 de septiembre de 2022", "Ley 21.482", ""⟩, -- Fri
  ⟨2022, 9, 18, "Independencia Nacional", "Ley 2.977 art. 1 N° 4", ""⟩, -- Sun
  ⟨2022, 9, 19, "Día de las Glorias del Ejército", "Ley 2.977 art. 1 N° 5", ""⟩, -- Mon
  ⟨2022, 10, 10, "Encuentro de Dos Mundos", "Ley 19.668", ""⟩, -- Mon
  ⟨2022, 10, 31, "Día de las Iglesias Evangélicas y Protestantes", "Ley 20.299 arts. 1-2", ""⟩, -- Mon
  ⟨2022, 11, 1, "Día de Todos los Santos", "Ley 2.977 art. 1 N° 2", ""⟩, -- Tue
  ⟨2022, 12, 8, "Inmaculada Concepción", "Ley 2.977 art. 1 N° 2", ""⟩, -- Thu
  ⟨2022, 12, 25, "Navidad", "Ley 2.977 art. 1 N° 2", ""⟩, -- Sun
  -- 2023
  ⟨2023, 1, 1, "Año Nuevo", "Ley 2.977 art. 1 N° 2", ""⟩, -- Sun
  ⟨2023, 1, 2, "Feriado adicional de Año Nuevo", "Ley 20.983", ""⟩, -- Mon
  ⟨2023, 4, 7, "Viernes Santo", "Ley 2.977 art. 1 N° 3", ""⟩, -- Fri
  ⟨2023, 4, 8, "Sábado Santo", "Ley 2.977 art. 1 N° 3", ""⟩, -- Sat
  ⟨2023, 5, 1, "Día Nacional del Trabajo", "Ley 19.973 art. 2", "Ley 19.973 art. 2 presupposes the holiday; the norm that declared it was not located"⟩, -- Mon
  ⟨2023, 5, 21, "Día de las Glorias Navales", "Ley 2.977 art. 1 N° 5", ""⟩, -- Sun
  ⟨2023, 6, 21, "Día Nacional de los Pueblos Indígenas", "Ley 21.357", "solstice date from the press calendars, not checked against SHOA"⟩, -- Wed
  ⟨2023, 6, 26, "San Pedro y San Pablo", "Ley 2.977 art. 1 N° 2; Ley 19.668", ""⟩, -- Mon
  ⟨2023, 7, 16, "Virgen del Carmen", "Ley 20.148 art. 1", ""⟩, -- Sun
  ⟨2023, 8, 15, "Asunción de la Virgen", "Ley 2.977 art. 1 N° 2", ""⟩, -- Tue
  ⟨2023, 9, 18, "Independencia Nacional", "Ley 2.977 art. 1 N° 4", ""⟩, -- Mon
  ⟨2023, 9, 19, "Día de las Glorias del Ejército", "Ley 2.977 art. 1 N° 5", ""⟩, -- Tue
  ⟨2023, 10, 9, "Encuentro de Dos Mundos", "Ley 19.668", ""⟩, -- Mon
  ⟨2023, 10, 27, "Día de las Iglesias Evangélicas y Protestantes", "Ley 20.299 arts. 1-2", ""⟩, -- Fri
  ⟨2023, 11, 1, "Día de Todos los Santos", "Ley 2.977 art. 1 N° 2", ""⟩, -- Wed
  ⟨2023, 12, 8, "Inmaculada Concepción", "Ley 2.977 art. 1 N° 2", ""⟩, -- Fri
  ⟨2023, 12, 25, "Navidad", "Ley 2.977 art. 1 N° 2", ""⟩, -- Mon
  -- 2024
  ⟨2024, 1, 1, "Año Nuevo", "Ley 2.977 art. 1 N° 2", ""⟩, -- Mon
  ⟨2024, 3, 29, "Viernes Santo", "Ley 2.977 art. 1 N° 3", ""⟩, -- Fri
  ⟨2024, 3, 30, "Sábado Santo", "Ley 2.977 art. 1 N° 3", ""⟩, -- Sat
  ⟨2024, 5, 1, "Día Nacional del Trabajo", "Ley 19.973 art. 2", "Ley 19.973 art. 2 presupposes the holiday; the norm that declared it was not located"⟩, -- Wed
  ⟨2024, 5, 21, "Día de las Glorias Navales", "Ley 2.977 art. 1 N° 5", ""⟩, -- Tue
  ⟨2024, 6, 20, "Día Nacional de los Pueblos Indígenas", "Ley 21.357", "solstice date from the press calendars, not checked against SHOA"⟩, -- Thu
  ⟨2024, 6, 29, "San Pedro y San Pablo", "Ley 2.977 art. 1 N° 2; Ley 19.668", ""⟩, -- Sat
  ⟨2024, 7, 16, "Virgen del Carmen", "Ley 20.148 art. 1", ""⟩, -- Tue
  ⟨2024, 8, 15, "Asunción de la Virgen", "Ley 2.977 art. 1 N° 2", ""⟩, -- Thu
  ⟨2024, 9, 18, "Independencia Nacional", "Ley 2.977 art. 1 N° 4", ""⟩, -- Wed
  ⟨2024, 9, 19, "Día de las Glorias del Ejército", "Ley 2.977 art. 1 N° 5", ""⟩, -- Thu
  ⟨2024, 9, 20, "Feriado adicional de Fiestas Patrias", "Código del Trabajo art. 35 ter (Ley 20.215)", ""⟩, -- Fri
  ⟨2024, 10, 12, "Encuentro de Dos Mundos", "Ley 19.668", ""⟩, -- Sat
  ⟨2024, 10, 31, "Día de las Iglesias Evangélicas y Protestantes", "Ley 20.299 arts. 1-2", ""⟩, -- Thu
  ⟨2024, 11, 1, "Día de Todos los Santos", "Ley 2.977 art. 1 N° 2", ""⟩, -- Fri
  ⟨2024, 12, 8, "Inmaculada Concepción", "Ley 2.977 art. 1 N° 2", ""⟩, -- Sun
  ⟨2024, 12, 25, "Navidad", "Ley 2.977 art. 1 N° 2", ""⟩, -- Wed
  -- 2025
  ⟨2025, 1, 1, "Año Nuevo", "Ley 2.977 art. 1 N° 2", ""⟩, -- Wed
  ⟨2025, 4, 18, "Viernes Santo", "Ley 2.977 art. 1 N° 3", ""⟩, -- Fri
  ⟨2025, 4, 19, "Sábado Santo", "Ley 2.977 art. 1 N° 3", ""⟩, -- Sat
  ⟨2025, 5, 1, "Día Nacional del Trabajo", "Ley 19.973 art. 2", "Ley 19.973 art. 2 presupposes the holiday; the norm that declared it was not located"⟩, -- Thu
  ⟨2025, 5, 21, "Día de las Glorias Navales", "Ley 2.977 art. 1 N° 5", ""⟩, -- Wed
  ⟨2025, 6, 20, "Día Nacional de los Pueblos Indígenas", "Ley 21.357", "solstice date from the press calendars, not checked against SHOA"⟩, -- Fri
  ⟨2025, 6, 29, "San Pedro y San Pablo", "Ley 2.977 art. 1 N° 2; Ley 19.668", ""⟩, -- Sun
  ⟨2025, 7, 16, "Virgen del Carmen", "Ley 20.148 art. 1", ""⟩, -- Wed
  ⟨2025, 8, 15, "Asunción de la Virgen", "Ley 2.977 art. 1 N° 2", ""⟩, -- Fri
  ⟨2025, 9, 18, "Independencia Nacional", "Ley 2.977 art. 1 N° 4", ""⟩, -- Thu
  ⟨2025, 9, 19, "Día de las Glorias del Ejército", "Ley 2.977 art. 1 N° 5", ""⟩, -- Fri
  ⟨2025, 10, 12, "Encuentro de Dos Mundos", "Ley 19.668", ""⟩, -- Sun
  ⟨2025, 10, 31, "Día de las Iglesias Evangélicas y Protestantes", "Ley 20.299 arts. 1-2", ""⟩, -- Fri
  ⟨2025, 11, 1, "Día de Todos los Santos", "Ley 2.977 art. 1 N° 2", ""⟩, -- Sat
  ⟨2025, 12, 8, "Inmaculada Concepción", "Ley 2.977 art. 1 N° 2", ""⟩, -- Mon
  ⟨2025, 12, 25, "Navidad", "Ley 2.977 art. 1 N° 2", ""⟩, -- Thu
  -- 2026
  ⟨2026, 1, 1, "Año Nuevo", "Ley 2.977 art. 1 N° 2", ""⟩, -- Thu
  ⟨2026, 4, 3, "Viernes Santo", "Ley 2.977 art. 1 N° 3", ""⟩, -- Fri
  ⟨2026, 4, 4, "Sábado Santo", "Ley 2.977 art. 1 N° 3", ""⟩, -- Sat
  ⟨2026, 5, 1, "Día Nacional del Trabajo", "Ley 19.973 art. 2", "Ley 19.973 art. 2 presupposes the holiday; the norm that declared it was not located"⟩, -- Fri
  ⟨2026, 5, 21, "Día de las Glorias Navales", "Ley 2.977 art. 1 N° 5", ""⟩, -- Thu
  ⟨2026, 6, 21, "Día Nacional de los Pueblos Indígenas", "Ley 21.357", "solstice date from the press calendars, not checked against SHOA"⟩, -- Sun
  ⟨2026, 6, 29, "San Pedro y San Pablo", "Ley 2.977 art. 1 N° 2; Ley 19.668", ""⟩, -- Mon
  ⟨2026, 7, 16, "Virgen del Carmen", "Ley 20.148 art. 1", ""⟩, -- Thu
  ⟨2026, 8, 15, "Asunción de la Virgen", "Ley 2.977 art. 1 N° 2", ""⟩, -- Sat
  ⟨2026, 9, 18, "Independencia Nacional", "Ley 2.977 art. 1 N° 4", ""⟩, -- Fri
  ⟨2026, 9, 19, "Día de las Glorias del Ejército", "Ley 2.977 art. 1 N° 5", ""⟩, -- Sat
  ⟨2026, 10, 12, "Encuentro de Dos Mundos", "Ley 19.668", ""⟩, -- Mon
  ⟨2026, 10, 31, "Día de las Iglesias Evangélicas y Protestantes", "Ley 20.299 arts. 1-2", ""⟩, -- Sat
  ⟨2026, 11, 1, "Día de Todos los Santos", "Ley 2.977 art. 1 N° 2", ""⟩, -- Sun
  ⟨2026, 12, 8, "Inmaculada Concepción", "Ley 2.977 art. 1 N° 2", ""⟩, -- Tue
  ⟨2026, 12, 25, "Navidad", "Ley 2.977 art. 1 N° 2", ""⟩, -- Fri
  -- 2027
  ⟨2027, 1, 1, "Año Nuevo", "Ley 2.977 art. 1 N° 2", "future year: a one-off law or a weekday election may still add a holiday"⟩, -- Fri
  ⟨2027, 3, 26, "Viernes Santo", "Ley 2.977 art. 1 N° 3", "future year: a one-off law or a weekday election may still add a holiday"⟩, -- Fri
  ⟨2027, 3, 27, "Sábado Santo", "Ley 2.977 art. 1 N° 3", "future year: a one-off law or a weekday election may still add a holiday"⟩, -- Sat
  ⟨2027, 5, 1, "Día Nacional del Trabajo", "Ley 19.973 art. 2", "future year: a one-off law or a weekday election may still add a holiday; Ley 19.973 art. 2 presupposes the holiday; the norm that declared it was not located"⟩, -- Sat
  ⟨2027, 5, 21, "Día de las Glorias Navales", "Ley 2.977 art. 1 N° 5", "future year: a one-off law or a weekday election may still add a holiday"⟩, -- Fri
  ⟨2027, 6, 21, "Día Nacional de los Pueblos Indígenas", "Ley 21.357", "future year: a one-off law or a weekday election may still add a holiday; solstice date from the press calendars, not checked against SHOA"⟩, -- Mon
  ⟨2027, 6, 28, "San Pedro y San Pablo", "Ley 2.977 art. 1 N° 2; Ley 19.668", "future year: a one-off law or a weekday election may still add a holiday"⟩, -- Mon
  ⟨2027, 7, 16, "Virgen del Carmen", "Ley 20.148 art. 1", "future year: a one-off law or a weekday election may still add a holiday"⟩, -- Fri
  ⟨2027, 8, 15, "Asunción de la Virgen", "Ley 2.977 art. 1 N° 2", "future year: a one-off law or a weekday election may still add a holiday"⟩, -- Sun
  ⟨2027, 9, 17, "Feriado adicional de Fiestas Patrias", "Ley 20.983", "future year: a one-off law or a weekday election may still add a holiday"⟩, -- Fri
  ⟨2027, 9, 18, "Independencia Nacional", "Ley 2.977 art. 1 N° 4", "future year: a one-off law or a weekday election may still add a holiday"⟩, -- Sat
  ⟨2027, 9, 19, "Día de las Glorias del Ejército", "Ley 2.977 art. 1 N° 5", "future year: a one-off law or a weekday election may still add a holiday"⟩, -- Sun
  ⟨2027, 10, 11, "Encuentro de Dos Mundos", "Ley 19.668", "future year: a one-off law or a weekday election may still add a holiday"⟩, -- Mon
  ⟨2027, 10, 31, "Día de las Iglesias Evangélicas y Protestantes", "Ley 20.299 arts. 1-2", "future year: a one-off law or a weekday election may still add a holiday"⟩, -- Sun
  ⟨2027, 11, 1, "Día de Todos los Santos", "Ley 2.977 art. 1 N° 2", "future year: a one-off law or a weekday election may still add a holiday"⟩, -- Mon
  ⟨2027, 12, 8, "Inmaculada Concepción", "Ley 2.977 art. 1 N° 2", "future year: a one-off law or a weekday election may still add a holiday"⟩, -- Wed
  ⟨2027, 12, 25, "Navidad", "Ley 2.977 art. 1 N° 2", "future year: a one-off law or a weekday election may still add a holiday"⟩  -- Sat
]

/-- The days of `holidays`, as literals so that the bounded proofs evaluate fast;
`holidayDays_eq` proves them equal to `holidays.map Holiday.day`. -/
def holidayDays : List Day :=
  [738096, 738187, 738188, 738216, 738236, 738267, 738274, 738292, 738322, 738355,
    738356, 738357, 738379, 738399, 738400, 738437, 738454, 738461, 738565, 738566,
    738581, 738601, 738632, 738638, 738657, 738687, 738719, 738721, 738722, 738743,
    738764, 738765, 738802, 738819, 738826, 738827, 738922, 738923, 738946, 738966,
    738997, 739002, 739022, 739052, 739086, 739087, 739107, 739125, 739130, 739167,
    739184, 739191, 739279, 739280, 739312, 739332, 739362, 739371, 739388, 739418,
    739452, 739453, 739454, 739476, 739495, 739496, 739533, 739550, 739557, 739664,
    739665, 739677, 739697, 739727, 739736, 739753, 739783, 739817, 739818, 739841,
    739860, 739861, 739898, 739915, 739922, 740014, 740015, 740042, 740062, 740093,
    740101, 740118, 740148, 740182, 740183, 740206, 740225, 740226, 740263, 740280,
    740287, 740371, 740372, 740407, 740427, 740458, 740465, 740483, 740513, 740546,
    740547, 740548, 740570, 740590, 740591, 740628, 740645]

/-- The first and last years the calendar covers. -/
def calendarFirstYear : Nat := 2021
def calendarLastYear : Nat := 2027

/-- The first day the calendar covers: 2021-01-01, that is `ofYmd 2021 1 1`
(`calendarStart_eq` in `Seia.ClockProofs`). A literal, so the bounded proofs evaluate fast. -/
def calendarStart : Day := 738096

/-- The first day past the calendar: 2028-01-01, `ofYmd 2028 1 1` (`calendarEnd_eq`). Holidays
after it are not known. -/
def calendarEnd : Day := 740652

/-- The holidays as a bit set over the calendar's days: bit `d - calendarStart` is set when `d`
is a holiday. Looking a day up is then a shift, which the proofs evaluate in constant time. -/
def holidayMask : Nat := holidayDays.foldl (fun m d => m ||| (1 <<< (d - calendarStart))) 0

/-- `d` is one of `holidayDays` (`isHoliday_iff` in `Seia.ClockProofs`). -/
def isHoliday (d : Day) : Bool :=
  calendarStart ≤ d && (holidayMask >>> (d - calendarStart)) % 2 == 1

/-- A día hábil: Monday to Friday and not a holiday (RSEIA art. 23). -/
def isHabil (d : Day) : Bool := weekday d < 5 && !isHoliday d

/-- The first día hábil at or after `e`, looking at most `fuel` days ahead (`e + fuel` if none:
the proofs show it never comes to that inside the calendar). -/
def firstHabilFrom : Nat → Day → Day
  | 0, e => e
  | fuel + 1, e => if isHabil e then e else firstHabilFrom fuel (e + 1)

/-- The longest run of días inhábiles `nextHabil` looks through. -/
def habilSearch : Nat := 14

/-- The first día hábil after `d`. -/
def nextHabil (d : Day) : Day := firstHabilFrom habilSearch (d + 1)

/-- The day a plazo of `n` días hábiles ends, counted from the day after `start` (the day of
notification): the `n`-th día hábil after it (Ley 19.300 art. 88; RSEIA art. 23). -/
def addDiasHabiles (start : Day) : Nat → Day
  | 0 => start
  | n + 1 => nextHabil (addDiasHabiles start n)

/-- The días hábiles among the `k` days from `e` on. -/
def countHabil (e : Day) : Nat → Nat
  | 0 => 0
  | k + 1 => (if isHabil e then 1 else 0) + countHabil (e + 1) k

/-- The días hábiles after `start`, up to and including `stop`: how much of a plazo has run. -/
def diasHabilesBetween (start stop : Day) : Nat := countHabil (start + 1) (stop - start)

/-- Whether the legal clock runs, and if not, since when and why: the kernel state that stopped
it, one whose `clockStopped` holds (Adenda awaited, new participation round). -/
inductive ClockStatus where
  | running (since : Day)
  | stopped (since : Day) (reason : State)
  deriving Repr

/-- The legal clock of a case: the días hábiles counted before `status` began, and its status. -/
structure Clock where
  elapsed : Nat
  status : ClockStatus
  deriving Repr

/-- A clock that starts running on `day` (notification), with nothing elapsed. -/
def Clock.start (day : Day) : Clock := ⟨0, .running day⟩

/-- The días hábiles elapsed by the end of `today`. A stopped clock does not advance. -/
def Clock.elapsedAt (c : Clock) (today : Day) : Nat :=
  match c.status with
  | .running since => c.elapsed + diasHabilesBetween since today
  | .stopped .. => c.elapsed

/-- Stop a running clock on `day` because the case entered `reason`; the days up to and including
`day` count. `none` if the clock is already stopped, `reason` is not a state that stops it, or
`day` is before the day the clock started running. -/
def Clock.stop (c : Clock) (day : Day) (reason : State) : Option Clock :=
  if reason.clockStopped then
    match c.status with
    | .running since =>
      if since ≤ day then some ⟨c.elapsed + diasHabilesBetween since day, .stopped day reason⟩
      else none
    | .stopped .. => none
  else none

/-- Resume a stopped clock on `day`; counting goes on from the day after. `none` if it runs, or
if `day` is before the day it stopped (that would count the stopped days twice). -/
def Clock.resume (c : Clock) (day : Day) : Option Clock :=
  match c.status with
  | .stopped since _ => if since ≤ day then some ⟨c.elapsed, .running day⟩ else none
  | .running _ => none

/-- The last day of a plazo of `total` días hábiles on a running clock; `none` while stopped. -/
def Clock.deadline (c : Clock) (total : Nat) : Option Day :=
  match c.status with
  | .running since => some (addDiasHabiles since (total - c.elapsed))
  | .stopped .. => none

end Seia
