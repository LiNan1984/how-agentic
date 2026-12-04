"""Convenience entry for optional mechanisms and the code repair experiment."""
from pathlib import Path
import runpy
import sys
HERE=Path(__file__).resolve().parent
if __name__=='__main__':
    if '--basic' in sys.argv:
        index=sys.argv.index('--basic')
        cases=dict(board='04_task_board.py',mailbox='05_mailbox.py',review='06_review.py')
        if index+1>=len(sys.argv) or sys.argv[index+1] not in cases:raise SystemExit('Choose: '+', '.join(cases))
        case=sys.argv[index+1];del sys.argv[index:index+2]
        if sys.argv[1:]:raise SystemExit('These local mechanisms take no additional arguments')
        folder=HERE/'reference_materials/runtime';target=folder/cases[case]
    elif '--lab' in sys.argv:
        sys.argv.remove('--lab');folder=HERE/'6-5_reconciliation';target=folder/'run.py'
    else:
        print('Start with film_studio/FIRST_RUN.md or the numbered experiment README. Mechanisms: --basic NAME; code repair: --lab.')
        raise SystemExit(0)
    sys.path.insert(0,str(folder));runpy.run_path(str(target),run_name='__main__')
