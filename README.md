# Repeat this CAIN-42 experiment yourself
**The claim:** in one governed research cycle on 28 December 2026, an evolved search policy found better formulas than its parent on 400 fresh tasks: gain **+0.204**, 95% interval +0.118 to +0.290. On 150 packing tasks, a different kind of problem, it gained nothing. **Correction, 28 December 2026:** that packing test could not have shown a gain, because its search budget was too small for any policy we tested to score; it is no evidence for or against transfer.

**Added 29 December 2026: this gain does not show that evolution found something good.** In a later exploratory comparison, 120 of 120 settings drawn at random, with no search at all, also beat the same parent policy, and 88% of them did better than the evolved policy of this cycle. The number above stays correct; the parent was a poor start. [Data and check program](https://github.com/cainstudio/cain-42-public-evidence/tree/main/search-policy-studies-2026-12-29).

**What it is not:** one run, exploratory, on small tasks we made ourselves, without a language model. It shows first-order improvement only. AGI: NOT ESTABLISHED. RSI: EXPERIMENTAL. **Independent external replications: 0.** Yours could be the first, whatever it shows.

## Two ways to check us
```
git clone https://github.com/cainstudio/cain-42-reproduce-cycle-1 && cd cain-42-reproduce-cycle-1
python3 -I package/reproduce.py check     # recalculates all 1,100 scores; Python only
./repeat.sh                               # the whole experiment again; needs Docker
```
Each takes a few minutes on one processor core. `repeat.sh` uses python:3.12-bookworm; name another image to test another environment.

## Our own repeats (same operator, same machine, not independent)
| Environment | Status | Gain |
|---|---|---|
| Debian 12, Python 3.12, gcc 12 | EXACT_REPRODUCTION, every byte the same | +0.204 |
| Alpine 3.25, Python 3.12, gcc 15, musl | STATISTICAL_REPRODUCTION, 118 of 1,100 rows differ slightly | +0.207 |

## Send us your result
Open an issue with `result.json` and one line about yourself and any connection to us. Failed repeats are listed here like successful ones.

| Outside repeats | Result |
|---|---|
| none yet | |

## Good to know
- `package/original` holds the request, the search record, the exam and the check of the original run; `package/programs` the exact programs.
- The exam tasks were drawn after the new policy was fixed. The decision rule was fixed before the start.
- SHA-256 of `package/SHA256SUMS`: `0ab50c482c09054a61789c6831c3c2e559a2f3af88294febc90bac1429989c17`. It finds damage; it does not prove who made the files.
- The checker shares no code with the search programs, but the same project wrote both.
- You may download and run these files to check or repeat this experiment. No licence for other uses has been chosen yet.
