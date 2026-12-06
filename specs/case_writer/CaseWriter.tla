------------------------------- MODULE CaseWriter -------------------------------
(***************************************************************************)
(* The case writer: the only code that writes a case's state (HIF-20,      *)
(* `CaseWriter.apply_transition` over `seia_case` and `case_event` in       *)
(* packages/db/hif_db/models/case.py). Several writers post events to ONE   *)
(* case at once, and a client may retry a request with the same            *)
(* idempotency key, also while the first attempt is still running.         *)
(*                                                                         *)
(* One attempt is one DB transaction under READ COMMITTED:                 *)
(*   ReadKey  look up the key; a key already committed returns the       *)
(*            earlier outcome.                                             *)
(*   ReadCase SELECT the case (state, version), a separate statement and   *)
(*            snapshot. The kernel step is pure and runs on what was read. *)
(*   Insert  INSERT case_event (seq = read version + 1, key, from, to).    *)
(*           UNIQUE (case_id, seq) and UNIQUE (case_id, idempotency_key):  *)
(*           a clash with an UNCOMMITTED row waits for that transaction;   *)
(*           a clash with a COMMITTED row raises, the transaction rolls    *)
(*           back and the writer re-reads the key: found means the        *)
(*           earlier outcome (a retry), not found means a conflict.        *)
(*   Update  UPDATE seia_case SET state = to, version = version + 1        *)
(*           WHERE id = :id AND version = :read_version. It waits while    *)
(*           another transaction holds the row; a stale version updates    *)
(*           no row, so the writer rolls back (undoing the insert) and     *)
(*           reports a conflict.                                           *)
(*   Commit  the row and the case become visible together.                 *)
(* A kernel rejection is a row too (kind rejection, no to_state): it takes *)
(* the next seq and bumps the version but leaves the state alone.          *)
(*                                                                         *)
(* VersionCheck = FALSE drops "AND version = :read_version".               *)
(* InsertFirst  = FALSE runs the UPDATE first and takes the seq from its   *)
(*                RETURNING version ("every row takes the new version as   *)
(*                its seq"), then INSERTs.                                 *)
(*                                                                         *)
(* What TLC shows (see specs/README.md):                                   *)
(*  - CaseWriter.cfg (check, insert first) and CaseWriter_updatefirst.cfg  *)
(*    (check, update first) pass every invariant and the liveness          *)
(*    property. In update first the stale compare-and-set is the guard    *)
(*    that fires: it updates no row and the writer reports a conflict.     *)
(*  - CaseWriter_buggy.cfg (no check, update first): NoLostUpdate fails.   *)
(*    Two writers read (s0, version 0). One updates to (s1, 1), inserts    *)
(*    seq 1 and commits. The other's UPDATE, which waited on the row lock, *)
(*    matches anyway (no version check), sets (s1, 2), inserts seq 2 with  *)
(*    from_state s0 and commits. Two "inc" events, state s1: one is lost.  *)
(*  - Dropping only the version check passes with insert first: UNIQUE    *)
(*    (case_id, seq) alone stops the race (the second seq 1 waits on the  *)
(*    first, then raises). So with insert first a conflict surfaces as a  *)
(*    unique violation: HIF-20 maps it to "earlier" (the key exists) or a  *)
(*    conflict (it does not), and keeps the version check as second guard.*)
(*  - UNIQUE (case_id, idempotency_key) is load-bearing: the key lookup    *)
(*    and the case read are separate snapshots, so a retry can miss a key  *)
(*    committed in between and read the newer version; without the key    *)
(*    constraint it would apply a second time (KeyAtMostOnce fails).       *)
(*  - ConflictOnlyWhenStale makes progress non-vacuous: a writer that      *)
(*    answers "conflict" with no rival commit since its read fails it.     *)
(***************************************************************************)
EXTENDS Naturals, Sequences, FiniteSets

CONSTANTS Writers,      \* writer processes (API workers) posting to the one case
          Keys,         \* idempotency keys, one per client request
          BadKey,       \* the key whose event the kernel always rejects
          Copies,       \* how many times each request is posted (1 + retries)
          VersionCheck, \* TRUE: the UPDATE compares the version it read
          InsertFirst,  \* TRUE: INSERT the event, then UPDATE the case
          None          \* a model value: no row, no key, no state

ASSUME BadKey \in Keys /\ Copies \in 1..3
ASSUME VersionCheck \in BOOLEAN /\ InsertFirst \in BOOLEAN

(* --- The abstract kernel: a counter that stops at s2. ------------------- *)
States == {"s0", "s1", "s2"}
Start  == "s0"
Reject == "reject"

EventOf(k) == IF k = BadKey THEN "bad" ELSE "inc"

\* The kernel step: the target state, or Reject. "inc" is rejected in s2.
Step(s, e) ==
    IF e = "inc" /\ s = "s0" THEN "s1"
    ELSE IF e = "inc" /\ s = "s1" THEN "s2"
    ELSE Reject

\* What a recorded event does to the state when replayed.
Apply(s, e) == IF Step(s, e) = Reject THEN s ELSE Step(s, e)

(* --- State -------------------------------------------------------------- *)
VARIABLES inbox,    \* posts of each request not yet taken by a writer
          caseRow,  \* the committed seia_case row: [state, version]
          rows,     \* the committed case_event rows
          pc,       \* each writer's step
          cur,      \* the key each writer is handling
          rd,       \* what each writer read: [state, version]
          pIns,     \* each writer's uncommitted case_event row, or None
          pUpd,     \* each writer's uncommitted seia_case row, or None
          answers,  \* <<writer, key, outcome>> answered to clients, in order
          spurious  \* ghost: a conflict was answered though nobody else had committed

vars == <<inbox, caseRow, rows, pc, cur, rd, pIns, pUpd, answers, spurious>>

\* "step"/"rejection": this attempt committed its row; "earlier": a retry got the
\* stored row of an earlier attempt; "conflict": stale, nothing written.
Outcomes == {"step", "rejection", "earlier", "conflict"}
Kinds    == {"step", "rejection"}
MaxSeq   == Cardinality(Keys) * Copies
CaseRows == [state : States, version : 0..MaxSeq]
EvRows   == [seq : 1..MaxSeq, key : Keys, event : {"inc", "bad"}, kind : Kinds,
             from : States, to : States \cup {None}]
\* A committed row also records its commit order.
DbRows   == [seq : 1..MaxSeq, key : Keys, event : {"inc", "bad"}, kind : Kinds,
             from : States, to : States \cup {None}, ord : 1..MaxSeq]

TypeOK ==
    /\ inbox \in [Keys -> 0..Copies]
    /\ caseRow \in CaseRows
    /\ rows \subseteq DbRows
    /\ pc \in [Writers -> {"idle", "read", "readcase", "insert", "update", "commit", "resolve"}]
    /\ cur \in [Writers -> Keys \cup {None}]
    /\ rd \in [Writers -> CaseRows \cup {None}]
    /\ pIns \in [Writers -> EvRows \cup {None}]
    /\ pUpd \in [Writers -> CaseRows \cup {None}]
    /\ answers \in Seq(Writers \X Keys \X Outcomes)
    /\ spurious \in BOOLEAN

Init ==
    /\ inbox = [k \in Keys |-> Copies]
    /\ caseRow = [state |-> Start, version |-> 0]
    /\ rows = {}
    /\ pc = [w \in Writers |-> "idle"]
    /\ cur = [w \in Writers |-> None]
    /\ rd = [w \in Writers |-> None]
    /\ pIns = [w \in Writers |-> None]
    /\ pUpd = [w \in Writers |-> None]
    /\ answers = <<>>
    /\ spurious = FALSE

CommittedWithKey(k) == {r \in rows : r.key = k}

\* End the attempt: answer the client, release everything, go idle.
Finish(w, outcome) ==
    /\ answers' = Append(answers, <<w, cur[w], outcome>>)
    \* A conflict is justified only if the case moved since this writer read it.
    /\ spurious' = (spurious \/ (outcome = "conflict" /\ caseRow.version = rd[w].version))
    /\ pc' = [pc EXCEPT ![w] = "idle"]
    /\ cur' = [cur EXCEPT ![w] = None]
    /\ rd' = [rd EXCEPT ![w] = None]
    /\ pIns' = [pIns EXCEPT ![w] = None]
    /\ pUpd' = [pUpd EXCEPT ![w] = None]

(* --- Actions ------------------------------------------------------------ *)

\* A writer receives a post (first try or retry) of request k.
Take(w) ==
    /\ pc[w] = "idle"
    /\ \E k \in Keys :
         /\ inbox[k] > 0
         /\ inbox' = [inbox EXCEPT ![k] = @ - 1]
         /\ cur' = [cur EXCEPT ![w] = k]
    /\ pc' = [pc EXCEPT ![w] = "read"]
    /\ UNCHANGED <<caseRow, rows, rd, pIns, pUpd, answers, spurious>>

\* BEGIN; SELECT the key (committed data only). Under READ COMMITTED each
\* statement sees its own snapshot, so another attempt may commit between this
\* lookup and the case read below.
ReadKey(w) ==
    /\ pc[w] = "read"
    /\ IF CommittedWithKey(cur[w]) # {}
          THEN /\ Finish(w, "earlier")                        \* a retry: the stored row
               /\ UNCHANGED <<inbox, caseRow, rows>>
          ELSE /\ pc' = [pc EXCEPT ![w] = "readcase"]
               /\ UNCHANGED <<inbox, caseRow, rows, cur, rd, pIns, pUpd, answers, spurious>>

\* SELECT the case (state, version); the kernel step is computed from it.
ReadCase(w) ==
    /\ pc[w] = "readcase"
    /\ rd' = [rd EXCEPT ![w] = caseRow]
    /\ pc' = [pc EXCEPT ![w] = IF InsertFirst THEN "insert" ELSE "update"]
    /\ UNCHANGED <<inbox, caseRow, rows, cur, pIns, pUpd, answers, spurious>>

\* The event row this writer builds from what it read.
RowFor(w, seq) ==
    LET k == cur[w]
        s == rd[w].state
        t == Step(s, EventOf(k))
    IN [seq |-> seq, key |-> k, event |-> EventOf(k),
        kind |-> IF t = Reject THEN "rejection" ELSE "step",
        from |-> s, to |-> IF t = Reject THEN None ELSE t]

\* Clash with another transaction's row on either unique key.
Clash(row, r) == r # None /\ (r.seq = row.seq \/ r.key = row.key)

\* INSERT case_event. Waits on an uncommitted clash; raises on a committed one.
Insert(w) ==
    /\ pc[w] = "insert"
    /\ LET row == RowFor(w, IF InsertFirst THEN rd[w].version + 1 ELSE pUpd[w].version)
       IN IF \E r \in rows : Clash(row, r)
             THEN \* unique violation: ROLLBACK (undoes any pending update), re-read the key
                  /\ pc' = [pc EXCEPT ![w] = "resolve"]
                  /\ pIns' = [pIns EXCEPT ![w] = None]
                  /\ pUpd' = [pUpd EXCEPT ![w] = None]
                  /\ UNCHANGED <<inbox, caseRow, rows, cur, rd, answers, spurious>>
             ELSE /\ \A v \in Writers \ {w} : ~Clash(row, pIns[v])  \* else wait
                  /\ pIns' = [pIns EXCEPT ![w] = row]
                  /\ pc' = [pc EXCEPT ![w] = IF InsertFirst THEN "update" ELSE "commit"]
                  /\ UNCHANGED <<inbox, caseRow, rows, cur, rd, pUpd, answers, spurious>>

\* After a unique violation, a new transaction looks the key up.
Resolve(w) ==
    /\ pc[w] = "resolve"
    /\ IF CommittedWithKey(cur[w]) # {}
          THEN Finish(w, "earlier")
          ELSE Finish(w, "conflict")
    /\ UNCHANGED <<inbox, caseRow, rows>>

\* UPDATE seia_case ... WHERE id [AND version = read]. Waits while another
\* transaction holds the row; then evaluates WHERE on the latest committed row.
Update(w) ==
    /\ pc[w] = "update"
    /\ \A v \in Writers \ {w} : pUpd[v] = None                \* row lock
    /\ LET target == Apply(rd[w].state, EventOf(cur[w]))
       IN IF VersionCheck /\ caseRow.version # rd[w].version
             THEN /\ Finish(w, "conflict")                    \* 0 rows: ROLLBACK
                  /\ UNCHANGED <<inbox, caseRow, rows>>
             ELSE /\ pUpd' = [pUpd EXCEPT ![w] =
                                [state |-> target, version |-> caseRow.version + 1]]
                  /\ pc' = [pc EXCEPT ![w] = IF InsertFirst THEN "commit" ELSE "insert"]
                  /\ UNCHANGED <<inbox, caseRow, rows, cur, rd, pIns, answers, spurious>>

\* COMMIT: the event row and the case row become visible together.
Commit(w) ==
    /\ pc[w] = "commit"
    /\ LET r == pIns[w]
       IN rows' = rows \cup {[seq |-> r.seq, key |-> r.key, event |-> r.event, kind |-> r.kind,
                              from |-> r.from, to |-> r.to, ord |-> Cardinality(rows) + 1]}
    /\ caseRow' = pUpd[w]
    /\ Finish(w, pIns[w].kind)
    /\ UNCHANGED inbox

Write(w) == Take(w) \/ ReadKey(w) \/ ReadCase(w) \/ Insert(w) \/ Resolve(w) \/ Update(w) \/ Commit(w)

\* Every post answered and every writer idle: the system rests.
Done ==
    /\ \A k \in Keys : inbox[k] = 0
    /\ \A w \in Writers : pc[w] = "idle"
    /\ UNCHANGED vars

Next == Done \/ \E w \in Writers : Write(w)

Spec == Init /\ [][Next]_vars /\ \A w \in Writers : WF_vars(Write(w))

(* --- Properties --------------------------------------------------------- *)

\* The state after replaying the events with seq 1..n through the kernel.
RECURSIVE ReplayTo(_)
ReplayTo(n) ==
    IF n = 0 THEN Start
    ELSE LET prev == ReplayTo(n - 1)
         IN IF \E r \in rows : r.seq = n
               THEN Apply(prev, (CHOOSE r \in rows : r.seq = n).event)
               ELSE prev

\* seq is gapless (1..version, one row each) and follows commit order.
SeqGaplessAndOrdered ==
    /\ {r.seq : r \in rows} = 1..caseRow.version
    /\ Cardinality(rows) = caseRow.version
    /\ \A r \in rows : r.seq = r.ord

\* Each idempotency key takes effect at most once: one row, one committing attempt,
\* and a retry answered "earlier" only once that row exists.
KeyAtMostOnce ==
    \A k \in Keys :
        /\ Cardinality(CommittedWithKey(k)) <= 1
        /\ Cardinality({i \in 1..Len(answers) :
                          answers[i][2] = k /\ answers[i][3] \in Kinds}) <= 1
        /\ (\E i \in 1..Len(answers) : answers[i][2] = k /\ answers[i][3] = "earlier")
              => CommittedWithKey(k) # {}

\* The case's state always equals the replay of its events.
StateIsReplay == caseRow.state = ReplayTo(caseRow.version)

\* No lost update: every recorded row was computed on the state it follows.
NoLostUpdate ==
    \A r \in rows :
        /\ r.from = ReplayTo(r.seq - 1)
        /\ r.to = IF r.kind = "rejection" THEN None ELSE Step(r.from, r.event)

\* Progress, as safety: a conflict is answered only when another writer committed
\* after this one read the case. A writer that runs with no rival commit in between
\* therefore ends in "step", "rejection" or "earlier", never in "conflict".
ConflictOnlyWhenStale == ~spurious

\* Liveness: every post is eventually answered (applied, rejected, its earlier
\* outcome, or a conflict); no writer waits forever.
EveryPostAnswered == <>(Len(answers) = Cardinality(Keys) * Copies)
=================================================================================
