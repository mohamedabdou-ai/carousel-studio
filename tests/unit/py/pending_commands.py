"""Cross-worktree recipe commands. Remove each entry when its real CLI lands."""
PENDING_COMMANDS = {
    "identity.py propose": ("Identity", "--slug --logo --photo --photo-kind --colors --out"),
    "identity_sheet.mjs": ("Identity", "--file --spec --brand --out"),
    "identity.py draft": ("Identity", "--slug --file --set"),
    "identity.py check": ("Identity", "--file"),
    "identity.py save": ("Identity", "--slug --file --approved --record --via --post"),
    "identity.py show": ("Identity", ""),
    "identity.py clear": ("Identity", ""),
    "identity.py product add": ("Identity", ""),
    "identity.py product list": ("Identity", ""),
    "identity.py product remove": ("Identity", ""),
    "identity.py from-post": ("Identity", "--spec"),
    "identity.py demo": ("Identity", ""),
}
