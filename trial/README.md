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

Note, 2026-12-27: the finished phone app hands the model about 5 rules (about 870 tokens, an estimate made while planning), twice what this
trial sends (430). So a pass here is not yet a pass for the app: repeat the trial with 5 rules. The limits above do not change. They cover
the phone without internet; with internet the explanation is written on our server.

## On the phone (Android, 64-bit; about 2.5 GB free space)

1. Install **Termux** from F-Droid (<https://f-droid.org/packages/com.termux/>).
2. On Wi-Fi, open Termux and type these lines one at a time.

   ```sh
   pkg update && pkg install llama-cpp curl git
   git clone https://github.com/batestguy/atbu-staff-rules-chatbot
   sh atbu-staff-rules-chatbot/trial/run_trial.sh
   ```

   The first run downloads about 1.8 GB.
3. Close other apps, turn on **airplane mode**, and run the last line again. This is the run that counts.
4. Copy the results out, saying yes when it asks for storage access:

   ```sh
   termux-setup-storage
   cp -r atbu-staff-rules-chatbot/trial/results ~/storage/downloads/trial-results
   ```

   Then move that folder to `trial/results/` on the laptop.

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
  Result: the compact file worked and was faster ([figures](../docs/trial_web_2026-12-26.md)).

## Tested so far (2026-12-26)

- The phone script ran both models from start to finish on the laptop: [figures](../docs/trial_laptop_2026-12-26.md).
  It has **not** been run on a phone yet.
- The web page is online and ran both models both ways: [figures](../docs/trial_web_2026-12-26.md).
- 2B peaked at about 2 GB of memory, so under the "half the memory" limit a phone needs more than 4 GB.
