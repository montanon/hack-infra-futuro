"""Every skill in .agents/skills/ is loadable: frontmatter with a matching name and a description,
and every relative link in it points at a file that exists. Every subagent in .agents/agents/
has a name matching its file, a description and a model alias every agent tool understands."""

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILLS = ROOT / ".agents" / "skills"
AGENTS = ROOT / ".agents" / "agents"
MODELS = {"opus", "sonnet", "haiku"}
FRONTMATTER = re.compile(r"\A---\n(.*?)\n---\n", re.DOTALL)
LINK = re.compile(r"\]\((?!https?://|#|mailto:)([^)\s]+)\)")
MAX_DESCRIPTION = 1024


def frontmatter(text: str) -> dict[str, str] | None:
    match = FRONTMATTER.match(text)
    if not match:
        return None
    pairs = (line.partition(":") for line in match.group(1).splitlines())
    return {k.strip(): v.strip() for k, _, v in pairs if k.strip()}


def check_agent(agent_md: Path) -> list[str]:
    rel = f"agents/{agent_md.name}"
    fields = frontmatter(agent_md.read_text(encoding="utf-8"))
    if fields is None:
        return [f"{rel}: missing --- frontmatter ---"]
    errors = []
    if fields.get("name") != agent_md.stem:
        errors.append(f"{rel}: name '{fields.get('name')}' must equal the file name '{agent_md.stem}'")
    if not fields.get("description"):
        errors.append(f"{rel}: description is empty")
    if fields.get("model") not in MODELS:
        errors.append(f"{rel}: model '{fields.get('model')}' must be one of {sorted(MODELS)}")
    return errors


def check_skill(skill_md: Path) -> list[str]:
    rel = f"{skill_md.parent.name}/SKILL.md"
    text = skill_md.read_text(encoding="utf-8")
    fields = frontmatter(text)
    if fields is None:
        return [f"{rel}: missing --- frontmatter ---"]
    errors = []
    if fields.get("name") != skill_md.parent.name:
        errors.append(f"{rel}: name '{fields.get('name')}' must equal the folder name '{skill_md.parent.name}'")
    description = fields.get("description", "")
    if not description:
        errors.append(f"{rel}: description is empty")
    elif len(description) > MAX_DESCRIPTION:
        errors.append(f"{rel}: description is {len(description)} chars (max {MAX_DESCRIPTION})")
    for target in LINK.findall(text):
        path = target.split("#", 1)[0]
        if path and not (skill_md.parent / path).resolve().exists():
            errors.append(f"{rel}: link to missing file {target}")
    return errors


def main(skills_dir: Path = SKILLS, agents_dir: Path = AGENTS) -> int:
    files = sorted(skills_dir.glob("*/SKILL.md"))
    errors = [e for f in files for e in check_skill(f)]
    errors += [e for f in sorted(agents_dir.glob("*.md")) for e in check_agent(f)]
    for e in errors:
        print(f"skills: {e}")
    if not errors:
        print(f"skills: {len(files)} skills valid")
    return 1 if errors or not files else 0


if __name__ == "__main__":
    sys.exit(main())
