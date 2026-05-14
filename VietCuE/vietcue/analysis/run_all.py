"""Regenerate every table and figure of the paper from the released outputs
(no API calls, no GPU; about a minute on a laptop).

    python -m vietcue.analysis.run_all

Results are written to results/tables/ and results/figures/.
"""
import importlib
import sys
import time

# (module, paper reference) in paper order
STEPS = [
    ('table2_control', '§3.4 Table 2'),
    ('table3_judge_agreement', '§4 Table 3'),
    ('judge_stability', '§4 judge stability'),
    ('table4_leaderboard', '§5 Table 4, App. B Table 8'),
    ('table5_clc', '§6 Table 5, Figure 1 data'),
    ('clc_validation', '§6 / App. B Figure 3, App. K'),
    ('co_ag', '§7.1 observational Co/Ag'),
    ('table6_cue_rewrite', '§7.2 Table 6, App. M'),
    ('table7_dataset', 'App. B Table 7'),
    ('table9_lm_match', 'App. G Table 9'),
    ('difficulty', 'App. H-I Tables 10-11'),
    ('model_agreement', 'App. J'),
    ('table13_finetune', 'App. N Table 13'),
    ('figures', 'Figures 1 and 3'),
]


def main():
    failed = []
    for name, ref in STEPS:
        print(f'\n{"=" * 78}\n{ref}  (vietcue.analysis.{name})\n{"=" * 78}')
        t0 = time.time()
        sys.argv = [name]   # each module parses its own (default) arguments
        try:
            importlib.import_module(f'vietcue.analysis.{name}').main()
        except Exception as e:  # keep going; report at the end
            failed.append((name, f'{type(e).__name__}: {e}'))
            print(f'FAILED: {e}')
        print(f'[{time.time() - t0:.1f}s]')
    print('\nAll analyses finished.' if not failed else f'\nFailed: {failed}')
    sys.exit(1 if failed else 0)


if __name__ == '__main__':
    main()
