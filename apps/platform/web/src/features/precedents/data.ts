// The precedents feature's one call to the API (ADR-0021): the live review of an edited chapter
// in "Nuevo ingreso". The client throws a message fit to show when the agent is unavailable.
import { reviewField } from "@/api/precedentes";

import type { LiveReview } from "./IngresoForm";

export const liveReview: LiveReview = (theme, text) => reviewField(theme, text);
