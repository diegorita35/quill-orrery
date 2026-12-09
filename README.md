# Photo to Three.js module

Builds one Three.js module for each prompt photo through the competition witness: one draft, then a long
chain of rewrites and small edits, each kept only when its renders match the photo better. Calls and credits stay inside the
per-prompt limits. The module is centered on the origin and scaled by one factor to fit the unit cube. A low object (its height
under half its width or depth) leans 15 degrees toward the front before the fit.

Entry point: `main.py` -> `async generate(image, seed, witness) -> str | None`. The plan is `ACTIVE_PLAN` in
`miner404/versions.py`.

## Schedule algebra

The rewrite chain is written as a program over phases (`miner404/schedule.py`): each phase has a routing signature
(primary route and recovery route), a focus lattice and an edit mode. `lower_plan` folds unavailable efforts into the
nearest available one, projects the program onto the per-prompt credit budget (full rewrites first, then edit steps),
reroutes the head step and pins the second step's lattice. The compiled schedule is checked structurally against the
explicit reference plan at import time (`assert_equivalent`), so the two can never drift apart.

A text read-out runs once before the drafts: two independent reads of the photo's visible text; only items both reads
agree on are appended to every module-writing call.

## Live run

```sh
uv venv --python 3.13 .venv-live
uv pip install --python .venv-live/bin/python -r requirements.txt
git clone --branch miner-runtime-v0.1.5 --depth 1 https://github.com/404-Repo/404-gen-subnet.git ../404-sdk
```

Create `witness.json` next to `main.py`, with `witness_url` set to `https://witness.subnet404.xyz` and
`proof_parameters` set to the absolute path of `404-sdk/witness-server/verifier/params`. Then:

```sh
.venv-live/bin/python main.py --prompts prompts.txt --seed PUBLISHED_SEED --wallet-name NAME --wallet-hotkey HOTKEY
```

Third-party notices: see `NOTICE.md`.
