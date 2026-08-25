# example-worker: sleep-task branch

Minimal pyworker for autoscaler queue-scaling tests. A task is `POST /sleep
{"seconds": N}` — the model server just sleeps that long and returns timings,
simulating a variable-length job (training-style: one task occupies one worker).

Template setup (vastai/base-image:cuda-12-8.1-auto):
- env: `PYWORKER_REPO=https://github.com/LucasArmandVast/example-worker`
- env: `PYWORKER_REF=sleep-task`
- onstart runs `install_model.sh` from this branch (raw URL), which installs the
  aiohttp sleep server as a supervisor program.

`client.py` submits variable-length sleep tasks through the serverless
submit/poll path and reports queue+dispatch overhead per task.
