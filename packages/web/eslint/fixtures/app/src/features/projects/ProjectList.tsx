// Allowed: type-only imports from api/, and the feature's own data code.
import type { Project } from "@/api/client";

import { useProjects } from "./data/queries";

export const ProjectList = (): Project[] => useProjects();
