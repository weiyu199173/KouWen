"""Reproduce the scoped P0 gate on temporary profiles, virtual devices and local recipients.
Run from the repository with the pinned xk-agent dependencies installed. One interpreter
per module keeps signal handlers, worker shutdown and tests with process-local state
from leaking into the next module. No case retries, no production clock overrides.
"""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
MODULES = """
desktop.test_host desktop.test_timeline desktop.voice.test_partials scripts.test_agent_task
desktop.assistant.test_dsh desktop.assistant.test_dsh_feedback desktop.test_visual_progress
desktop.dsh_visual.test_loop desktop.dsh_visual.test_platforms desktop.dsh_visual.test_scroll
desktop.assistant.test_delegation desktop.test_dsh_delegation_host desktop.test_dsh_delegation_flow
desktop.dsh_visual.test_delegation desktop.assistant.test_session desktop.assistant.test_memory_edit
desktop.assistant.test_memory_commands desktop.scheduler.test_scheduler desktop.scheduler.test_monitor_handoff
desktop.scheduler.test_rebind_identity desktop.native.qa_preflight_test scripts.test_check_qa_wheelhouse
desktop.test_visual_continuation desktop.test_visual_project_isolation desktop.dsh_visual.test_native_scope
desktop.dsh_visual.test_target_scope desktop.dsh_visual.test_durable_receipts desktop.dsh_visual.test_owner_lifetime
desktop.dsh_visual.test_authorization_boundaries desktop.control.test_target_scope desktop.dsh_visual.test_joint_admission
""".split()
# These are separately labelled platform/model coverage, not satisfied P0 cases.
OPTIONAL = {
    'desktop.voice.test_partials.ModelTests.test_host_publishes_real_speech_before_final_draft',
    'desktop.voice.test_partials.ModelTests.test_partial_progress_before_end_and_unchanged_final',
    'desktop.dsh_visual.test_loop.VisualTests.test_private_x11',
}

def one(module):
    sys.path.insert(0, str(ROOT))
    suite = unittest.defaultTestLoader.loadTestsFromName(module)
    result = unittest.TextTestRunner(verbosity=1, stream=sys.stderr).run(suite)
    skipped = [case.id() for case, _why in result.skipped]
    print('P0-JOINT '+json.dumps(dict(module=module, ran=result.testsRun, skipped=skipped)))
    return not (result.wasSuccessful() and result.testsRun and set(skipped) <= OPTIONAL)

def main():
    if len(sys.argv)>1:
        if len(sys.argv)==3 and sys.argv[1]=='--one' and sys.argv[2] in MODULES:
            return one(sys.argv[2])
        raise SystemExit('usage: python3 -B scripts/verify_p0_joint.py')
    total=0; gaps=[]; failed=[]
    for module in MODULES:
        # Do not borrow the caller's API keys, profile, display or SDK overrides.
        with tempfile.TemporaryDirectory(prefix='kw-p0-test-') as home:
            env={key:os.environ[key] for key in ('PATH','LANG','LC_ALL','SystemRoot','WINDIR',
                                                  'LD_LIBRARY_PATH') if key in os.environ}
            env.update(HOME=home,USERPROFILE=home,TMPDIR=home,TEMP=home,TMP=home)
            cp=subprocess.run([sys.executable,'-B',str(Path(__file__).resolve()),'--one',module],
                          cwd=ROOT,env=env,capture_output=True,text=True)
        summaries=[s for s in cp.stdout.splitlines() if s.startswith('P0-JOINT ')]
        if cp.returncode or len(summaries)!=1:
            failed.append(module)
            print(cp.stderr,file=sys.stderr)
        if len(summaries)==1:
            data=json.loads(summaries[0].removeprefix('P0-JOINT '))
            total+=data['ran'];gaps.extend(data['skipped'])
        print(('FAIL' if module in failed else 'OK')+' '+module,flush=True)
    print(f'Ran {total}; skipped {len(gaps)} (NOT verified); failing modules {len(failed)}')
    for gap in gaps: print('NOT VERIFIED: '+gap)
    return bool(failed)

if __name__=='__main__':
    raise SystemExit(main())
