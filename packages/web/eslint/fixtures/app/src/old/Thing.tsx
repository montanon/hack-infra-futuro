// Allowed while declared legacy: an old folder is not checked, wherever it reaches.
import { ProjectList } from "@/features/projects/ProjectList";
import { getProjects } from "@/api/client";

export const Thing = [ProjectList, getProjects];
