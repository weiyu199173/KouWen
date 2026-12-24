"""Read-only current official Desktop receipt for a future native click.

No command route, gesture synthesis, browser connection or task creation. The
caller must already own the explicit native selection/gesture and Host lock.
"""
from . import delegation, dsh_project
from .official_desktop_link import OfficialDesktopLink


def current_official_navigation(host, task, turn, serial, selection, *, fixture_only=False):
    # No browser/session ID from the caller. The Host owns the original Task,
    # request object, current profile/selection and actual private pipe fact.
    # The caller's trusted native selection/gesture is not a transport field.
    with host.lock:
        if (type(host.dsh) is not OfficialDesktopLink or type(fixture_only) is not bool
                or host.dsh.is_loopback_fixture is not fixture_only or host._closing or host._dsh_paused):
            return None
        brief=host._native_text_brief
        if (brief is None or brief[0] is not task or brief[1] is not turn
                or type(serial) is not int or brief[2]!=serial
                or selection is not host._visual_selection or not host._task_matches(task)
                or not host._dsh_text_only or host._dsh_team_mode
                or not turn.send_admitted or turn.revoked
                or "sdk_received" not in brief[3]):
            return None
        active=host._local_reply is turn
        finished=(host._dsh_completed is task and host._reply_source=="dsh_text_reply"
                  and host.phase=="done" and brief[3][-1]=="reply")
        if not (active or finished):
            return None
        receipt=host.dsh._read_navigation_receipt(task.task_id,task.revision,turn.id)
        if receipt is None:
            return None
        owner=receipt.owner
        profile=host.assistant
        # The very same profile/path/project owner from Host.ask, not a
        # copied path or an arbitrary previously displayed task.
        if (type(owner) is not tuple or len(owner)!=4 or owner[0] is not profile
                or owner[1]!=profile.path or owner[2]!=host.dsh_project
                or not profile._profile_file_current(owner[1])
                or not delegation.current(profile,task)
                or not dsh_project.matches(*owner[1:])
                or finished and host._dsh_view is not owner
                or host.dsh._read_navigation_receipt(task.task_id,task.revision,turn.id) is not receipt):
            return None
        return receipt
