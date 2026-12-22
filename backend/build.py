"""Package only runtime sources. The archive uses the installed Django dependencies."""

from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

root = Path(__file__).resolve().parent
artifact = root / "dist" / "rokan.pyz"
artifact.parent.mkdir(exist_ok=True)
with ZipFile(artifact, "w", compression=ZIP_DEFLATED) as archive:
    archive.write(root / "manage.py", "__main__.py")
    packages = {
        "rokan": ("settings", "urls", "asgi", "wsgi", "tracing"),
        "contracts": ("samples", "http"),
        "accounts": ("models", "policy", "delivery", "service", "views", "fitness", "profile",
                     "staff", "staff_policy", "staff_views", "member_policy", "members", "member_views",
                     "privacy", "privacy_views"),
        "accounts/migrations": (),
        "vault": ("models", "views", "retention"),
        "vault/migrations": (),
        "jobs": ("domain", "models", "queue", "signals", "operations", "outbox"),
        "jobs/migrations": (),
        "jobs/management": (),
        "jobs/management/commands": ("probe", "runworker", "submitprobe"),
    }
    for package, modules in packages.items():
        for module in ("__init__", *modules):
            source = f"{package}/{module}.py"
            archive.write(root / source, source)
    examples = "contracts/v1/examples.json"
    archive.write(root / examples, examples)
    for app in ("jobs", "vault", "accounts"):
        for path in sorted((root / app / "migrations").glob("[0-9][0-9][0-9][0-9]_*.py")):
            archive.write(path, path.relative_to(root).as_posix())
print(artifact)
