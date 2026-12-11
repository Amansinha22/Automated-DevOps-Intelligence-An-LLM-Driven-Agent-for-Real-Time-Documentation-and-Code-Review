from app.config import get_settings


def format_patches(files: list[dict]) -> str:
    cap = max(1000, get_settings().max_patch_chars)
    sections = []
    for f in files[:max(1, get_settings().max_changed_files)]:
        name = f.get("filename", "unknown")
        patch = f.get("patch")
        if patch is None:
            patch = "[Patch unavailable: binary file or GitHub API truncation]"
        sections.append(f"FILE: {name}\nSTATUS: {f.get('status', 'unknown')}\n{patch}")
    return "\n\n".join(sections)[:cap]

