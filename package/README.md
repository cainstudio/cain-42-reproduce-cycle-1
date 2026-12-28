# Repeat this experiment without trusting us
One research cycle of CAIN-42, 28 December 2026. Claim: an evolved search policy beat its parent on fresh formula tasks (gain +0.204, 95% interval +0.118 to +0.290, 400 tasks). No gain on packing. First order, one run, exploratory. **AGI: NOT ESTABLISHED. RSI: EXPERIMENTAL. Independent external replications: 0.**

**1. Check the numbers, about two minutes, none of the search code runs:** `python3 -I reproduce.py check`
Read `programs/checker.py` first (a little over 100 lines): it loads nothing of ours and calculates all 1,100 scores from the formulas.

**2. Run everything again, about two minutes:** `./repeat.sh` in the folder above, or read it and start the container yourself. The programs expect fixed paths, therefore the container. It has no network and cannot write to this folder. The criteria stand at the top of `reproduce.py` and were fixed before the first run elsewhere.

**What this cannot show:** SHA256SUMS finds damage, not a forger who writes a new list; compare its hash with one from another source. The checker and the programs come from the same project. If you repeat it, a negative result is as welcome as a positive one.
