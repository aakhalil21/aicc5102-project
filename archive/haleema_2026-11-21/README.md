# Haleema's notebooks as received on 2026-11-21

Haleema could not push, so Awwab copied her two notebooks into the repo by hand. These are the exact files, kept unchanged as evidence. They are already executed, so their outputs show what ran on Haleema's laptop.

The active notebooks in `notebooks/` are built from these files. They add the 2026-11-16 repair and the 2026-11-21 fixes (see `REPAIR_REPORT_2026-11-21.md`).

| File | SHA-256 | What it is |
| --- | --- | --- |
| `03_haleema_blocksworld_completed_v6.ipynb` | `febdf226e3f0206b193bcaa1fb27c21217a8c8e87bed9313bbe9a15634f3cf04` | v6 of the 502-problem notebook. It was built from her pre-repair v5. |
| `04_haleema_blocksworld_hard100.ipynb` | `1821e2b0d6919626924be039131ed9587ac581654bae4354376fdc9de3aa8a0f` | New: 100 problems with 4-20 blocks from an 850-problem dataset. |

The hashes are of the files as copied (LF line endings). `.gitattributes` marks these two files `-text`, so Git never changes their bytes.

Do not edit these files. To check them:

```
sha256sum archive/haleema_2026-11-21/*.ipynb
```
