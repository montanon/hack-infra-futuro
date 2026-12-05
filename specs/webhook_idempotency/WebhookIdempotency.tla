---------------------------- MODULE WebhookIdempotency ----------------------------
(***************************************************************************)
(* An agent fulfils an order when the payment provider's webhook arrives. *)
(* Providers deliver a webhook AT LEAST once: a retry after a slow reply  *)
(* sends the same event again, and several workers may take copies at the *)
(* same time. The order must be fulfilled exactly once.                   *)
(*                                                                         *)
(* Atomic = TRUE : the handler claims the event id in one step            *)
(*                 (INSERT ... ON CONFLICT DO NOTHING, or a unique key).   *)
(* Atomic = FALSE: the handler checks first and claims later              *)
(*                 (SELECT, then INSERT): the classic race.                *)
(***************************************************************************)
EXTENDS Naturals

CONSTANTS Workers,     \* the handler processes running in parallel
          Deliveries,  \* how many copies of the one webhook the provider sends
          Atomic       \* TRUE: atomic claim; FALSE: check-then-claim

VARIABLES inbox,       \* copies delivered and not yet taken by a worker
          pc,          \* each worker's step
          claimed,     \* the idempotency record for the event exists
          fulfilled    \* how many times the order was fulfilled

vars == <<inbox, pc, claimed, fulfilled>>

TypeOK ==
    /\ inbox \in 0..Deliveries
    /\ pc \in [Workers -> {"idle", "checked", "claimed"}]
    /\ claimed \in BOOLEAN
    /\ fulfilled \in 0..Deliveries

Init ==
    /\ inbox = Deliveries
    /\ pc = [w \in Workers |-> "idle"]
    /\ claimed = FALSE
    /\ fulfilled = 0

\* A worker takes a copy of the webhook and looks up the idempotency record.
Take(w) ==
    /\ pc[w] = "idle"
    /\ inbox > 0
    /\ inbox' = inbox - 1
    /\ IF claimed
          THEN /\ pc' = pc                                   \* duplicate: acknowledge and drop
               /\ UNCHANGED <<claimed, fulfilled>>
          ELSE IF Atomic
                  THEN /\ claimed' = TRUE                    \* check and claim in one step
                       /\ pc' = [pc EXCEPT ![w] = "claimed"]
                       /\ UNCHANGED fulfilled
                  ELSE /\ pc' = [pc EXCEPT ![w] = "checked"] \* saw "not claimed"; claims later
                       /\ UNCHANGED <<claimed, fulfilled>>

\* Only in the non-atomic handler: the claim lands after the check.
Claim(w) ==
    /\ pc[w] = "checked"
    /\ claimed' = TRUE
    /\ pc' = [pc EXCEPT ![w] = "claimed"]
    /\ UNCHANGED <<inbox, fulfilled>>

Fulfil(w) ==
    /\ pc[w] = "claimed"
    /\ fulfilled' = fulfilled + 1
    /\ pc' = [pc EXCEPT ![w] = "idle"]
    /\ UNCHANGED <<inbox, claimed>>

\* Every copy handled and every worker idle: the system rests.
Done ==
    /\ inbox = 0
    /\ \A w \in Workers : pc[w] = "idle"
    /\ UNCHANGED vars

Next == Done \/ \E w \in Workers : Take(w) \/ Claim(w) \/ Fulfil(w)

Spec == Init /\ [][Next]_vars /\ WF_vars(\E w \in Workers : Take(w) \/ Claim(w) \/ Fulfil(w))

\* Safety: the order is never fulfilled twice.
FulfilledAtMostOnce == fulfilled <= 1

\* Liveness: the order is eventually fulfilled.
EventuallyFulfilled == <>(fulfilled = 1)
====================================================================================
