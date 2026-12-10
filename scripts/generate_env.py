"""Create a local .env with strong random secrets (never overwrites an existing file).

    python scripts/generate_env.py            # writes .env, prints the generated admin password once
    python scripts/generate_env.py --force    # overwrite
"""
import argparse
import secrets
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    target = ROOT / ".env"
    if target.exists() and not a.force:
        print(f"{target} already exists - not touching it (use --force to overwrite).", file=sys.stderr)
        return 1
    admin_pw = secrets.token_urlsafe(14)
    values = {"POSTGRES_PASSWORD": secrets.token_urlsafe(24), "REDIS_PASSWORD": secrets.token_urlsafe(24),
              "JWT_SECRET": secrets.token_urlsafe(48), "ADMIN_PASSWORD": admin_pw}
    lines = []
    for raw in (ROOT / ".env.example").read_text().splitlines():
        key = raw.split("=", 1)[0].strip()
        if key in values and "=" in raw:
            raw = f"{key}={values.pop(key)}"
        lines.append(raw)
    lines += [f"{k}={v}" for k, v in values.items()]
    target.write_text("\n".join(lines) + "\n")
    try:
        target.chmod(0o600)
    except OSError:
        pass
    print(f"Wrote {target}\nAdmin login:  admin / {admin_pw}\n(shown once - it is stored only in .env)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
