# Early trial: can a phone and a free web host run these models?

Runs the **untrained** Qwen3.5-0.8B and 2B before any training, to choose the model size.
It measures speed, memory and size only. The answers say nothing about how good a trained
model will be. The rules in `requests/` are invented; nothing here comes from ATBU.

## Pass limits (set 2026-12-26, before any phone result)

A model size passes on a phone when all of these hold:

- it answers all 4 questions without crashing
- the slowest first word arrives within **15 seconds**
- it writes at least **5 tokens per second** (about 4 words, near reading speed)
- peak memory is at most **half** the phone's total memory

Use 2B if it passes. If only 0.8B passes, use 0.8B. If neither passes, the phone app shows
matching clauses only.

## On the phone (Android, 64-bit; about 2.5 GB free space)

1. Install **Termux** from F-Droid (<https://f-droid.org/packages/com.termux/>).
2. Copy this `trial` folder to the phone's **Download** folder by USB cable.
3. On Wi-Fi, open Termux and type these lines one at a time. Say yes when it asks for storage access.

   ```sh
   pkg update && pkg install llama-cpp curl
   termux-setup-storage
   cp -r ~/storage/downloads/trial ~/trial
   sh ~/trial/run_trial.sh
   ```

   The first run downloads about 1.8 GB.
4. Close other apps, turn on **airplane mode**, and run the last line again. This is the run that counts.
5. Copy the results back: `cp -r ~/trial/results ~/storage/downloads/trial-results`, then move that
   folder to `trial/results/` on the laptop.

If Android closes Termux during the 2B test, that is a result: write it down.

## Read the results (laptop)

```powershell
.venv\Scripts\python.exe trial\summarise.py trial\results\<run>
```

## On the free web host

`space/deploy.py --yes` puts `space/` on your Hugging Face account as a **public** Space, then you
open the printed link and press the button for each size and each way of running.

From the [ZeroGPU page](https://huggingface.co/docs/hub/spaces-zerogpu), read 2026-12-26:

- Free hosting needs a verified email and an account older than 30 days; 2 Spaces at most.
- Daily GPU time per visitor: **2 minutes** if not signed in, 5 minutes with a free account.
- The page does not mention llama.cpp, the engine that runs the compact phone file. So the trial
  runs the compact file on the Space's ordinary processor and the full-size model on the GPU.
  The result decides which one the real web page uses.

## Tested so far (2026-12-26)

- The phone script ran both models from start to finish on the laptop: [figures](../docs/trial_laptop_2026-12-26.md).
  It has **not** been run on a phone yet.
- The web page ran locally with the 0.8B model: the compact file fully, the full-size model with two
  very short answers and no GPU. It has **not** been put online, and the 2B model has not been tried in it.
- 2B peaked at about 2 GB of memory, so under the "half the memory" limit a phone needs more than 4 GB.
